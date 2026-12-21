# Site types and content sources

Goal: apply the parts of SEO that depend on what the site is and where its content lives. The tiers in SKILL.md stay the same; this file says what changes inside them.

Contents
1. Blog, news and newsletter sites
2. E-commerce
3. SaaS: marketing site plus app
4. Documentation sites
5. Local business and service sites
6. Multilingual sites
7. Multi-tenant and white-label sites
8. Content sources: EF Core, Markdown files, headless CMS, .NET CMS

## 1. Blog, news and newsletter sites

- `BlogPosting` (or `NewsArticle`) JSON-LD with a real author (`Person` with `url`), `datePublished` and `dateModified`.
- An author page with name, photo, background and profile links (`sameAs`).
- Paged archives with real links (`content-and-discovery.md` §2). Tag pages with one or two posts get `noindex, follow`.
- RSS feed, related posts, and visible published and updated dates.
- Newsletter "web versions" and email-only pages: noindex them, or make them proper canonical pages, never both copies indexable.
- Early-access, preview and share-token links: noindex, and never in the sitemap.

## 2. E-commerce

- **Product pages:** `Product` JSON-LD with `offers` (`price`, `priceCurrency`, `availability`, `itemCondition`), several large images, and real `aggregateRating` and `review` only when shown on the page. For merchant listings, add shipping (`shippingDetails`) and returns (`hasMerchantReturnPolicy`).
- **Variants** (size, colour):
  - Either one product URL, with variants as options and one canonical,
  - or separate URLs per variant when the content really differs, each self-canonical.
  - Pick one pattern and keep it consistent.
- **Faceted navigation** is the classic crawl trap: colour × size × brand × sort × page produces millions of URLs.
  - Make a few valuable facets indexable as clean URLs (`/shoes/trail`).
  - Give the rest `noindex, follow` and a canonical to the category.
  - Disallow the endless parameter combinations in robots.txt only when they must never be fetched.
- **Stock:**
  - Temporarily out of stock: keep the page at 200 with `availability: OutOfStock`.
  - Discontinued: 301 to the replacement or the category, or 410 if nothing fits.
- **Category pages:** crawlable pagination, unique intro text, and breadcrumbs (`BreadcrumbList`).
- **Search and checkout:** internal search results get noindex. Cart, checkout and account pages get noindex, ideally behind auth.
- **Owner tasks:** a Google Merchant Center product feed, and keeping prices in sync with the page.

## 3. SaaS: marketing site plus app

- **Marketing pages** (home, features, pricing, blog, docs) are indexable and server-rendered.
- **App pages** (dashboards, settings, anything behind login) get noindex, or are unreachable without auth.
  - Not linked from public pages, except the sign-in and sign-up entry points.
  - A login redirect (302 to `/login`) is fine for app URLs.
- **Separate hosts.** If the app runs on its own host (`app.example.com`), give that host its own robots.txt and noindex. Keep marketing content off it.
- **Auth pages.** Index the main sign-up and pricing pages; noindex password reset, email confirmation and invite pages.
- **Structured data.** `SoftwareApplication` (or `WebApplication`) with `offers` on the pricing page is optional and must match the visible prices.
- **Feeds.** A changelog or release notes page with an RSS feed helps discovery.

## 4. Documentation sites

- **Versions:**
  - One URL per page per version, with a stable "latest" path.
  - Old versions either canonical to the latest equivalent page (when the content is the same) or noindex.
  - Don't let ten copies of the same page compete.
- **Links:** sidebar and next/previous links are plain `<a href>`. Code samples are text, not images.
- **Search and breadcrumbs:** search result pages get noindex. Breadcrumbs plus `BreadcrumbList`.
- **Generated reference docs** (API references) can produce thousands of thin pages. Index the useful ones; noindex empty or stub pages.

## 5. Local business and service sites

- `LocalBusiness` (or a subtype such as `Dentist` or `Plumber`) JSON-LD with name, address, phone, opening hours and geo.
- The name, address and phone must match the visible page and the Google Business Profile exactly.
- One page per location, each with unique content (directions, team, services), not the same text with a city name swapped.
- **Owner tasks:** claim and maintain the Google Business Profile and the main directory listings. Reviews live there, not in self-written schema.

## 6. Multilingual sites

See `content-and-discovery.md` §5 (hreflang, one URL per language, no forced redirects by IP or `Accept-Language`).

## 7. Multi-tenant and white-label sites

One app serving many domains needs the canonical origin per tenant, not one global setting.

- **Origin:** resolve the tenant from the host against a **known list** of tenant domains, then read that tenant's `BaseUrl` from its configuration. Never echo an unvalidated `Host` header into canonical, og:url, sitemap or emails (`AllowedHosts` and host filtering help).
- **Unknown hosts** (an IP address, a stray DNS record, a parked domain) get 404 or 421, not the default tenant's site with 200.
- **Per-tenant endpoints:** robots.txt, sitemap and feed endpoints build their content for the resolved tenant, with absolute URLs on the tenant's own domain.
- **Shared content.** The same article on several tenants is duplicate content. Either canonical every copy to the primary tenant, or noindex the copies.
- **Non-production tenants:** trial, preview and staging tenants get noindex.
- **Tests:** add an integration test per tenant type with different `Host` headers.

## 8. Content sources

### EF Core or another SQL store

- **Dates:**
  - `lastmod` and `dateModified` come from `UpdatedAt ?? PublishedAt`.
  - Check what bumps `UpdatedAt`: view counters, background jobs or bulk updates touching rows make every page look "modified" daily, so Google stops trusting the dates.
  - If that happens, keep a separate `ContentUpdatedAt` that only editorial changes set.
- **Slug history:** a table with one current slug per item (`crawl-and-index.md` §5).
- **Caches:** clear the sitemap, feed and page caches on save, through the service that saves, a `SaveChanges` interceptor or domain events.
- **Reads:** `AsNoTracking()` and projections on public read paths.

### Markdown or other files in the repository

- **Dates:** published and updated dates come from front matter. Never use file modification times: container builds and git checkouts reset them, so every post looks new on every deploy.
- **Slugs:** from front matter or the file name, with old slugs listed in front matter (`redirect_from`) and turned into 301s at startup.
- **Index:** build the post index once at startup (or at build time), and generate the sitemap and feed from it.
- **Validation:** add a test that every file has a title, description, date and unique slug, so a bad file fails CI instead of shipping a broken page.

### Headless CMS (Contentful, Sanity, Strapi, Storyblok and similar)

- **Webhooks:** on publish, update or delete, a webhook clears the page, sitemap and feed caches (and sends IndexNow, if used).
- **Preview endpoints:** token-protected and noindex.
- **Images:** take width, height and alt text from the CMS's image metadata, and use the CMS image API for `srcset` sizes and formats.
- **Redirects** managed in the CMS (renamed entries) are loaded into the app's redirect map. Check for chains.
- **SEO fields:** content models get explicit SEO fields (meta title, meta description, social image, noindex), with fallbacks in the head model.

### .NET CMS (Umbraco, Orchard Core, Piranha, Kentico, Optimizely)

- **Use what's there first.** These platforms ship SEO features or well-known packages: meta fields, sitemaps, and redirect management. Umbraco, for example, records renamed pages and redirects their old URLs; Orchard Core has Sitemaps and SEO modules.
- **Extend, don't duplicate.** Configure and extend them rather than building a second sitemap or a parallel meta system, and check that the CMS's own output follows the rules here (one canonical, real 404s, ISO dates, absolute URLs).
- **Pipeline:** the hosting, pipeline and speed tiers (forwarded headers, redirects, compression, caching, images) still apply to the ASP.NET app underneath.
