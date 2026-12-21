# Verify and hand off (step 5 and tier 5)

Goal: prove every change with tests and a second audit, then give the owner a short list of what only they can do.

Contents
1. Unit tests
2. Integration tests with WebApplicationFactory
3. Run the tests on Linux
4. Manual checks with curl
5. External validators
6. Search Console and Bing Webmaster Tools
7. After deploying
8. Final summary template

## 1. Unit tests

Cover the pure helpers with the site's real data shapes:

- URL normalization: trailing slash, case on owned prefixes only, root path, query string kept.
- Absolute URL builder: root-relative, already absolute, protocol-relative `//host/x`, paths with `%20`.
- Title builder and excerpt: empty, already contains the site name, long text cut at a word.
- Slug: diacritics, punctuation, length limit, the site's real titles.
- Alt text from file names: readable names, hashes and GUIDs left alone, `%20` decoded.
- JSON-LD builders: serialize and parse back with `JsonDocument`; `&`, quotes and `</script>` survive.

## 2. Integration tests with WebApplicationFactory

These catch pipeline bugs (missing middleware, wrong order, soft 404s) that unit tests can't. Use the project's existing test fixture for data if it has one. The canonical middleware is skipped in Development, so run these in Production mode with test configuration.

```csharp
public sealed class SeoPipelineTests(WebApplicationFactory<Program> factory)
    : IClassFixture<WebApplicationFactory<Program>>
{
    private HttpClient Client() =>
        factory.WithWebHostBuilder(b =>
            {
                b.UseEnvironment("Production");
                b.UseSetting("Site:BaseUrl", "https://example.test");
                // b.UseSetting("ConnectionStrings:Default", "..."); and other production-only settings
            })
            .CreateClient(new WebApplicationFactoryClientOptions
            {
                AllowAutoRedirect = false,
                BaseAddress = new Uri("https://example.test")
            });

    [Theory]
    [InlineData("http://example.test/blog/my-post")]
    [InlineData("https://www.example.test/blog/my-post")]
    [InlineData("https://example.test/Blog/My-Post/")]
    public async Task Url_variants_redirect_once_to_the_canonical_url(string url)
    {
        var response = await Client().GetAsync(url);

        Assert.Equal(HttpStatusCode.MovedPermanently, response.StatusCode);
        Assert.Equal("https://example.test/blog/my-post", response.Headers.Location?.ToString());
    }

    [Fact]
    public async Task Missing_content_returns_404_not_a_redirect()
    {
        var response = await Client().GetAsync("/blog/this-post-does-not-exist");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task Home_page_has_one_title_description_and_canonical_and_is_indexable()
    {
        var response = await Client().GetAsync("/");
        var html = await response.Content.ReadAsStringAsync();

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Single(Regex.Matches(html, "<title>"));
        Assert.Single(Regex.Matches(html, "<meta name=\"description\""));
        Assert.Single(Regex.Matches(html, "<link rel=\"canonical\" href=\"https://example.test/\""));
        Assert.DoesNotContain("noindex", html);
        Assert.False(response.Headers.Contains("X-Robots-Tag"));
    }

    [Fact]
    public async Task Sitemap_is_well_formed_and_lists_only_absolute_canonical_urls()
    {
        var response = await Client().GetAsync("/sitemap.xml");
        var xml = XDocument.Parse(await response.Content.ReadAsStringAsync());
        XNamespace ns = "http://www.sitemaps.org/schemas/sitemap/0.9";

        var locs = xml.Descendants(ns + "loc").Select(l => l.Value).ToList();
        Assert.NotEmpty(locs);
        Assert.All(locs, l => Assert.StartsWith("https://example.test/", l));
        Assert.All(locs, l => Assert.False(l.Length > "https://example.test/".Length && l.EndsWith('/')));
    }

    [Fact]
    public async Task Robots_txt_points_at_the_sitemap()
    {
        var body = await Client().GetStringAsync("/robots.txt");
        Assert.Contains("Sitemap: https://example.test/sitemap.xml", body);
        Assert.DoesNotContain("Disallow: /\n", body.Replace("\r", ""));
    }

    [Fact]
    public async Task Html_is_compressed()
    {
        var request = new HttpRequestMessage(HttpMethod.Get, "/");
        request.Headers.AcceptEncoding.ParseAdd("br, gzip");
        var response = await Client().SendAsync(request);
        Assert.NotEmpty(response.Content.Headers.ContentEncoding);
    }
}
```

Notes:
- `WebApplicationFactory<Program>` needs `public partial class Program;` at the end of `Program.cs` with top-level statements.
- Seed a published post with slug `my-post` through the project's test fixture, or change the test URLs to content that exists.
- Response compression only applies over HTTPS when `EnableForHttps` is on; the test client's base address is https.
- Add the post-specific checks the site needs: `og:image` absolute, `BlogPosting` JSON-LD parses, a paged list has its own canonical.

## 3. Run the tests on Linux

If production runs on Linux, run the suite there before deploying. URI parsing and file paths differ: `Uri.TryCreate("/x", UriKind.Absolute, ...)` succeeds on Linux, and file names are case-sensitive. A test that passes on Windows can fail in Linux CI, and code that passes on Windows can silently misbehave in a Linux container.

```bash
# from the repository root, with Docker
docker run --rm -v "$PWD:/src" -w /src mcr.microsoft.com/dotnet/sdk:9.0 dotnet test
```

Or a GitHub Actions job on `ubuntu-latest`, or WSL. Match the SDK image tag to the project's target framework.

## 4. Manual checks with curl

Use these when Python isn't available, or to confirm a single finding.

- On Windows PowerShell 5.1 type `curl.exe`, because `curl` is an alias for `Invoke-WebRequest` there.
- `curl -I` sends a HEAD request. MVC actions marked `[HttpGet("...")]` answer HEAD with 405, so the header check looks broken when the page is fine. Use `curl -s -D - -o /dev/null <url>` for GET headers instead. If you want HEAD to work (some link checkers use it), add `[HttpHead]` next to `[HttpGet]` or use `[AcceptVerbs("GET", "HEAD")]`.

```bash
curl -sI http://example.com/                          # 301 to https://example.com/
curl -sI https://www.example.com/                     # 301 to https://example.com/ (or the reverse, whichever is canonical)
curl -sI https://example.com/Blog/Some-Post/          # one 301 to the canonical form
curl -s -o /dev/null -w "%{http_code}\n" https://example.com/no-such-page-xyz   # 404
curl -s https://example.com/ | grep -Eio '<title>[^<]*|<meta name="(description|robots)"[^>]*|<link rel="canonical"[^>]*'
curl -sI https://example.com/ | grep -i x-robots-tag  # nothing on indexable pages
curl -sI -H "Accept-Encoding: br, gzip" https://example.com/ | grep -i content-encoding
curl -sI "https://example.com/css/site.css?v=abc" | grep -i cache-control   # max-age=31536000, immutable
curl -s https://example.com/robots.txt
curl -s https://example.com/sitemap.xml | head -c 300   # starts with <?xml, absolute https locs
```

## 5. External validators

The owner can run these in a browser after deploying:

| Check | Tool |
|---|---|
| Structured data and rich result eligibility | Google Rich Results Test, Schema.org validator |
| Speed and Core Web Vitals | PageSpeed Insights |
| How Google sees a page | Search Console → URL Inspection → Test live URL |
| LinkedIn preview | LinkedIn Post Inspector (also refreshes its cache) |
| Facebook and WhatsApp preview | Facebook Sharing Debugger |
| Feed | W3C Feed Validation Service |

## 6. Search Console and Bing Webmaster Tools

Owner tasks, in order:

1. Add a **Domain property** (DNS TXT record) so http, https, www and non-www are all covered.
2. Submit `https://example.com/sitemap.xml`.
3. Use URL Inspection to request indexing for the home page and the most important pages after big fixes.
4. Read the Pages report. What each reason usually means:

| Reason | Usual cause and fix |
|---|---|
| Duplicate without user-selected canonical | Missing canonical tags, or URL variants without redirects (tier 1) |
| Duplicate, Google chose different canonical | Canonical points at a page Google thinks differs, or internal links and sitemap use another variant |
| Alternate page with proper canonical tag | Expected for variants; no action |
| Page with redirect | Expected for old URLs; update internal links and sitemap to the final URL |
| Soft 404 | A missing page answering 200, or a near-empty page (tier 1, status codes) |
| Not found (404) | Fine for content that's gone; 301 it if a replacement exists |
| Blocked by robots.txt | Check the robots.txt rule is intended |
| Excluded by 'noindex' tag | Check it's intended; never on pages in the sitemap |
| Crawled - currently not indexed | Quality or duplication: improve content, internal links, merge thin pages |
| Discovered - currently not indexed | Crawl capacity: server speed, internal links, fewer low-value URLs |

5. After each fix is deployed, press "Validate fix" on that reason.
6. Check the Core Web Vitals report and the HTTPS report.
7. Add the site to Bing Webmaster Tools (it can import from Search Console) and submit the sitemap there too.

## 7. After deploying

- **CDN:** purge the cache, and check its settings, such as Cloudflare's Browser Cache TTL "Respect Existing Headers".
- **Audit:** run `scripts/seo_audit.py` against production and compare it with the run from before the changes.
- **Logs:** watch the logs for a day for 404 spikes (missed redirects) and redirect loops.
- **Previews:** re-scrape social previews for the key pages.
- **Patience:** search results move over one to four weeks. Don't flip canonical or redirect decisions back and forth meanwhile.

## 8. Final summary template

```markdown
# SEO changes: <site>

## Changes
| Commit | What changed | Why |
|---|---|---|

## Tests
<added tests; command run; result, e.g. "312 passed on Windows and Linux">

## Audit before and after
| Severity | Before | After |
|---|---|---|
| Critical | | |
| High | | |
| Medium | | |
| Low | | |

## Still open
- <finding> - <why not done / needs owner>

## Only you can do
- [ ] Search Console: <steps>
- [ ] CDN: <settings>
- [ ] Content: <titles, alt text, images>
```
