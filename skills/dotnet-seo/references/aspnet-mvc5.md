# ASP.NET MVC 5 (.NET Framework) equivalents

Use this file when the web project targets .NET Framework 4.x (`System.Web.Mvc`, `Global.asax`, `web.config`). The priorities, rules and audit are the same as for ASP.NET Core; only the mechanics differ. If the team is planning a move to ASP.NET Core, say so in the report, but don't migrate as part of SEO work.

## Canonical redirects

Prefer IIS URL Rewrite rules in `web.config`; they run before MVC and cost nothing. Order: https and host first, then the trailing slash, then lowercase, each ending in a 301. Merge them into one redirect where possible to avoid chains.

```xml
<system.webServer>
  <rewrite>
    <rules>
      <rule name="Canonical host and https" stopProcessing="true">
        <match url="(.*)" />
        <conditions logicalGrouping="MatchAny">
          <add input="{HTTPS}" pattern="off" />
          <add input="{HTTP_HOST}" pattern="^example\.com$" negate="true" />
        </conditions>
        <action type="Redirect" url="https://example.com/{R:1}" redirectType="Permanent" />
      </rule>
      <rule name="Remove trailing slash" stopProcessing="true">
        <match url="(.+)/$" />
        <conditions>
          <add input="{REQUEST_FILENAME}" matchType="IsDirectory" negate="true" />
        </conditions>
        <action type="Redirect" url="https://example.com/{R:1}" redirectType="Permanent" />
      </rule>
      <rule name="Lowercase blog URLs" stopProcessing="true">
        <match url="^blog/.*[A-Z].*" ignoreCase="false" />
        <action type="Redirect" url="https://example.com/{ToLower:{R:0}}" redirectType="Permanent" />
      </rule>
    </rules>
  </rewrite>
</system.webServer>
```

Behind a load balancer that terminates TLS, `{HTTPS}` is always `off`; match `{HTTP_X_FORWARDED_PROTO}` against `^http$` instead.

Generated links: in `RouteConfig`, set `routes.LowercaseUrls = true;` and `routes.AppendTrailingSlash = false;`.

## Status codes

Classic soft-404 sources in MVC 5:

- `customErrors` with `redirectMode="ResponseRedirect"` (the default) sends a 302 to the error page, which then answers 200. Use `redirectMode="ResponseRewrite"`, or better, `httpErrors`:

```xml
<system.web>
  <customErrors mode="Off" />
</system.web>
<system.webServer>
  <httpErrors errorMode="Custom" existingResponse="Replace">
    <remove statusCode="404" />
    <error statusCode="404" path="/error/notfound" responseMode="ExecuteURL" />
    <remove statusCode="500" />
    <error statusCode="500" path="/error/server" responseMode="ExecuteURL" />
  </httpErrors>
</system.webServer>
```

- The error actions set the status code themselves: `Response.StatusCode = 404; Response.TrySkipIisCustomErrors = true; return View();`.
- Controllers return `HttpNotFound()` for missing entities, and `new HttpStatusCodeResult(410)` for removed ones.

## Head tags and JSON-LD

- **Head values:** use the same per-page model idea through `ViewBag`/`ViewData`, rendered by one partial (`@Html.Partial("_SeoHead")`) in every layout. The canonical origin comes from `appSettings` in `web.config` (`<add key="Site:BaseUrl" value="https://example.com" />`), never from `Request.Url`.
- **JSON-LD with Newtonsoft.Json:** it does **not** escape `<` by default, so a value containing `</script>` breaks out of the tag. Always set the escape handling:

```csharp
var json = JsonConvert.SerializeObject(schema, new JsonSerializerSettings
{
    StringEscapeHandling = StringEscapeHandling.EscapeHtml,
    NullValueHandling = NullValueHandling.Ignore
});
// in the view: <script type="application/ld+json">@Html.Raw(json)</script>
```

## Sitemap, robots.txt and feed

- **Sitemap and feed:** serve them from controller actions that build XML with `XDocument` and return `Content(xml, "application/xml", Encoding.UTF8)`. Route them in `RouteConfig` (`routes.MapRoute("Sitemap", "sitemap.xml", ...)`).
- **Dotted URLs:** add `<modules runAllManagedModulesForAllRequests="true" />`, or a handler mapping for the `.xml` path, so IIS hands URLs with dots to MVC.
- **Caching:** cache them with `[OutputCache(Duration = 3600)]`, and clear it when content changes (`HttpResponse.RemoveOutputCacheItem`).
- **robots.txt:** a static file is fine. Use a separate one per environment through a web.config transform (`Web.Release.config`), or add a `X-Robots-Tag: noindex` custom header in the staging transform.

## Compression and caching

```xml
<system.webServer>
  <urlCompression doStaticCompression="true" doDynamicCompression="true" />
  <staticContent>
    <clientCache cacheControlMode="UseMaxAge" cacheControlMaxAge="365.00:00:00" />
  </staticContent>
</system.webServer>
```

- **Dynamic compression:** it needs the IIS "Dynamic Content Compression" feature installed on the server.
- **Year-long caching:** this is safe only for versioned URLs. `System.Web.Optimization` bundles carry `?v=<hash>`. For other files under `/Content` and `/Scripts`, use a `<location path="...">` block with a shorter max age, or version the file names.
- **HTML output caching:** use `[OutputCache(Duration = 300, VaryByParam = "*", Location = OutputCacheLocation.Server)]` for anonymous pages.

## Images, fonts and scripts

These are the same as in `performance.md`:

- `width`/`height` on images, lazy loading below the fold, and `fetchpriority="high"` on the hero.
- Self-hosted WOFF2 fonts. Add `<mimeMap fileExtension=".woff2" mimeType="font/woff2" />` under `<staticContent>` if IIS doesn't serve them.
- `defer` on scripts, and bundles kept per page.

## Tests

- **Unit tests:** helpers (URL building, slugs, JSON-LD) are unit-testable in the same way.
- **Pipeline checks:** there is no `WebApplicationFactory` for MVC 5. Check the pipeline with the audit script against IIS Express or a staging server, and with the curl list in `verify-and-handoff.md`.
