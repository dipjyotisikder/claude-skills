# Speed: Core Web Vitals (tier 3)

Goal: pages that render fast on a mid-range phone. Google ranks on field data at the 75th percentile:

| Metric | Good | What usually fixes it in an ASP.NET app |
|---|---|---|
| LCP (Largest Contentful Paint) | ≤ 2.5 s | Fast server response, compressed HTML, no render-blocking JS, hero image not lazy and `fetchpriority="high"`, self-hosted fonts |
| CLS (Cumulative Layout Shift) | ≤ 0.1 | `width`/`height` on images, reserved space for embeds and banners, `font-display` |
| INP (Interaction to Next Paint) | ≤ 200 ms | Less JavaScript on load, no long tasks, deferred third-party scripts |

Measure before and after: PageSpeed Insights shows field data (if the site has enough traffic) and a Lighthouse lab run. Search Console's Core Web Vitals report lags about 28 days. Lab scores are for debugging; field data is what counts.

Contents
1. Response compression
2. Static assets: fingerprints and cache headers
3. HTML, data and server time
4. Images
5. Fonts
6. JavaScript and CSS
7. CDN

## 1. Response compression

```csharp
builder.Services.AddResponseCompression(o =>
{
    o.EnableForHttps = true;
    o.Providers.Add<BrotliCompressionProvider>();
    o.Providers.Add<GzipCompressionProvider>();
    o.MimeTypes = ResponseCompressionDefaults.MimeTypes.Concat(
    [
        "image/svg+xml", "application/rss+xml", "application/atom+xml",
        "application/manifest+json", "application/ld+json"
    ]);
});
builder.Services.Configure<BrotliCompressionProviderOptions>(o => o.Level = CompressionLevel.Fastest);
builder.Services.Configure<GzipCompressionProviderOptions>(o => o.Level = CompressionLevel.Fastest);

app.UseResponseCompression();   // before UseStaticFiles / MapStaticAssets and the endpoints
```

- Check the pipeline, not just the registration: `AddResponseCompression` without `UseResponseCompression` does nothing. That exact bug shipped on the site this skill comes from.
- Even when a CDN compresses for visitors, compressing at the app cuts origin-to-CDN traffic and helps every uncached response.
- If a proxy in front (nginx `gzip on;`, IIS dynamic compression) already compresses, either keep it there or move it to the app, but know which one is doing it. A proxy won't re-compress a response that already has `Content-Encoding` (`hosting.md` §1).
- `EnableForHttps` is off by default because of BREACH-style attacks, which need a secret and attacker-controlled input reflected in the same compressed response. Public content pages are the normal case for turning it on. If some pages reflect user input next to secrets, compress at the proxy or exclude those routes.
- Precompressed static assets (section 2) already carry `Content-Encoding`; the middleware leaves them alone.

## 2. Static assets: fingerprints and cache headers

The rule: an asset URL that changes when the file changes can be cached for a year; an asset URL that doesn't change must be cached briefly.

**.NET 9 and later:** prefer `MapStaticAssets` for files in `wwwroot`. It compresses them at publish time (gzip and Brotli), adds ETags, and serves fingerprinted URLs with long-lived caching.

```csharp
app.MapStaticAssets();
app.MapControllerRoute(name: "default", pattern: "{controller=Home}/{action=Index}/{id?}")
   .WithStaticAssets();
app.MapRazorPages().WithStaticAssets();
```

Keep `asp-append-version="true"` on `<link>`, `<script>` and `<img>` tags. Keep `UseStaticFiles` for files outside `wwwroot` (uploads) and for files generated at runtime (WebOptimizer bundles are not static assets).

**Earlier versions, or files served by `UseStaticFiles`:**

```csharp
app.UseStaticFiles(new StaticFileOptions
{
    OnPrepareResponse = ctx =>
    {
        ctx.Context.Response.Headers.CacheControl = ctx.Context.Request.Query.ContainsKey("v")
            ? "public,max-age=31536000,immutable"     // asp-append-version adds ?v=<hash>
            : "public,max-age=3600";
    }
});
```

- Files referenced from CSS (fonts, background images) get no `?v=`. Either reference them from Razor through `IFileVersionProvider` (see Fonts) or rename them when they change.
- Uploads (`/media`, `/uploads`): a day or a week, or a year if every upload gets a unique file name.
- HTML: no long cache. `no-cache` or a few minutes, so a deploy shows up at once.

## 3. HTML, data and server time

LCP starts with the server's response time (TTFB). Typical wins in ASP.NET apps:

- `AsNoTracking()` and projections (`Select`) on read paths; no N+1 queries in views (watch lazy loading and loops calling services).
- Cache hot, rarely changing reads (menus, settings, profile, sitemap, feed, first page of lists) with `IMemoryCache`, `HybridCache` (.NET 9+) or the project's cache, and clear on change.
- Output caching for anonymous pages:

```csharp
builder.Services.AddOutputCache(o => o.AddBasePolicy(b => b.Expire(TimeSpan.FromMinutes(5))));
app.UseOutputCache();   // after UseRouting when it's called explicitly

[OutputCache(Duration = 600, Tags = ["posts"])]
public async Task<IActionResult> Post(string slug) { ... }

// on publish or edit
await outputCacheStore.EvictByTagAsync("posts", ct);
```

Output caching skips authenticated requests and responses that set cookies by default. Pages with antiforgery tokens or per-visitor content are therefore not cached, which is correct.

## 4. Images

- **Size attributes:** every `<img>` has `width` and `height` (the intrinsic size; CSS can still scale it). This alone removes most CLS.
- **The LCP image** (hero, banner, first large image): no `loading="lazy"`, add `fetchpriority="high"`. If it's a CSS background, preload it: `<link rel="preload" as="image" href="..." fetchpriority="high">`.
- **Everything below the fold:** `loading="lazy" decoding="async"`.
- **Responsive sizes:** generate a few widths at upload (for example 480, 960, 1600) and use `srcset` and `sizes`, so phones don't download desktop images.
- **Formats:** WebP (or AVIF) for page images; PNG or JPEG for `og:image`.
- **Alt text:** describes the image for someone who can't see it; `alt=""` only for decorative images. Also used by image search.

**Images inside stored HTML** (CMS, Markdown, rich-text editor) usually miss all of this. The approach that worked: enrich the HTML at render time and cache it, rather than rewriting stored content.

- `width`/`height` read from the image file header (ImageSharp `Image.Identify(path)`, or `SKCodec.Create(path).Info` with SkiaSharp), cached by path and last write time. Check the image library's license for the project's use.
- `alt` from the media library's stored alt text, else a readable version of the file name (`index-ordering_v2.png` → "Index ordering v2"). Skip names that don't read as words (hashes, GUIDs, `IMG_2041`); report those to the author instead.
- `loading="lazy"` and `decoding="async"`, but not on the first image when the page has no banner above it.
- Never overwrite a value the author set.

```csharp
public sealed partial class ContentImages(IImageSizeLookup sizes)
{
    [GeneratedRegex(@"<img\b[^>]*>", RegexOptions.IgnoreCase)]
    private static partial Regex ImgTag();

    public string Prepare(string html) => ImgTag().Replace(html, m => Enrich(m.Value));

    private string Enrich(string tag)
    {
        var src = Attr(tag, "src");
        if (src is null) return tag;

        var add = new List<string>();
        if (Attr(tag, "width") is null && Attr(tag, "height") is null && sizes.Find(src) is { } size)
            add.Add($"width=\"{size.Width}\" height=\"{size.Height}\"");
        if (Attr(tag, "alt") is null && AltText.FromFileName(src) is { } alt)
            add.Add($"alt=\"{WebUtility.HtmlEncode(alt)}\"");
        if (Attr(tag, "loading") is null) add.Add("loading=\"lazy\"");
        if (Attr(tag, "decoding") is null) add.Add("decoding=\"async\"");

        if (add.Count == 0) return tag;
        var end = tag.EndsWith("/>") ? tag.Length - 2 : tag.Length - 1;
        return tag[..end].TrimEnd() + " " + string.Join(' ', add) + tag[end..];
    }

    private static string? Attr(string tag, string name)
    {
        var m = Regex.Match(tag, $@"\s{name}\s*=\s*""([^""]*)""", RegexOptions.IgnoreCase);
        return m.Success ? m.Groups[1].Value : null;
    }
}
```

A regex is acceptable for HTML the site's own editor produces. For arbitrary HTML use AngleSharp or HtmlAgilityPack if the project already references one.

When mapping an image URL to a file path:
- Treat only `http`/`https` (and `//host`) as absolute URLs, and only the site's own host as local (see SKILL.md gotcha 2).
- URL-decode the path.
- Resolve it with `Path.GetFullPath` and check it stays under the media root, so `../` can't escape.

## 5. Fonts

Google Fonts and other font CDNs cost a DNS lookup, connection and TLS handshake to two extra hosts before text renders, and send every visitor's IP to a third party (a GDPR issue in the EU). Self-host:

1. Get the WOFF2 files with their `unicode-range` subsets (the Google Fonts CSS for a modern browser lists them; Fontsource packages ship them too). Variable fonts cover all weights in one file.
2. Put them under `wwwroot/fonts/<family>/` with the font's license file (OFL requires it).
3. Inline the `@font-face` rules in the layout `<head>` (saves a request), with versioned URLs so they can be cached for a year, and `font-display: swap` (or `optional` to avoid the swap shift).
4. Preload only the one file used above the fold, usually the Latin subset of the body font. Preloading every file delays everything else.
5. Remove the `preconnect` and stylesheet links to the font host, and tighten the CSP (`font-src 'self'`, drop the font host from `style-src`).

```cshtml
@inject Microsoft.AspNetCore.Mvc.ViewFeatures.IFileVersionProvider Versions
@{
    string Font(string file) => Versions.AddFileVersionToPath(Context.Request.PathBase, "/fonts/" + file);
}
<link rel="preload" href="@Font("inter/inter-latin.woff2")" as="font" type="font/woff2" crossorigin />
<style>
@@font-face{font-family:'Inter';font-style:normal;font-weight:400 700;font-display:swap;src:url(@Font("inter/inter-latin.woff2")) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
</style>
```

(`@@` escapes `@` in Razor. Add one `@font-face` per subset file; the browser downloads only the subsets a page uses.)

## 6. JavaScript and CSS

- **Script loading:** scripts in `<head>` get `defer` (or move them to the end of `<body>`). `type="module"` is deferred already.
- **Per-page scripts:** load page-specific scripts only on that page, through `@section Scripts`. The default template already does this for jQuery validation; keep it that way, and check that layouts don't load form libraries everywhere.
- **Icon libraries:** ship only the icons in use. The real site went from a 357 KB icon library to a 19 KB subset of 95 icons, with the full library as a lazy fallback. Icon fonts: subset them, or switch to inline SVG.
- **Unused libraries:** remove them. A Bootstrap bundle nobody calls, Moment.js, a whole jQuery UI for one widget.
- **Minify and bundle CSS and JS:** WebOptimizer at runtime, or a build step (esbuild, Vite). `MapStaticAssets` compresses files but doesn't minify or bundle them.
- **Third-party scripts** (analytics, chat, embeds): load them `async`, after consent or first interaction. Use a facade for YouTube or Vimeo embeds (a thumbnail that loads the player on click).
- **Layout shift:** reserve space for anything inserted after load (cookie bars, announcement bars, ads, embeds). A bar pushed in at the top shifts the whole page.

## 7. CDN

- **Cache headers:** the CDN must respect the origin's `Cache-Control`. In Cloudflare, set Browser Cache TTL to "Respect Existing Headers", or it overrides the year-long cache on fingerprinted files and the short cache on HTML.
- **Purging:** purge after each deploy. Fingerprinted asset URLs make that mostly unnecessary for assets.
- **HTML caching:** don't cache HTML at the edge unless it's identical for every visitor (no cookies, no per-user content).
- **Protocols:** turn on HTTP/2 or HTTP/3 and Brotli at the edge.
