# Rendering models: MVC, Razor Pages, Blazor, SPAs

Goal: make sure crawlers and link previews get the full page as HTML, with the right status code and head tags, whatever renders it. Google runs JavaScript, but late and not always. Bing only partly does, and most social, chat and AI crawlers don't. Server-rendered HTML is what reaches everyone.

Contents
1. MVC and Razor Pages
2. Blazor Web App (.NET 8+)
3. SPAs and standalone Blazor WebAssembly with a .NET API
4. Minimal APIs, htmx and other server-rendered setups
5. ASP.NET MVC 5

## 1. MVC and Razor Pages

They share the pipeline, so `crawl-and-index.md`, `head-and-schema.md` and `performance.md` apply unchanged. What differs in Razor Pages:

- **Head values:** set them in the `PageModel` handler through `ViewData`. `ViewData.Meta()` from `head-and-schema.md` works the same way. The layout renders the shared `_SeoHead` partial.
- **Missing content:** `return NotFound();` from `OnGet` (and `OnGetAsync`). Never render a "not found" page with 200.
- **Redirects:** `return RedirectToPagePermanent("/Blog/Post", new { slug = post.CurrentSlug });` for an old slug.
- **Routes:** templates live in `@page "{slug}"`. Conventions (`AddRazorPagesOptions`) can add friendly routes; keep one route per page, or redirect the extras.
- **Handler URLs:** `?handler=` URLs (from forms and AJAX) aren't pages. Keep them out of links and the sitemap, and noindex anything that renders HTML through them.
- **Lowercase URLs:** `RouteOptions.LowercaseUrls` applies to links generated for Razor Pages too.

## 2. Blazor Web App (.NET 8+)

### Render modes

| Mode | What crawlers get | SEO verdict |
|---|---|---|
| Static server rendering (the default for a page with no render mode) | Full HTML | Best for public content |
| Interactive Server, WebAssembly or Auto **with prerendering** (the default) | Full HTML first, interactivity later | Fine. Avoid loading the data twice with persistent component state |
| Interactive **without** prerendering (`prerender: false`) | An empty shell | Bad for any page that should rank or be shared |
| Streaming rendering (`[StreamRendering]`) | The first part of the response; streamed parts are applied by script | Keep the title, meta tags and main text out of the streamed part |

Public pages (home, articles, products, docs) should use static rendering, or interactive with prerendering. The bundled audit flags pages whose HTML has almost no text (`content-js-only`).

### Head tags

`App.razor` renders `<HeadOutlet />`; pages contribute through `<PageTitle>` and `<HeadContent>`. Build one `SeoHead` component, the Blazor version of the partial in `head-and-schema.md`:

```razor
@* Components/SeoHead.razor *@
@using System.Text.Json
@inject Microsoft.Extensions.Options.IOptions<SiteOptions> SiteOptions
@inject NavigationManager Navigation

<PageTitle>@SeoText.Title(Title, Site.Name, Site.HomeTitle)</PageTitle>
<HeadContent>
    <meta name="description" content="@(Description ?? Site.DefaultDescription)" />
    <meta name="robots" content="@Robots" />
    <link rel="canonical" href="@Canonical" />
    <meta property="og:type" content="@OgType" />
    <meta property="og:title" content="@(Title ?? Site.HomeTitle)" />
    <meta property="og:description" content="@(Description ?? Site.DefaultDescription)" />
    <meta property="og:url" content="@Canonical" />
    <meta property="og:image" content="@Site.Absolute(ImageUrl ?? Site.DefaultImagePath)" />
    <meta name="twitter:card" content="summary_large_image" />
    @foreach (var block in Schema)
    {
        @((MarkupString)$"<script type=\"application/ld+json\">{JsonSerializer.Serialize(block)}</script>")
    }
</HeadContent>

@code {
    private SiteOptions Site => SiteOptions.Value;
    private string Canonical => Site.Absolute(CanonicalPath ?? new Uri(Navigation.Uri).AbsolutePath);

    [Parameter] public string? Title { get; set; }
    [Parameter] public string? Description { get; set; }
    [Parameter] public string? CanonicalPath { get; set; }
    [Parameter] public string Robots { get; set; } = SeoDefaults.Robots;
    [Parameter] public string OgType { get; set; } = "website";
    [Parameter] public string? ImageUrl { get; set; }
    [Parameter] public IReadOnlyList<object> Schema { get; set; } = [];
}
```

- `<script>` tags can't be written directly in a `.razor` file (compiler error RZ9992), so the JSON-LD goes out through `MarkupString`.
- `JsonSerializer`'s default encoder escapes `<`, `>` and `&`, so a value can't close the tag. Never use `UnsafeRelaxedJsonEscaping` here.
- Use it on a page: `<SeoHead Title="@post.Title" Description="@post.Summary" OgType="article" ImageUrl="@post.CoverImage" Schema="@schema" />`.

### Status codes

- **Unmatched URLs** never reach a component, so routing returns 404. Give them a page with `app.UseStatusCodePagesWithReExecute("/not-found")`; recent Blazor templates wire this up.
- **A matched route whose content doesn't exist** (`/blog/{slug}` with an unknown slug) must set 404 itself:
  - .NET 10: `NavigationManager.NotFound()`, which sets 404 during static rendering and shows the router's not-found page.
  - .NET 8/9: during static rendering, take `[CascadingParameter] public HttpContext? HttpContext { get; set; }` and set `HttpContext.Response.StatusCode = 404` before rendering the not-found markup. `HttpContext` is null in interactive rendering, so do this on statically rendered pages.

### Redirects

`NavigationManager.NavigateTo` during static rendering answers with a temporary redirect. Do permanent redirects (old slugs, legacy URLs, canonical host) before Blazor runs:
- in the canonical middleware
- in a small middleware that looks up the slug history (cached) and answers 301
- or in a minimal API endpoint mapped before `MapRazorComponents`

### Everything else

- **Endpoints:** map sitemap, robots.txt and feed as minimal API endpoints before `MapRazorComponents<App>()`.
- **Static assets:** `MapStaticAssets()` plus `@Assets["app.css"]` in `App.razor` gives fingerprinted, compressed assets with long caching.
- **Enhanced navigation** fetches the next page with JavaScript for users. Crawlers load each URL normally, so every page must work as a full load (it does by default).

## 3. SPAs and standalone Blazor WebAssembly with a .NET API

When the browser builds the page (React, Angular, Vue, Svelte, or standalone Blazor WebAssembly), the HTML is an empty shell. Options, best first:

1. **Server-render the public pages.** Move marketing pages, articles and product pages to Razor Pages, MVC or a Blazor Web App with static rendering, and keep the SPA for the logged-in app.
2. **Use the front-end framework's own server rendering or static generation** (Next.js, Nuxt, Angular SSR, SvelteKit). That framework's SEO tooling then owns the head tags.
3. **Prerender at build time** for pages that rarely change.

The .NET side still owns these, and they're often wrong:

- **Soft 404s from the SPA fallback.** `app.MapFallbackToFile("index.html")` answers **200** for every unknown URL, which Search Console reports as soft 404. Fall back only for known client routes (a route list or prefix), and answer 404 for the rest.
- **Endpoints.** robots.txt, the sitemap (built from the same data the SPA shows) and the feed.
- **Redirects.** The canonical host and scheme redirect, and old URLs.
- **Assets and status.** Compression and cache headers for the bundle (fingerprinted file names get a one-year cache; `index.html` must not be cached long), and real status codes from the API, so pages for missing items can show the right state.

## 4. Minimal APIs, htmx and other server-rendered setups

- **Same rules:** these work like MVC. Each page endpoint returns full HTML with one title, description and canonical; `Results.NotFound()` for missing content; `Results.Redirect(url, permanent: true)` for moves.
- **htmx partial responses:** these aren't pages. Make sure every URL that htmx pushes into the address bar (`hx-push-url`) also renders a full page on a direct load.

## 5. ASP.NET MVC 5

See `aspnet-mvc5.md`. The same tiers apply, and IIS configuration replaces middleware.
