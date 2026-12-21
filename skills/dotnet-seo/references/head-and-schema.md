# Page signals: head tags and structured data (tier 2)

Goal: every page tells search engines and social platforms what it is, in one place, with safe defaults, so a new view can't forget it.

The code below is for MVC and Razor Pages. For Blazor, the same model becomes a `SeoHead` component rendered through `HeadOutlet`; see `rendering-models.md` §2. For MVC 5, see `aspnet-mvc5.md`.

Contents
1. The per-page model and the head partial
2. Titles and descriptions
3. Open Graph and X cards
4. JSON-LD structured data
5. Document basics: lang, charset, viewport, headings

## 1. The per-page model and the head partial

Views and controllers fill a small model; every layout renders it through one partial. This removes the usual drift where one layout has Open Graph tags and another doesn't.

```csharp
public sealed class PageMeta
{
    public string? Title { get; set; }
    public string? Description { get; set; }
    public string? CanonicalPath { get; set; }          // null = current normalized path
    public string Robots { get; set; } = SeoDefaults.Robots;
    public string OgType { get; set; } = "website";      // "article" for posts
    public string? ImageUrl { get; set; }                // absolute or root-relative
    public string? ImageAlt { get; set; }
    public int? ImageWidth { get; set; }
    public int? ImageHeight { get; set; }
    public DateTimeOffset? PublishedAt { get; set; }
    public DateTimeOffset? ModifiedAt { get; set; }
    public List<object> Schema { get; } = [];
}

public static class SeoDefaults
{
    public const string Robots = "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1";
    public const string NoIndexFollow = "noindex, follow";
}

public static class PageMetaExtensions
{
    private const string Key = "__PageMeta";

    public static PageMeta Meta(this ViewDataDictionary viewData) =>
        viewData[Key] as PageMeta ?? (PageMeta)(viewData[Key] = new PageMeta());
}
```

Fill it in a view, a controller action (`ViewData.Meta()`) or a Razor Page handler; they share the same `ViewData`:

```cshtml
@{
    var meta = ViewData.Meta();
    meta.Title = Model.Title;
    meta.Description = Model.Summary;
    meta.OgType = "article";
    meta.ImageUrl = Model.CoverImageUrl;
    meta.PublishedAt = Model.PublishedAt;
    meta.ModifiedAt = Model.UpdatedAt;
    meta.Schema.Add(Model.ToBlogPostingSchema(site));   // a small extension over Schemas.BlogPosting (section 4)
}
```

`Views/Shared/_SeoHead.cshtml`, included in the `<head>` of every layout with `<partial name="_SeoHead" />`. It reads a few more settings than `crawl-and-index.md` section 1 shows; add `HomeTitle`, `DefaultDescription`, `DefaultImagePath` and `XHandle` to the same options class:

```cshtml
@inject Microsoft.Extensions.Options.IOptions<SiteOptions> SiteOptions
@{
    var site = SiteOptions.Value;
    var meta = ViewData.Meta();
    var title = SeoText.Title(meta.Title, site.Name, site.HomeTitle);
    var description = string.IsNullOrWhiteSpace(meta.Description) ? site.DefaultDescription : meta.Description;
    var canonical = site.Absolute(meta.CanonicalPath ?? Context.Request.Path.Value ?? "/");
    var image = site.Absolute(meta.ImageUrl ?? site.DefaultImagePath);
}
<title>@title</title>
<meta name="description" content="@description" />
<meta name="robots" content="@meta.Robots" />
<link rel="canonical" href="@canonical" />

<meta property="og:type" content="@meta.OgType" />
<meta property="og:site_name" content="@site.Name" />
<meta property="og:title" content="@(meta.Title ?? title)" />
<meta property="og:description" content="@description" />
<meta property="og:url" content="@canonical" />
<meta property="og:image" content="@image" />
<meta property="og:image:alt" content="@(meta.ImageAlt ?? meta.Title ?? site.Name)" />
@if (meta.ImageWidth is > 0 && meta.ImageHeight is > 0)
{
    <meta property="og:image:width" content="@meta.ImageWidth" />
    <meta property="og:image:height" content="@meta.ImageHeight" />
}
@if (meta.OgType == "article" && meta.PublishedAt is { } published)
{
    <meta property="article:published_time" content="@published.ToString("O")" />
    <meta property="article:modified_time" content="@((meta.ModifiedAt ?? published).ToString("O"))" />
}
<meta name="twitter:card" content="summary_large_image" />
@if (!string.IsNullOrEmpty(site.XHandle))
{
    <meta name="twitter:site" content="@site.XHandle" />
}
<link rel="alternate" type="application/rss+xml" title="@site.Name" href="@site.Absolute("/feed.xml")" />
@foreach (var block in meta.Schema)
{
    <script type="application/ld+json">@JsonLd.Serialize(block)</script>
}
```

Notes:
- Only add the feed link if the site has a feed.
- `Context.Request.Path` is already normalized in production by the canonical middleware. Paged or filtered lists set `CanonicalPath` themselves (`/blog?page=2`).
- If the project sets `ViewData["Title"]` everywhere already, keep that key and read it in the partial instead of forcing a rewrite of every view.
- Remove the old duplicates from layouts and views once the partial is in, and check that the page has exactly one `<title>`, one description and one canonical.

```csharp
public static class SeoText
{
    public static string Title(string? pageTitle, string siteName, string homeTitle) =>
        string.IsNullOrWhiteSpace(pageTitle) ? homeTitle
        : pageTitle.Contains(siteName, StringComparison.OrdinalIgnoreCase) ? pageTitle
        : $"{pageTitle} | {siteName}";

    public static string Excerpt(string? text, int max = 155)
    {
        if (string.IsNullOrWhiteSpace(text)) return "";
        var clean = System.Text.RegularExpressions.Regex.Replace(text, @"\s+", " ").Trim();
        if (clean.Length <= max) return clean;
        var cut = clean.LastIndexOf(' ', max);
        return clean[..(cut > max / 2 ? cut : max)].TrimEnd(',', ';', ':', '-') + "…";
    }
}
```

## 2. Titles and descriptions

Titles are the strongest on-page signal and the headline of the search result.

- Unique per page. Put the distinctive words first, then `| Site name`.
- About 50 to 60 characters; Google truncates by pixel width.
- List pages get specific titles: "C# tutorials (page 2) | Example", "Shoes for trail running | Example". Paged lists add the page number so pages 2+ aren't duplicates.
- The home page title says what the site does, not just the brand name.

Descriptions don't affect ranking but drive clicks. Google may rewrite them.

- Unique per page, about 120 to 160 characters, a plain summary of what the reader gets.
- Generate from content (summary field, first paragraph through `SeoText.Excerpt`) when the author left it empty, never one site-wide sentence on every page.
- No HTML in the description; strip markup first.

## 3. Open Graph and X cards

These control the preview on LinkedIn, Facebook, Slack, Teams, WhatsApp, Discord and X.

- `og:image` must be an absolute URL that returns 200 without cookies. Root-relative URLs show no image.
- Size 1200×630 (1.91:1), under about 5 MB. PNG or JPEG is the safe choice; some platforms don't render WebP or AVIF previews reliably.
- Declare `og:image:width` and `og:image:height` only when they're the real size of that image.
- Posts: `og:type` `article` with `article:published_time`. Everything else: `website`.
- X reads `og:` tags for title, description and image; add `twitter:card` with `name=`, not `property=`.
- Platforms cache previews: after fixing, re-scrape with LinkedIn Post Inspector or the Facebook Sharing Debugger.
- A per-post image (banner) beats one site-wide image; fall back to the site image.

## 4. JSON-LD structured data

Structured data makes pages eligible for rich results (article dates and images, breadcrumbs, product price and stock, ratings) and gives AI answer engines clean facts. Rules:

- Describe only what's visible on the page. Hidden or invented data (fake ratings, made-up FAQs) can cost a manual action.
- Build objects in C# and serialize with `System.Text.Json`. Never write JSON by interpolating Razor values: Razor HTML-encodes them (`&amp;`, `&#x27;`) and quotes break the JSON.
- Dates as ISO 8601 with a time zone. SQLite and some EF providers give back `DateTime` with `Kind` unspecified: `new DateTimeOffset(DateTime.SpecifyKind(value, DateTimeKind.Utc))`.
- Absolute URLs from configuration.

```csharp
public static class JsonLd
{
    private static readonly JsonSerializerOptions Options = new() { WriteIndented = false };

    // The default encoder escapes <, >, & and ' so "</script>" in a value can't end the tag.
    // Don't switch to JavaScriptEncoder.UnsafeRelaxedJsonEscaping here.
    public static IHtmlContent Serialize(object value) =>
        new HtmlString(JsonSerializer.Serialize(value, Options));
}
```

Dictionaries let you use `@context` and `@type` keys directly. Leave out keys that have no value rather than writing `null`.

```csharp
public static class Schemas
{
    public static Dictionary<string, object> BlogPosting(
        string url, string headline, string description, string imageUrl,
        DateTimeOffset published, DateTimeOffset? modified,
        string authorName, string authorUrl, string publisherName, string logoUrl) => new()
    {
        ["@context"] = "https://schema.org",
        ["@type"] = "BlogPosting",
        ["mainEntityOfPage"] = url,
        ["headline"] = headline,
        ["description"] = description,
        ["image"] = new[] { imageUrl },
        ["datePublished"] = published.ToString("O"),
        ["dateModified"] = (modified ?? published).ToString("O"),
        ["author"] = new Dictionary<string, object> { ["@type"] = "Person", ["name"] = authorName, ["url"] = authorUrl },
        ["publisher"] = new Dictionary<string, object>
        {
            ["@type"] = "Organization",
            ["name"] = publisherName,
            ["logo"] = new Dictionary<string, object> { ["@type"] = "ImageObject", ["url"] = logoUrl }
        }
    };

    public static Dictionary<string, object> Breadcrumbs(params (string Name, string Url)[] items) => new()
    {
        ["@context"] = "https://schema.org",
        ["@type"] = "BreadcrumbList",
        ["itemListElement"] = items.Select((item, i) => new Dictionary<string, object>
        {
            ["@type"] = "ListItem",
            ["position"] = i + 1,
            ["name"] = item.Name,
            ["item"] = item.Url
        }).ToList()
    };
}
```

Which types to use:

| Page | Types |
|---|---|
| Every page (layout) | `WebSite` (`name`, `url`) and `Organization` (`name`, `url`, `logo`, `sameAs` social profiles), or `Person` for a personal site |
| Article, blog post, news | `BlogPosting` / `Article` / `NewsArticle` with headline, image, datePublished, dateModified, author (with `url`), publisher |
| Any page below the home page | `BreadcrumbList`, matching a visible breadcrumb |
| Product | `Product` with `offers` (`price`, `priceCurrency`, `availability`); `aggregateRating` only from real reviews shown on the page |
| Course, Event, JobPosting, Recipe, SoftwareApplication, VideoObject | The matching type, when the page really is one |
| FAQ section | `FAQPage` only if the questions and answers are visible; Google shows FAQ rich results only for a few authoritative sites now |

Skip `SearchAction` (the sitelinks search box is gone) and `HowTo` (rich result retired).

Since .NET 9, the script tag helper also processes `<script type="...">` and writes the attribute back encoded as `type="application/ld&#x2B;json"`. Browsers and Google decode it, so it is harmless. If you want clean markup, opt the element out of tag helpers with `<!script type="application/ld+json">...</!script>`.

Validate with Google's Rich Results Test and the Schema.org validator after deploying (see `verify-and-handoff.md`).

## 5. Document basics

- `<html lang="en">` (the real language; per culture on multilingual sites).
- `<meta charset="utf-8">` as the first element in `<head>`, then `viewport` (`width=device-width, initial-scale=1`), then the title.
- Exactly one `<h1>` stating the page topic; it usually matches the title without the site name. Logo and site name in the header are not `h1`.
- Headings in order (`h2` under `h1`, `h3` under `h2`), used for structure, not for font size.
- Machine-readable dates: `<time datetime="@post.PublishedAt.ToString("yyyy-MM-dd")">@post.PublishedAt.ToString("MMM d, yyyy")</time>`.
- Favicon set and `manifest` don't affect ranking, but a missing favicon shows a blank icon in mobile results.
