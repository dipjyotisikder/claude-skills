---
name: dotnet-seo
description: Audit and fix the SEO of any ASP.NET website (ASP.NET Core MVC, Razor Pages, Blazor, or legacy ASP.NET MVC 5) on any hosting, from IIS and Azure App Service to Docker or Kubernetes behind nginx, YARP or a CDN such as Cloudflare or Front Door. Covers crawling and indexing, canonical URLs and redirects, status codes, robots.txt, sitemap.xml, RSS, titles and meta descriptions, Open Graph and X cards, JSON-LD structured data, and Core Web Vitals (compression, caching, images, fonts), then verifies every fix on the running site. Use it whenever someone wants a .NET site to rank better, get indexed, show rich results or better link previews, pass Lighthouse or PageSpeed Insights, or clear Search Console reports such as "Duplicate without user-selected canonical", "Soft 404", "Page with redirect" or "Crawled - currently not indexed", or wants a sitemap, robots.txt or schema markup added to a .NET app, even if they never say "SEO". Not for keyword research or copywriting alone.
license: Apache-2.0
---

# .NET website SEO

This skill audits and fixes the SEO of an ASP.NET site, then proves each fix on the running site.

It starts from what the app in front of you actually is:
- how its pages render
- where it runs, and what sits in front of it
- where its content comes from
- what kind of site it is

The method and the traps come from production .NET sites. The code patterns are written to be adapted, not pasted.

The method in one line: **profile the setup, measure the running site, fix the highest tier first, one concern per change, then measure again.**

Most SEO damage in ASP.NET apps comes from the hosting pipeline (proxies, redirects, status codes, caching), not from missing meta tags. Much of it shows up only in HTTP responses, so read the responses as well as the code.

## Step 1: Profile the setup

Answer these before changing anything. They decide which patterns apply and which layer does each job.

| Dimension | Typical answers | Then read |
|---|---|---|
| How pages render | MVC views, Razor Pages, Blazor (static or interactive), MVC 5, a SPA calling a .NET API | `references/rendering-models.md` (MVC 5: `references/aspnet-mvc5.md`) |
| Where it runs | Kestrel on a VM, IIS, Azure App Service (Windows or Linux), a container (Docker, Kubernetes, Container Apps, ECS) | `references/hosting.md` |
| What sits in front | Nothing, nginx, Apache, YARP, Traefik, a Kubernetes ingress, Cloudflare, Azure Front Door, CloudFront | `references/hosting.md` |
| Where content comes from | EF Core or SQL, Markdown files, a headless CMS, a .NET CMS (Umbraco, Orchard Core, Piranha), hard-coded views | `references/site-types.md` |
| What kind of site | Blog or content, e-commerce, SaaS marketing plus app, docs, local business, multilingual, multi-tenant | `references/site-types.md` |

Then collect the code-level facts:

- **Framework.** Read `<TargetFramework>`.
  - `net7.0` and later have output caching.
  - `net8.0` and later have the Blazor Web App.
  - `net9.0` and later have `MapStaticAssets`.
- **Layouts and head.** Find every layout (`_Layout.cshtml` and its siblings, or `App.razor` and `MainLayout.razor`), and how the title and description are set today. A tag added to one layout is often missing from the others.
- **Pipeline order.** Read `Program.cs` (or `Startup.cs`) for forwarded headers, HTTPS redirection, compression, static files, status code pages, routing, and custom middleware.
- **Canonical origin.** Find where the public domain is configured (one per tenant on a multi-tenant site). If it isn't anywhere, it needs to be.
- **What already exists.** robots.txt, sitemap, feed, JSON-LD, Open Graph tags, redirect logic, and a test project. Infrastructure files in the repo also count: nginx.conf, ingress YAML, Bicep or Terraform, `web.config`.

Keep the profile in 5 to 10 lines. You will use it to choose and adapt the snippets in `references/`.

## Step 2: Measure the running site

Run the bundled auditor. It needs Python 3.8 or later and nothing else. It lives in this skill's folder, so call it by that full path from the project:

```bash
python <skill-folder>/scripts/seo_audit.py https://localhost:5001 --insecure --site https://example.com --out <temp-folder>/seo-before.md
```

- **Local.** Start the app with `dotnet run`.
  - `--insecure` accepts the development certificate.
  - `--site` is the public origin, so canonical URLs that point at production are judged correctly.
  - `--ignore-robots` crawls paths that robots.txt blocks (local runs only).
- **Staging behind a login.** Add `--header "Authorization: Basic <base64>"`, or any header the gate needs.
- **Production.** If the user gives the public URL, audit that too. The tool only sends GET requests, waits between them and obeys robots.txt. Production shows what local cannot: the proxy and CDN behaviour, platform hostnames, bugs that only happen on Linux, and real content. Get the URL from the user; don't guess it.
- **Where the output goes.** Write `--out` and `--json` files to a temporary folder, not the project, unless the user asks to keep them. Put the findings in your reply or in the file the user asked for.
- **No Python.** Run the same checks with `curl` (see `references/verify-and-handoff.md`).

Treat the report as leads, not verdicts. Confirm each finding in the code before you fix it.

Then check what a crawler can't see:

- Code paths that return 200 for missing content.
- Absolute URLs built from `Request.Host` or `Request.Scheme`.
- JSON-LD written with string interpolation.
- `noindex` set by environment or configuration.
- Preview, draft and share-token pages that are reachable without a login.
- Proxy and CDN rules in the repo that overlap with the app's own.

## Step 3: Triage with the priority ladder

Fix the tiers in this order. A later tier is worth little while an earlier one is broken. Perfect meta tags do nothing on a page whose canonical points at `http://localhost`, or on a site where missing pages return 302 then 200.

| Tier | Goal | Typical fixes | Read |
|---|---|---|---|
| 0 | Don't get de-indexed | Site-wide `noindex`, `Disallow: /`, a canonical pointing at the wrong host, 5xx errors, redirect loops, content that only appears after JavaScript runs | `references/crawl-and-index.md`, `references/rendering-models.md` |
| 1 | One crawlable URL per page | One 301 covering scheme, host, slash and case; platform hostnames redirected; real 404 and 410 status codes; forwarded headers; robots.txt; sitemap; `noindex` on private and thin pages | `references/crawl-and-index.md`, `references/hosting.md` |
| 2 | Each page explains itself | A unique title and description, one `h1`, a canonical link, Open Graph and X cards, JSON-LD, the `lang` attribute | `references/head-and-schema.md` |
| 3 | Fast pages (Core Web Vitals) | Compression, cache headers and fingerprinted assets, image size, lazy loading and LCP priority, self-hosted fonts, less JavaScript | `references/performance.md` |
| 4 | Discovery | RSS feed, internal links, breadcrumbs, related content, alt text, slug history, hreflang, the needs of the site type | `references/content-and-discovery.md`, `references/site-types.md` |
| 5 | Owner tasks outside the code | Search Console, Bing Webmaster Tools, CDN and platform settings, content quality | `references/verify-and-handoff.md` |

Show the user the plan before you edit code, using the audit report format below. Ask which tiers to do if the list is long. Tiers 0 and 1 are almost always worth doing at once.

## Step 4: Build it in the app's own style

Build a few central pieces rather than patching each view. Each piece is in the references with code, and each adapts to the rendering model and hosting:

1. **Canonical origin in configuration** (per tenant if multi-tenant). Every absolute URL comes from it: canonical, `og:url`, sitemap, feed, JSON-LD and emails. Don't use `Request.Host` or `Request.Scheme`.
2. **One SEO head.**
   - MVC and Razor Pages: a partial fed by a small per-page model.
   - Blazor: a `SeoHead` component rendered through `HeadOutlet`.
   - MVC 5: a layout partial.
   Every layout uses it, and it has safe defaults.
3. **One set of canonical redirect rules, each in one layer.**
   - Scheme and host go wherever TLS ends, or in the app.
   - Slash, case, legacy routes and old slugs go in the app.
   - Never put the same rule in two layers (`references/hosting.md` §1).
   - Generated links already match the canonical form (`RouteOptions.LowercaseUrls`).
4. **One robots policy.**
   - Pages are indexable by default.
   - An `X-Robots-Tag: noindex` header covers private path prefixes, and a per-page override covers thin pages.
   - Every non-production environment, slot and preview sends `noindex`.
5. **Sitemap and feed built from the content source.** True `lastmod` dates, cached, and cleared when content changes.
6. **JSON-LD from objects.** Serialize with `System.Text.Json`. Decode sanitized text to plain text first.
7. **Speed, one place per job.**
   - Compression in the app or at the edge.
   - A long cache for fingerprinted assets.
   - Image sizes and LCP priority.
   - Self-hosted subset fonts.
   - Only the JavaScript a page uses.

If the site runs on a CMS that has SEO features, configure and extend those instead of building parallel ones (`references/site-types.md` §8).

Make one commit per concern, with its tests, so each change can be reviewed and reverted alone. For example:

- "Redirect every URL variant to one canonical address in one hop"
- "Add sitemap.xml built from published posts"
- "Size and lazy-load article images"

Fit the codebase. Use its DI style, options classes, naming, folder layout and test framework. If the project has an `AGENTS.md`, a `CLAUDE.md` or a style guide, follow it over the snippet style.

## Step 5: Prove it

- **Unit tests** for pure helpers: URL normalization, the title builder, description trimming, slug creation, alt text from file names.
- **Integration tests** with `WebApplicationFactory`: redirects, 404s, head tags, a well-formed sitemap and robots.txt, and Host-header cases for multi-tenant sites. Patterns are in `references/verify-and-handoff.md`.
- **Raw HTML check.** For Blazor and SPA front ends, confirm that the raw HTML (`curl`, not a browser) contains the title, meta tags and main text.
- **Same OS as production.** If production runs on Linux, run the tests on Linux too (CI, WSL or a `dotnet/sdk` container).
- **Re-run the audit** and compare the counts before and after. Put the comparison in the final summary.
- **Owner hand-off.** List what only the owner can do: Search Console, CDN and platform settings, validators that need a browser, and content.

## Traps that recur across setups

Each of these has broken SEO on real production .NET sites. Check the ones that match the profile from step 1.

**Behind a proxy, CDN or platform front end**

1. **Absolute URLs from the request.** Behind a proxy that terminates TLS, `Request.Scheme` is `http` and `Request.Host` may be an internal name, so canonical and `og:url` point at the wrong address. Build URLs from configuration, and configure forwarded headers.
   - ASP.NET Core trusts forwarded headers only from loopback by default, so in a container they are silently ignored.
   - With that unfixed, `UseHttpsRedirection` or a canonical redirect loops.
2. **Platform hostnames serve a second copy.** `myapp.azurewebsites.net`, `*.azurecontainerapps.io`, `*.fly.dev`, `*.onrender.com` and the like keep answering 200 after you add a custom domain. 301 them to the canonical domain, and skip health and warm-up paths.
3. **Two layers doing one job.**
   - http → https at the CDN plus a host redirect in the app makes chains.
   - A CDN that talks plain http to the origin (Cloudflare "Flexible") while the app forces https makes loops.
   - Give each job one layer.
4. **The edge changes what crawlers see.** CDN cache settings can replace your `Cache-Control`; set Cloudflare's Browser Cache TTL to "Respect Existing Headers". Bot settings and managed robots.txt options can block crawlers or add rules. Check the live response, not just the repo.

**Linux and containers**

5. **`Uri.TryCreate("/media/a.png", UriKind.Absolute, out _)` returns true on Linux.** It reads the path as `file:///media/a.png`, so "is this an absolute URL?" checks treat every root-relative path as external, and `AbsolutePath` turns `%20` into `%2520`. Tests pass on Windows and fail in Linux CI. Accept a URI as absolute only when its scheme is `http` or `https`, and handle `//host/path` explicitly.
6. **Case-sensitive files.** Lowercasing every URL turns `/media/Photo.PNG` into a 404. Normalize case only on routes the app owns.
7. **File timestamps aren't content dates.** Container builds and git checkouts reset modification times. Take `lastmod` and `dateModified` from stored dates or front matter.

**The pipeline**

8. **Registered but never used.** `AddResponseCompression()` without `app.UseResponseCompression()` compresses nothing. Order matters too: compression goes before static files and endpoints. Check the pipeline, not only the service registrations.
9. **Soft 404s.** Each of these answers 200 or a redirect for a missing page:
   - `UseStatusCodePagesWithRedirects` (302, then 200)
   - a "not found" view returned with 200
   - a redirect to the home page
   - a SPA fallback (`MapFallbackToFile`) that answers 200 for every URL
   - a Blazor page that renders "not found" without setting the status
   Use `UseStatusCodePagesWithReExecute`, `NotFound()`, and the Blazor patterns in `references/rendering-models.md`.

**Razor and Blazor rendering**

10. **JSON-LD with HTML entities.** Razor HTML-encodes values inside `<script type="application/ld+json">`, so `"@Model.Name"` becomes `Tom &amp; Jerry`, and a quote breaks the JSON. HTML sanitizers and "to plain text" helpers often return encoded text too (`Dictionary&lt;string, string&gt;`).
    - Decode to plain text, then serialize an object with `System.Text.Json`. Its default encoder escapes `<`, `>` and `&`, so the output is safe inside a script tag.
    - Newtonsoft only does this with `StringEscapeHandling.EscapeHtml`.
    - Since .NET 9, the tag helper writes the type attribute as `application/ld&#x2B;json`. That's harmless.
11. **Content that only appears after JavaScript.** Interactive Blazor without prerendering, main content in streamed parts, and SPA shells all leave the HTML nearly empty. Crawlers other than Google, and every link preview, then see a blank page. The audit flags this as `content-js-only`.

**Indexing rules**

12. **`noindex` plus `Disallow` on the same URL.** A disallowed URL is never fetched, so its `noindex` is never seen, and the URL can still be indexed from links. Pick one: `noindex` (left crawlable) to keep a page out of results, or `Disallow` to save crawl budget on URLs that should never be fetched.
13. **Staging and previews get indexed.** Deployment slots, preview deployments and containers all default to Production unless told otherwise. Gate `noindex` on the environment, and test that production stays indexable.
14. **Old crawler settings.**
    - `Crawl-delay` is ignored by Google and slows Bing, Yandex and Applebot.
    - A robots meta without `max-image-preview:large` limits image previews.
    - Default robots value for indexable pages: `index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1`.

**Speed**

15. **The LCP image is lazy-loaded.** `loading="lazy"` on the hero or banner delays Largest Contentful Paint. Lazy-load only below the fold, and give the hero `fetchpriority="high"`.
16. **Third-party fonts and whole icon libraries.** A font CDN adds connections before text renders and sends visitor IPs to a third party. A full icon library for a few dozen icons is mostly dead weight; one site cut 357 KB to 19 KB with a subset. Self-host subset fonts, and ship only the icons in use.

**Data**

17. **Dates that aren't machine dates.** A display string like `<time datetime="Oct 23, 2024">`, or a JSON-LD date parsed back from one, is invalid. Write dates as ISO 8601 (`yyyy-MM-dd`, or `yyyy-MM-ddTHH:mm:ssZ` for UTC).

## Not worth the effort

Spend the time on the tiers above instead.

- **`<meta name="keywords">`.** Google has ignored it for over a decade.
- **Sitemap `<priority>` and `<changefreq>`.** Google ignores both. A true `<lastmod>` is the field that matters.
- **The old sitemap "ping" URL.** Google retired it. Use the robots.txt `Sitemap:` line and Search Console.
- **`rel="next"` and `rel="prev"`.** Google no longer uses them. Make paged lists reachable through plain `<a href>` links instead.
- **Promising FAQ or HowTo rich results.** Google limited FAQ results to a small set of authoritative sites and dropped HowTo results. Add `FAQPage` only when the FAQ is real visible content and costs little.
- **A perfect Lighthouse lab score on every page.** Field data (Core Web Vitals in Search Console) is what ranks, and admin pages don't count.
- **Exact title character counts.** Google truncates by pixel width. Aim for about 50 to 60 characters and put the distinctive words first.

## Report formats

**Audit report (before changes).** Use this template:

```markdown
# SEO audit: <site>

## Setup
<the profile from step 1: rendering, hosting, what sits in front, content source, site type>

## What I checked
<pages crawled, local or production, versions>

## Blocking issues (tier 0-1)
- <issue>: <evidence: URL, status or header, file:line> -> <fix, and which layer>

## Page signals (tier 2)
## Speed (tier 3)
## Discovery (tier 4)

## Proposed changes, in order
1. <one commit-sized change>: <files> - <why it matters>

## Only you can do
- <Search Console, CDN, platform, DNS, content items>
```

**Final summary (after changes).**

- Each change, with its commit.
- The tests that were added, and the test results on which OS.
- The audit before and after, as counts by severity.
- What is still open.
- The owner checklist.

Report test failures with their output. Never claim a check you didn't run.

## Boundaries

- **Leave external settings alone.** Don't change production settings, CDN, platform or DNS configuration, or Search Console. Give the owner the exact steps instead. Proxy config files that live in the repo are code, so change them in the same reviewable way as the rest.
- **Make `noindex` and `Disallow: /` environment-safe.** They de-index a site within days. Gate them on `!env.IsProduction()` or on configuration that defaults to indexable, and add a test proving production stays indexable.
- **Commit and push only when the user asks.**
- **Don't invent numbers.** Rankings, traffic and Core Web Vitals come from the owner's tools. Say what to measure, and where.
- **Keep an external audit gentle.** Use the default pacing and the GET-only crawler, and never send form posts to a live site.
