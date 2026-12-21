# Crawl and index (tiers 0 and 1)

Goal: every page has exactly one public URL, that URL answers with the right status code, crawlers are allowed where they should be and kept out where they shouldn't, and a sitemap lists the pages that matter.

Contents
1. Canonical origin in configuration
2. Forwarded headers (proxies, containers, CDNs)
3. One-hop canonical redirects
4. Status codes: real 404, 410, error pages
5. Changed URLs and slug history
6. robots.txt
7. Keeping pages out of the index (noindex)
8. Canonical link rules and query strings
9. sitemap.xml
10. Hosting notes (see `hosting.md`)

The code targets ASP.NET Core 8 to 10. Adapt names, DI style and folders to the project.

## 1. Canonical origin in configuration

Every absolute URL the site emits (canonical, `og:url`, `og:image`, sitemap, feed, JSON-LD, emails) must come from one configured origin. `Request.Scheme` and `Request.Host` describe the hop from the proxy, not the public address.

```json
// appsettings.json  (appsettings.Development.json overrides with https://localhost:5001)
"Site": {
  "BaseUrl": "https://example.com",
  "Name": "Example",
  "LowercasePrefixes": [ "/blog/", "/products/" ]
}
```

```csharp
public sealed class SiteOptions
{
    public const string Section = "Site";
    public string BaseUrl { get; set; } = "";
    public string Name { get; set; } = "";
    public string[] LowercasePrefixes { get; set; } = [];

    public string Absolute(string pathOrUrl) =>
        pathOrUrl.StartsWith("https://", StringComparison.OrdinalIgnoreCase) ||
        pathOrUrl.StartsWith("http://", StringComparison.OrdinalIgnoreCase)
            ? pathOrUrl
            : BaseUrl.TrimEnd('/') + "/" + pathOrUrl.TrimStart('~', '/');
}

builder.Services.AddOptions<SiteOptions>()
    .Bind(builder.Configuration.GetSection(SiteOptions.Section))
    .Validate(o => Uri.TryCreate(o.BaseUrl, UriKind.Absolute, out var u) && u.Scheme == Uri.UriSchemeHttps,
        "Site:BaseUrl must be an absolute https URL")
    .ValidateOnStart();
```

`Absolute` checks the scheme with a string prefix on purpose: on Linux, `Uri.TryCreate("/x", UriKind.Absolute, ...)` succeeds as a `file://` URI, so "is it absolute?" checks built on `Uri.TryCreate` alone are wrong there.

If the project already has a settings class with the domain, extend that instead of adding a second one.

Multi-tenant or white-label apps need one origin per tenant: resolve the tenant from the host against the known tenant list, then use that tenant's `BaseUrl` (`site-types.md` §7).

## 2. Forwarded headers (proxies, containers, CDNs)

Behind nginx, IIS ARR, Azure Front Door, Cloudflare, a Kubernetes ingress or Docker port mapping, TLS usually ends at the proxy. Without forwarded headers the app sees `http`, so `UseHttpsRedirection` or a canonical redirect sends the client to https, which the proxy forwards as http again: a redirect loop. ASP.NET Core trusts `X-Forwarded-*` only from loopback by default, so in a container the headers are ignored silently.

```csharp
builder.Services.Configure<ForwardedHeadersOptions>(o =>
{
    o.ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto;
    // .NET 10: KnownIPNetworks with System.Net.IPNetwork
    o.KnownIPNetworks.Clear();
    o.KnownProxies.Clear();
    foreach (var cidr in builder.Configuration.GetSection("ForwardedHeaders:KnownNetworks").Get<string[]>() ?? [])
        o.KnownIPNetworks.Add(System.Net.IPNetwork.Parse(cidr));
    // .NET 8/9: o.KnownNetworks.Add(new Microsoft.AspNetCore.HttpOverrides.IPNetwork(IPAddress.Parse("10.0.0.0"), 8));
});

var app = builder.Build();
app.UseForwardedHeaders();   // first, before anything that reads scheme, host or client IP
```

Shortcut for containers that only the proxy can reach: the environment variable `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true` turns on For and Proto and trusts every sender. Don't use it if the app port is reachable from the internet, because then anyone can spoof the client IP.

Leave out `XForwardedHost` unless `AllowedHosts` is locked down; absolute URLs come from configuration anyway.

## 3. One-hop canonical redirects

Pick one form for every URL and send every variant there with a single permanent redirect: scheme (https), host (with or without `www`), no trailing slash, lowercase for routes the app owns. Chains such as http → https → www → lowercase waste crawl budget and dilute signals.

```csharp
public sealed class CanonicalUrlMiddleware(
    RequestDelegate next, IOptions<SiteOptions> options, IWebHostEnvironment env)
{
    private readonly Uri _origin = new(options.Value.BaseUrl);
    private readonly string[] _lowercasePrefixes = options.Value.LowercasePrefixes;
    private static readonly PathString[] Skip = ["/health", "/healthz", "/.well-known"];

    public Task InvokeAsync(HttpContext context)
    {
        var request = context.Request;
        if (env.IsDevelopment() || Skip.Any(p => request.Path.StartsWithSegments(p)))
            return next(context);

        var path = request.Path.Value ?? "/";
        var safe = HttpMethods.IsGet(request.Method) || HttpMethods.IsHead(request.Method);
        var target = safe ? Normalize(path) : path;
        var sameHost = string.Equals(request.Host.Host, _origin.Host, StringComparison.OrdinalIgnoreCase);

        if (request.IsHttps && sameHost && target == path)
            return next(context);

        context.Response.StatusCode = safe ? StatusCodes.Status301MovedPermanently : StatusCodes.Status308PermanentRedirect;
        context.Response.Headers.Location = $"{_origin.Scheme}://{_origin.Authority}{target}{request.QueryString}";
        return Task.CompletedTask;
    }

    private string Normalize(string path)
    {
        var trimmed = path.Length > 1 ? path.TrimEnd('/') : path;
        if (trimmed.Length == 0) return "/";
        return _lowercasePrefixes.Any(p => trimmed.StartsWith(p, StringComparison.OrdinalIgnoreCase))
            ? trimmed.ToLowerInvariant()
            : trimmed;
    }
}
```

Pipeline position: right after `UseForwardedHeaders()` (and `UseHsts()`), before static files, so assets are canonical too. Keep `UseHttpsRedirection()` or drop it; this middleware already covers http.

If the CDN, proxy or platform already redirects http to https or www to the apex, remove those parts from this middleware and keep only the path rules. Each rule lives in one layer (`hosting.md` §1). Any host that isn't the canonical one (including platform hostnames such as `*.azurewebsites.net`) is redirected by the `sameHost` check; keep preview and staging hosts on their own `BaseUrl`, so they're never sent to production.

Why only some prefixes are lowercased: Linux file systems are case-sensitive, so lowercasing `/media/Report.PDF` returns 404. Lowercase only routes whose values come from the app (slugs, product codes) and that the app resolves case-insensitively.

Make generated links match, so the site never links to its own redirects:

```csharp
builder.Services.Configure<RouteOptions>(o =>
{
    o.LowercaseUrls = true;
    o.LowercaseQueryStrings = false;
    o.AppendTrailingSlash = false;
});
```

Test the redirect with the environment set to Production (see `verify-and-handoff.md`), because the middleware is skipped in Development.

## 4. Status codes: real 404, 410, error pages

A missing page must answer 404 (or 410 when content was deliberately removed). A 200 "not found" page or a redirect to the home page is a soft 404: Search Console flags it and the URL wastes crawl budget.

```csharp
if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/error");
    app.UseHsts();
}
app.UseStatusCodePagesWithReExecute("/error/{0}");   // keeps the original status code
```

Avoid `UseStatusCodePagesWithRedirects`: it answers 302 and then the error page answers 200.

```csharp
public IActionResult Post(string slug)
{
    var post = repository.Find(slug);
    if (post is null) return NotFound();                         // not View("NotFound")
    if (post.IsDeleted) return StatusCode(StatusCodes.Status410Gone);
    return View(post);
}
```

Error pages get `noindex` (section 7). Invalid route values (unknown tag, page number past the end) should be 404 too, not an empty 200 list.

## 5. Changed URLs and slug history

When a title changes, keep the old slug and redirect it. Store every slug a page ever had, with one marked current.

```csharp
[HttpGet("/blog/{slug}")]
public async Task<IActionResult> Post(string slug, CancellationToken ct)
{
    var post = await posts.FindBySlugAsync(slug, ct);   // matches current and historic slugs
    if (post is null) return NotFound();

    if (!string.Equals(post.CurrentSlug, slug, StringComparison.Ordinal))
        return RedirectToActionPermanent(nameof(Post), new { slug = post.CurrentSlug });

    return View(post);
}
```

For URLs from an old site structure, keep a redirect map (database table or `RewriteOptions().AddRedirect(..., 301)`), and point each old URL straight at its final address. Never redirect a removed page to the home page; use 410 or the closest real equivalent.

## 6. robots.txt

robots.txt controls crawling, not indexing. Keep it short, list the sitemap with an absolute URL, and don't block CSS, JS or images: Google renders pages and needs them.

Serve it from an endpoint so the sitemap URL comes from configuration and non-production environments differ:

```csharp
app.MapGet("/robots.txt", (IOptions<SiteOptions> site, IWebHostEnvironment env) =>
{
    var body = env.IsProduction()
        ? $"""
          User-agent: *
          Disallow: /admin/
          Disallow: /account/
          Disallow: /cart/

          Sitemap: {site.Value.Absolute("/sitemap.xml")}
          """
        : "User-agent: *\nAllow: /\n";   // non-production is kept out by the noindex header in section 7
    return Results.Text(body, "text/plain; charset=utf-8");
});
```

Delete `wwwroot/robots.txt` if it exists, or static files will answer first.

Notes:
- `Disallow` only for URLs that should never be fetched (admin, cart, endless filter combinations, internal API). For pages that should be fetched but not listed, use `noindex` instead (gotcha 9 in SKILL.md).
- If the pages render content from `/api/...` on the client, don't disallow those API routes, or Google renders empty pages.
- `Crawl-delay` is ignored by Google and slows Bing, Yandex and Applebot. Leave it out unless the server can't cope.
- Per-bot groups repeat rules; a bot uses only the most specific group that names it, so a `Googlebot` group must repeat every `*` rule it should follow.
- AI crawlers are a policy choice for the owner, not a technical one: `GPTBot`, `OAI-SearchBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended` (Gemini training only, not Search), `CCBot`. Allowing answer-engine crawlers lets AI search cite the site. Ask the owner, don't decide for them.

## 7. Keeping pages out of the index (noindex)

Two tools, same meaning:
- `<meta name="robots" content="noindex">` in the page head, for pages the view controls.
- `X-Robots-Tag: noindex` response header, for path prefixes, non-HTML files (PDF, downloads) and whole environments.

```csharp
public sealed class RobotsHeaderMiddleware(RequestDelegate next, IWebHostEnvironment env)
{
    private static readonly PathString[] Private =
        ["/admin", "/account", "/cart", "/checkout", "/search", "/error", "/unsubscribe", "/preview"];

    public Task InvokeAsync(HttpContext context)
    {
        if (!env.IsProduction())
            context.Response.Headers["X-Robots-Tag"] = "noindex, nofollow";
        else if (Private.Any(p => context.Request.Path.StartsWithSegments(p, StringComparison.OrdinalIgnoreCase)))
            context.Response.Headers["X-Robots-Tag"] = "noindex";
        return next(context);
    }
}
```

Usually `noindex`: account and admin pages, cart and checkout, internal search results, thank-you and confirmation pages, unsubscribe, error pages, unpublished previews and share-token links, thin tag or filter pages (`noindex, follow` keeps links flowing).

Default for indexable pages: `index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1`.

Add an integration test that production pages do not carry `noindex` (see `verify-and-handoff.md`). An accidental site-wide `noindex` removes a site from Google within days.

## 8. Canonical link rules and query strings

- Every indexable page has `<link rel="canonical" href="https://example.com/path">` pointing at itself, absolute, built from configuration and the normalized path.
- Drop tracking parameters (`utm_*`, `gclid`, `fbclid`, `ref`) from the canonical.
- Keep parameters that change the content: `?page=2` is its own page with its own canonical. Do not canonicalize page 2 to page 1.
- Sorted or filtered variants: canonical to the unfiltered list, or `noindex, follow` when the variant is thin.
- Never point a canonical at a URL that redirects, returns 404, or is `noindex`.
- One canonical tag per page. Two (layout plus view) means Google ignores both.

## 9. sitemap.xml

List only URLs that return 200, are canonical (self-referencing) and indexable. `lastmod` must be the real last content change; a timestamp that changes on every request teaches Google to ignore it.

```csharp
public sealed record SitemapEntry(string Path, DateTimeOffset LastModified);

public interface ISitemapSource
{
    Task<IReadOnlyList<SitemapEntry>> GetEntriesAsync(CancellationToken ct);
}

app.MapGet("/sitemap.xml", async (ISitemapSource source, IOptions<SiteOptions> site, CancellationToken ct) =>
{
    XNamespace ns = "http://www.sitemaps.org/schemas/sitemap/0.9";
    var entries = await source.GetEntriesAsync(ct);
    var urlset = new XElement(ns + "urlset",
        entries.Select(e => new XElement(ns + "url",
            new XElement(ns + "loc", site.Value.Absolute(e.Path)),
            new XElement(ns + "lastmod", e.LastModified.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssK")))));
    var xml = "<?xml version=\"1.0\" encoding=\"utf-8\"?>" + urlset.ToString(SaveOptions.DisableFormatting);
    return Results.Text(xml, "application/xml; charset=utf-8");
})
.CacheOutput(p => p.Expire(TimeSpan.FromHours(6)).Tag("sitemap"));   // needs AddOutputCache + UseOutputCache
```

The source queries published content with its current slug and `UpdatedAt ?? PublishedAt`, plus static pages (home, about, list pages) dated by the newest item they show. When content is published, changed or deleted, clear the cache: `await outputCacheStore.EvictByTagAsync("sitemap", ct)`, or the project's own cache invalidation.

Rules:
- Absolute `https` URLs on the canonical host only.
- Up to 50,000 URLs or 50 MB per file; beyond that, a sitemap index pointing at several files.
- Leave out `priority` and `changefreq`; Google ignores them (harmless if already there).
- Generate XML with `XElement` or `XmlWriter`, not a Razor view: a view can emit whitespace or a BOM before `<?xml`, which makes the file invalid.
- Reference it in robots.txt and submit it once in Search Console and Bing Webmaster Tools. The old ping URLs are retired.

## 10. Hosting notes

Which layer should redirect, compress and set cache headers depends on the hosting: IIS, App Service, containers behind nginx or an ingress, Cloudflare, Front Door, CloudFront. Platform hostnames like `*.azurewebsites.net` duplicate the site. See `hosting.md`.
