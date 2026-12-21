# dotnet-seo: an SEO skill for ASP.NET sites

A Claude skill that audits and fixes the SEO of ASP.NET websites:

- ASP.NET Core MVC, Razor Pages and Blazor, plus legacy ASP.NET MVC 5.
- Any hosting: IIS, Azure App Service, Docker or Kubernetes, Kestrel on a VM.
- Behind nginx, Apache, YARP, an ingress, Cloudflare, Front Door or CloudFront.

It grew out of production work on .NET sites. It adapts to the app it's working on: how pages render, where it runs, what sits in front of it, where content comes from, and what kind of site it is.

## What it does

1. **Profiles the setup.** Rendering model, hosting, proxy or CDN, content source (EF Core, Markdown, headless CMS, .NET CMS), and site type (blog, e-commerce, SaaS, docs, local business, multilingual, multi-tenant).
2. **Measures the running site** with a bundled crawler. It checks:
   - redirects and status codes
   - canonical tags, robots.txt and the sitemap
   - meta tags, Open Graph and JSON-LD
   - images, compression and caching
   - platform hostnames, and pages that only render with JavaScript
3. **Ranks the problems,** from "this de-indexes your site" down to "nice to have".
4. **Fixes them in the app's own style:**
   - one canonical-URL rule set, with each rule in one layer (app, proxy or CDN)
   - one SEO head (a partial or a Blazor component)
   - a sitemap and feed built from your content
   - JSON-LD from C# objects
   - speed fixes
   - one commit per concern, each with tests
5. **Proves it** with integration tests, a second audit, and a checklist of what only you can do (Search Console, CDN and platform settings, content).

## Install

**Claude Code: plugin marketplace (recommended).**

```text
/plugin install dotnet-seo --marketplace dipjyotisikder/claude-skills
```

**Claude Code: copy the folder.** Copy `skills/dotnet-seo` into one of these:
- `~/.claude/skills/` for all your projects
- `<your repo>/.claude/skills/` for one project, shared with your team through git

**Claude apps.** Zip the `dotnet-seo` folder and upload it under Settings → Capabilities → Skills.

## Use

Ask in your own words, for example:

- "Audit the SEO of this ASP.NET Core app and tell me what to fix first"
- "Search Console says 'Duplicate without user-selected canonical' and 'Soft 404'. Fix it"
- "Our Blazor site doesn't show up on Google"
- "Add a sitemap, robots.txt and structured data to my blog"
- "Why is my site slow on PageSpeed Insights?"

Or call it by name with `/dotnet-seo`.

## Run the auditor yourself

The crawler needs only Python 3.8 or later, with no packages:

```bash
python scripts/seo_audit.py https://example.com --out seo-report.md
python scripts/seo_audit.py https://localhost:5001 --insecure --site https://example.com
python scripts/seo_audit.py https://staging.example.com --header "Authorization: Basic <base64>" --fail-on high
```

It only sends GET requests, waits between them, obeys robots.txt and skips action links (logout, delete, download). Run `--help` for all options.

## What's inside

| File | What it covers |
|---|---|
| `SKILL.md` | The workflow, the setup profile, the priority ladder, 17 recurring traps, and the report formats |
| `references/crawl-and-index.md` | Canonical origin, forwarded headers, one-hop redirects, status codes, slug history, robots.txt, noindex, sitemap |
| `references/hosting.md` | Which layer does what on Kestrel, IIS, App Service, Container Apps, nginx, Apache, YARP, Traefik, ingress, Cloudflare, Front Door and AWS; platform hostnames; Windows vs Linux |
| `references/rendering-models.md` | MVC, Razor Pages, Blazor (render modes, head tags, 404s, redirects), SPAs with a .NET API, Minimal APIs and htmx |
| `references/head-and-schema.md` | Per-page meta model and head partial, titles and descriptions, Open Graph and X cards, JSON-LD |
| `references/performance.md` | Core Web Vitals: compression, static asset caching, output caching, images, fonts, JS and CSS, CDN |
| `references/content-and-discovery.md` | Internal links, pagination, slugs, RSS, hreflang, thin pages, IndexNow, AI search |
| `references/site-types.md` | Blog, e-commerce, SaaS, docs, local business, multi-tenant; content from EF Core, Markdown, headless CMS or a .NET CMS |
| `references/verify-and-handoff.md` | Unit and integration tests, Linux runs, curl checks, validators, Search Console guide |
| `references/aspnet-mvc5.md` | The same fixes for .NET Framework / MVC 5 |
| `scripts/seo_audit.py` | The crawler and auditor |
| `evals/` | Test cases (a sample ASP.NET Core app with planted problems) for checking changes to the skill |

## License

Apache License 2.0. See `LICENSE` and `NOTICE` at the repository root.

Made by Dipjyoti Sikder · https://dipjyotisikder.com
