# Hosting, proxies and CDNs

Goal: know which layer does which job, so nothing is done twice and nothing is missed. Three SEO jobs depend on hosting:

1. **Knowing the real request.** The app needs the public scheme, host and client IP (forwarded headers).
2. **Redirecting to the canonical URL.** That covers scheme, host, slash, case and old paths.
3. **Compression and cache headers.**

**Rule: give each job to exactly one layer.**
- The same redirect in two layers makes chains (http → https at the CDN, then www → apex in the app).
- Layers that disagree make loops: the CDN talks plain http to the origin while the app forces https.
- Compression set up in two places is wasted work, or hides that one of them is broken.

Contents
1. Which layer should do what
2. Kestrel on a VM (no proxy)
3. IIS and Azure App Service (Windows)
4. Azure App Service (Linux) and Azure Container Apps
5. Containers behind nginx, Apache, YARP, Traefik or a Kubernetes ingress
6. Cloudflare
7. Azure Front Door
8. AWS (ALB, CloudFront, App Runner, Elastic Beanstalk)
9. Platform hostnames that duplicate the site
10. Windows vs Linux differences
11. Checks after any hosting change

## 1. Which layer should do what

| Job | Best layer | Why |
|---|---|---|
| http → https | Whatever terminates TLS: CDN ("Always Use HTTPS"), App Service "HTTPS Only", nginx port 80 `return 301`; the app only when nothing else does | Cheapest, and it happens before the app can be fooled by missing headers |
| www ↔ apex, platform host → custom domain | The app's canonical middleware (it knows the configured origin), or one CDN redirect rule | One place that knows the canonical host |
| Trailing slash, case, legacy routes, old slugs | The app | Needs route and content knowledge |
| Compression | The app for origin traffic; the CDN may also compress at the edge | A proxy won't re-compress a response that already has `Content-Encoding`, so the two don't fight |
| `Cache-Control` | The app sets it; the CDN respects it | The app knows which URLs are fingerprinted |
| `noindex` for staging and preview | The app, based on the environment, plus a login on staging if possible | It works the same on every host |

When the proxy config lives in the repo (nginx.conf, ingress YAML, Bicep or Terraform), it's fine to fix the scheme and host there instead. Then leave those two rules out of the app middleware, so there's still one layer per job.

## 2. Kestrel on a VM (no proxy)

- The app does everything: `UseHttpsRedirection`, `UseHsts`, the canonical middleware and compression.
- Certificates and the redirect from port 80 are the app's job too. Make sure port 80 is bound and answers with a 301.

## 3. IIS and Azure App Service (Windows)

- **Forwarded headers.**
  - In-process hosting (the ASP.NET Core Module default): the app sees the real scheme directly.
  - Out-of-process hosting: IIS integration sets up the forwarded headers for you.
  - ARR or another proxy in front of IIS: configure forwarded headers yourself (`crawl-and-index.md` §2).
- **Redirects.** Use IIS URL Rewrite rules in `web.config` or the app, not both.
  - App Service: turn on "HTTPS Only", which redirects with a 301.
  - App Service does **not** redirect www to apex, or `*.azurewebsites.net` to your domain. The app has to (§9).
- **Compression.** Either IIS dynamic compression or the app. IIS skips responses that already carry `Content-Encoding`.
- **Status codes.** The ASP.NET Core Module passes the app's 404 and 500 responses through. Don't add `<httpErrors existingResponse="Replace">` for an ASP.NET Core app, or IIS swaps your pages and can mangle status codes.
- **Deployment slots.**
  - A slot such as `myapp-staging.azurewebsites.net` is a public copy of the site.
  - Mark `ASPNETCORE_ENVIRONMENT=Staging` as a "deployment slot setting" so it stays with the slot on swap, and noindex non-production (`crawl-and-index.md` §7).
- **Health check and warm-up.** App Service health checks and slot warm-up requests may not use your custom domain. Exclude their paths from host redirects, or a redirect can make them fail.
- **File system.** It's case-insensitive, so mixed-case links work here but would break on Linux (§10).

## 4. Azure App Service (Linux) and Azure Container Apps

- **TLS** ends at the platform front end.
  - App Service Linux with the built-in .NET images sets `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true`.
  - Custom containers and Container Apps need it set, or configured forwarded headers.
- **Redirects.**
  - App Service: use "HTTPS Only".
  - Container Apps ingress redirects http to https when insecure connections are off.
  - The platform hostnames (`*.azurewebsites.net`, `*.azurecontainerapps.io`) still serve the site. Redirect them in the app (§9).
- **Environment.** The container defaults to Production, so every revision and slot is "production" unless you set the environment. Set it for staging.
- **File system.** It's case-sensitive (§10).

## 5. Containers behind nginx, Apache, YARP, Traefik or a Kubernetes ingress

- **Forwarded headers.** Trust the proxy's network, not everyone (`crawl-and-index.md` §2):
  - nginx: `proxy_set_header X-Forwarded-Proto $scheme;` and `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`
  - Apache: `ProxyPreserveHost On` and `RequestHeader set X-Forwarded-Proto "https"` in the 443 virtual host (mod_headers).
  - YARP adds `X-Forwarded-For`, `-Proto` and `-Host` by default.
  - Traefik and ingress-nginx add the `X-Forwarded-*` headers by default.
- **http → https and www.**
  - nginx: a port 80 server with `return 301 https://example.com$request_uri;` and a www server that redirects the same way.
  - Apache: `Redirect permanent / https://example.com/` in the port 80 virtual host.
  - ingress-nginx redirects to https by default when TLS is set (with a 308). `nginx.ingress.kubernetes.io/from-to-www-redirect` handles www.
  - Traefik: the `redirectScheme` and `redirectRegex` middlewares.
  - Pick these or the app middleware for scheme and host, not both.
- **Compression.**
  - nginx's `gzip on;` compresses only `text/html` unless you add `gzip_types` (CSS, JS, JSON, XML, SVG).
  - Apache uses `mod_deflate`.
  - Or let the app do it.
- **Health probes.** Exclude them from canonical redirects (`/health`, `/healthz`). Kubernetes treats 3xx as success, but a redirect to an external https host can time out.
- **Case-sensitive paths** (§10).

## 6. Cloudflare

- **SSL mode: "Full (strict)".** "Flexible" sends plain http to the origin, so an app that forces https loops forever.
- **Redirects.** "Always Use HTTPS" covers http → https, and one Redirect Rule covers www ↔ apex. The app then needs only path rules.
- **Forwarded headers.** Cloudflare sends `X-Forwarded-Proto` and `CF-Connecting-IP`. Trust Cloudflare's published IP ranges as known networks, refresh them from time to time, and refuse traffic that bypasses Cloudflare if you can.
- **Caching.**
  - Set Browser Cache TTL to "Respect Existing Headers", or Cloudflare overrides your `Cache-Control`: the year on fingerprinted files and the short cache on HTML.
  - Don't cache HTML at the edge unless it's identical for everyone.
  - Purge after a deploy.
- **Bots.** Bot and AI-crawler settings, and Cloudflare-managed robots.txt options, can block crawlers or add rules at the edge. Check the live `robots.txt` and a crawl from outside, not just the file in the repo.
- **Compression.** Brotli is on at the edge. The app can still compress for the origin hop.

## 7. Azure Front Door

- **Headers.** Front Door sends `X-Forwarded-Proto` and `X-Forwarded-Host`. Set the origin host header to the origin's own name, and build public URLs from configuration, not from the forwarded host.
- **Redirects.** Use a route or rule-set redirect for http → https (and www), with redirect type "Moved (301)" or "Permanent redirect (308)".
- **Caching.**
  - Decide whether the query string is part of the cache key.
  - Never cache responses with `Set-Cookie`.
  - Purge after a deploy.
- **Bots.** WAF bot rules can challenge crawlers. Check that Googlebot and Bingbot are allowed.

## 8. AWS (ALB, CloudFront, App Runner, Elastic Beanstalk)

- **ALB** sets `X-Forwarded-Proto` and `X-Forwarded-For`. Trust the VPC range. A listener rule on port 80 can redirect to https with a 301.
- **CloudFront:**
  - Set the viewer protocol policy to "Redirect HTTP to HTTPS" (301).
  - Choose whether to forward the `Host` header to the origin. If you don't, build URLs from configuration.
  - The cache policy decides query-string and cookie handling, and "Compress objects automatically" handles edge compression.
- **App Runner and Elastic Beanstalk** default hostnames (`*.awsapprunner.com`, `*.elasticbeanstalk.com`) duplicate the site (§9).

## 9. Platform hostnames that duplicate the site

Most platforms give the app a default hostname that keeps working after you add a custom domain. It's a full duplicate of the site:

`*.azurewebsites.net`, `*.azurecontainerapps.io`, `*.cloudapp.azure.com`, `*.herokuapp.com`, `*.fly.dev`, `*.onrender.com`, `*.up.railway.app`, `*.run.app`, `*.awsapprunner.com`, `*.elasticbeanstalk.com`, `*.ondigitalocean.app`, plus deployment slots and preview environments.

Fix:
- **Redirect.** The canonical middleware sends any host that isn't the configured one to the canonical origin with a 301, and skips health and warm-up paths.
- **Canonical tags.** They already point at the custom domain, because they're built from configuration. That helps, but a redirect is stronger.
- **Preview and staging hosts.** These must not redirect into production. They get `noindex` from their environment instead (`crawl-and-index.md` §7).
- **Audit.** The bundled audit flags a platform hostname that answers 200 (`platform-host-duplicate`).

## 10. Windows vs Linux differences

| Topic | Windows (IIS, App Service Windows) | Linux (containers, App Service Linux) |
|---|---|---|
| File and static path case | Case-insensitive: `/Media/A.PNG` finds `a.png` | Case-sensitive: wrong case is a 404. Lowercase only routes the app owns |
| `Uri.TryCreate("/x", UriKind.Absolute, ...)` | false | **true** (`file:///x`). Check the scheme is http/https before treating a value as a URL |
| `Path.Combine` with URL paths | Backslashes appear | Forward slashes. Never build URLs with `Path.Combine` |
| File timestamps | Kept on deploy | Container images and git checkouts reset them. Never use file mtime as `lastmod` or `dateModified` |
| Line endings, BOM in generated XML | Often CRLF and BOM from editors | Make generated XML and feeds start with `<?xml` |

Run the test suite on the same OS as production (`verify-and-handoff.md` §3).

## 11. Checks after any hosting change

```bash
curl -s -D - -o /dev/null http://example.com/                    # one 301 to https://example.com/
curl -s -D - -o /dev/null https://www.example.com/some/page      # one 301 to https://example.com/some/page
curl -s -D - -o /dev/null https://myapp.azurewebsites.net/       # 301 to the custom domain (or your platform host)
curl -s -D - -o /dev/null -H "Accept-Encoding: br, gzip" https://example.com/ | grep -i content-encoding
curl -s -D - -o /dev/null "https://example.com/css/site.css?v=abc" | grep -i cache-control
curl -s https://example.com/robots.txt                           # what crawlers really get, edge rules included
```

Then run `scripts/seo_audit.py` against the public URL.
