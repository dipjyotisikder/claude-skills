# Changelog

All notable changes to the skills in this repository are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Each skill is versioned on its own with [Semantic Versioning](https://semver.org).

## [Unreleased]

## dotnet-seo 1.0.0 - 2026-12-21

### Added

- **Workflow:** profile the setup, measure the running site, triage by impact (tiers 0 to 5), fix one concern per change, then verify.
- **Setup profile:**
  - rendering model: MVC, Razor Pages, Blazor, MVC 5, SPA with a .NET API
  - hosting: Kestrel, IIS, App Service, Container Apps, containers
  - what sits in front: nginx, Apache, YARP, Traefik, ingress, Cloudflare, Front Door, AWS
  - content source and site type
- **17 recurring traps,** grouped by setup. Examples include forwarded headers, platform hostnames, `Uri.TryCreate` on Linux, soft 404s, JSON-LD encoding, JavaScript-only content, and indexed staging sites.
- **References:**
  - crawling and indexing
  - hosting and CDNs
  - rendering models
  - head tags and structured data
  - performance (Core Web Vitals)
  - content and discovery
  - site types and content sources
  - verification and Search Console
  - ASP.NET MVC 5
- **`seo_audit.py`,** a standard-library crawler that checks:
  - redirects and status codes, and soft 404s (including missing items under real sections)
  - canonical tags, robots.txt (with Google's longest-match rules) and sitemaps
  - meta tags, Open Graph and JSON-LD
  - images, compression and caching
  - fonts loaded from third parties (including through CSS)
  - pages that only render with JavaScript
  - platform hostnames
  - private pages left indexable

  It supports `--site`, `--header`, `--json` and `--fail-on` for CI.
- **Evals:** two test cases on a sample ASP.NET Core app with planted problems.
