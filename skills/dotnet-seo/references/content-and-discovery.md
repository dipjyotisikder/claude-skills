# Discovery: links, feeds, URLs and languages (tier 4)

Goal: crawlers find every page through links, readers and aggregators can follow the site, and URLs stay stable.

Contents
1. Internal links and breadcrumbs
2. Lists, pagination and infinite scroll
3. Slugs
4. RSS or Atom feed
5. Multilingual sites (hreflang)
6. Thin and duplicate pages
7. IndexNow (optional)
8. AI search and llms.txt
9. Content signals the owner controls

## 1. Internal links and breadcrumbs

- Links are real `<a href="/path">` elements. Crawlers don't click buttons or run `onclick` navigation.
- Every indexable page is linked from at least one other page. Pages that appear only in the sitemap ("orphans") rank poorly.
- Posts and products link to related items (same tag or category, "next" or "previous", "up next"). The list must be server-rendered, not loaded by JavaScript after scroll.
- Anchor text says what the target is ("index ordering in SQL Server"), not "click here".
- Breadcrumbs visible on the page plus `BreadcrumbList` JSON-LD with the same items (`head-and-schema.md`).
- Tag and category links point at the canonical list URL (lowercase, no trailing slash) so they don't hit a redirect.

## 2. Lists, pagination and infinite scroll

- Each page of a list has its own URL (`/blog?page=2` or `/blog/page/2`), reachable through a plain link, with a self-referencing canonical and a title that includes the page number.
- Infinite scroll and "load more" are fine for readers, but they need that paged URL behind them: render a normal "Older posts" link that the script hijacks. Without it, crawlers see only the first page, and old content is reachable only from the sitemap.
- Page numbers past the end answer 404.
- `rel="next"` and `rel="prev"` are optional; Google ignores them.

## 3. Slugs

- Lowercase, words separated by hyphens, ASCII. Remove diacritics and drop filler, but keep it readable.
- Stable: changing a slug keeps the old one as a 301 (`crawl-and-index.md` section 5).
- No IDs or dates in the URL unless the site already uses them; if it does, keep the scheme.

```csharp
public static partial class Slug
{
    public static string From(string text)
    {
        var normalized = text.Normalize(NormalizationForm.FormD);
        var sb = new StringBuilder(normalized.Length);
        foreach (var c in normalized)
            if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark)
                sb.Append(char.ToLowerInvariant(c));
        var slug = NonWord().Replace(sb.ToString(), "-").Trim('-');
        return slug.Length <= 80 ? slug : slug[..80].TrimEnd('-');
    }

    [GeneratedRegex("[^a-z0-9]+")]
    private static partial Regex NonWord();
}
```

`C# 13 & .NET 9: what's new?` becomes `c-13-net-9-what-s-new`. If that matters, map `#` to `sharp` and drop apostrophes before applying the regex. Add unit tests with the site's real titles.

## 4. RSS or Atom feed

Feed readers, newsletter tools, aggregators and some AI tools follow feeds, and every feed item is a crawl hint. Worth it for any site that publishes posts, news or changelogs.

```csharp
public async Task<string> BuildRssAsync(CancellationToken ct)
{
    XNamespace atom = "http://www.w3.org/2005/Atom";
    var posts = await db.Posts.AsNoTracking()
        .Where(p => p.IsPublished)
        .OrderByDescending(p => p.PublishedAt)
        .Take(20)
        .Select(p => new { p.Title, p.Slug, p.Summary, p.PublishedAt })
        .ToListAsync(ct);

    var channel = new XElement("channel",
        new XElement("title", site.Name),
        new XElement("link", site.Absolute("/")),
        new XElement("description", site.DefaultDescription),
        new XElement("language", "en"),
        new XElement(atom + "link",
            new XAttribute("href", site.Absolute("/feed.xml")),
            new XAttribute("rel", "self"),
            new XAttribute("type", "application/rss+xml")));

    foreach (var p in posts)
    {
        var url = site.Absolute($"/blog/{p.Slug}");
        channel.Add(new XElement("item",
            new XElement("title", p.Title),
            new XElement("link", url),
            new XElement("guid", new XAttribute("isPermaLink", "true"), url),
            new XElement("pubDate", p.PublishedAt.ToUniversalTime().ToString("R", CultureInfo.InvariantCulture)),
            new XElement("description", p.Summary)));
    }

    var rss = new XElement("rss", new XAttribute("version", "2.0"),
        new XAttribute(XNamespace.Xmlns + "atom", atom), channel);
    return "<?xml version=\"1.0\" encoding=\"utf-8\"?>" + rss.ToString(SaveOptions.DisableFormatting);
}

[HttpGet("/feed.xml")]
public async Task<IActionResult> Feed(CancellationToken ct) =>
    Content(await feeds.BuildRssAsync(ct), "application/rss+xml; charset=utf-8");
```

Notes:
- **Discovery:** advertise the feed on every page with `<link rel="alternate" type="application/rss+xml" title="..." href="https://example.com/feed.xml">`. The head partial in `head-and-schema.md` already does this.
- **Dates:** `pubDate` uses RFC 1123 (`"R"`); `XElement` escapes text values for you.
- **Contents:** the feed holds only published items, with canonical URLs.
- **Caching:** cache the feed and clear it on publish, like the sitemap.
- **Add-ons:** categories (`<category>`) and `dc:creator` are nice extras; full content (`content:encoded`) is the owner's choice.

## 5. Multilingual sites (hreflang)

Only for sites with the same content in several languages or regions.

- **URLs:** one URL per language (`/en/...`, `/de/...`, or subdomains), set with route-based `RequestLocalization`. Don't use cookies or `Accept-Language` alone, because crawlers don't send them.
- **Tags:** each page lists every language version, including itself, plus `x-default`. The links must be reciprocal, with absolute URLs.

```html
<link rel="alternate" hreflang="en" href="https://example.com/en/pricing" />
<link rel="alternate" hreflang="de" href="https://example.com/de/preise" />
<link rel="alternate" hreflang="x-default" href="https://example.com/en/pricing" />
```

- **Canonical and lang:** each language version is self-canonical (never canonical to the English page), with `<html lang>` set per culture.
- **No forced redirects:** don't redirect by IP or `Accept-Language`. Offer a language switcher instead.

## 6. Thin and duplicate pages

- **Thin lists:** tag or category pages with one or two items, and internal search results, get `noindex, follow`. The links on them still count.
- **Duplicates:** print views, `?sort=` and `?view=` variants, and session or tracking parameters get a canonical to the main URL.
- **Placeholders:** empty or "coming soon" pages are left out of the sitemap and get `noindex` until they have content.
- **Short posts:** these are a content question for the owner, not a technical one.

## 7. IndexNow (optional)

Bing, Yandex, Seznam and Naver accept instant URL notifications; Google doesn't use IndexNow.

1. **Key file:** generate a key and serve it at `/<key>.txt`, containing the key.
2. **Notify:** on publish, update or delete, send `POST https://api.indexnow.org/indexnow` with `{ "host": "example.com", "key": "<key>", "urlList": ["https://example.com/blog/new-post"] }`.
3. **Run it in the background:** do it in a background job or a queue, with retries, never inline in the request.

Only add it if the owner cares about Bing traffic (Bing also feeds ChatGPT search and DuckDuckGo results).

## 8. AI search and llms.txt

- **Crawling and citation:** AI answer engines cite pages they can crawl. Whether to allow their crawlers is the owner's choice (`crawl-and-index.md` section 6).
- **What makes a page easy to quote:** clear headings, a direct answer near the top, real dates and authors, and structured data. The same things help classic search.
- **`llms.txt`:** a proposed Markdown index of the site for language models. No major search engine has said it uses it for ranking. Add it only if the owner wants it; it's cheap, but not a priority.

## 9. Content signals the owner controls

Give the owner this list; the code can support it but not write it.

- **Titles and summaries:** each piece has a specific, honest title and summary.
- **Authors:** an author page with a real name, photo, experience, and links to profiles (`sameAs` in JSON-LD).
- **Dates:** visible published and updated dates, kept true. Update old posts and bump `dateModified` only when content really changed.
- **Images:** alt text written for each image in the media library.
- **Pruning:** remove or merge outdated, overlapping posts (and 301 them to the merged one).
