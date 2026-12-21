#!/usr/bin/env python3
"""SEO audit of a running website. Python 3.8+ standard library only.

Crawls from the home page, robots.txt and the sitemap with GET requests,
then reports findings by severity with sample URLs and a fix pointer.

Examples:
  python seo_audit.py https://localhost:5001 --insecure --site https://example.com
  python seo_audit.py https://example.com --max-pages 80 --out seo-before.md --json seo-before.json
  python seo_audit.py https://staging.example.com --fail-on high

Safe by default: GET only, obeys robots.txt (unless --ignore-robots), waits
between requests, skips links that look like actions (logout, delete, download...).
"""

import argparse
import gzip
import json
import random
import re
import ssl
import string
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import unquote, urldefrag, urljoin, urlsplit, urlunsplit

VERSION = "1.0"
SEVERITIES = ["critical", "high", "medium", "low", "info"]
ASSET_EXT = re.compile(
    r"\.(css|js|mjs|map|png|jpe?g|gif|webp|avif|svg|ico|woff2?|ttf|otf|eot|pdf|zip|gz|mp4|webm|mp3|xml|txt|json)$",
    re.I,
)
ACTION_WORDS = re.compile(r"(log-?out|sign-?out|delete|remove|unsubscribe|download|/cart/add|/api/)", re.I)
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")
W3C_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2}))?)?)?$")
HTML_ENTITY = re.compile(r"&(amp|lt|gt|quot|apos|#x?[0-9a-f]+);", re.I)
FINGERPRINT = re.compile(r"([?&]v=)|([.-][0-9a-f]{8,}\.)|([.-](?=[a-z0-9]*\d)[a-z0-9]{8,}\.(css|js)$)", re.I)
FONT_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com", "use.typekit.net", "fonts.bunny.net")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")
PLATFORM_HOSTS = re.compile(
    r"\.(azurewebsites\.net|azurecontainerapps\.io|cloudapp\.azure\.com|azurestaticapps\.net|herokuapp\.com|fly\.dev|"
    r"onrender\.com|up\.railway\.app|run\.app|elasticbeanstalk\.com|awsapprunner\.com|amplifyapp\.com|"
    r"vercel\.app|netlify\.app|pages\.dev|ondigitalocean\.app)$", re.I)

FIX = {
    "home-unreachable": "Start the app or check the URL; nothing else can be audited.",
    "noindex-home": "Remove the site-wide noindex (check environment gating) - crawl-and-index.md #7",
    "robots-disallow-all": "robots.txt blocks the whole site for all crawlers - crawl-and-index.md #6",
    "canonical-foreign-host": "Canonical points at a local/staging host; build it from configured BaseUrl - crawl-and-index.md #1",
    "status-5xx": "Server errors on crawled pages; check logs",
    "redirect-loop": "Redirect loop; usually missing forwarded headers behind a proxy, or CDN SSL mode - hosting.md",
    "soft-404": "Missing pages must answer 404, not 200 or a redirect - crawl-and-index.md #4",
    "http-not-redirected": "http:// must 301 to https:// in one hop - crawl-and-index.md #3",
    "host-duplicate": "www and non-www both answer 200; 301 one to the other - crawl-and-index.md #3, hosting.md",
    "platform-host-duplicate": "A platform hostname (azurewebsites.net, fly.dev, ...) serves the site with 200; if the site has a custom domain, 301 this host to it - hosting.md",
    "content-js-only": "The HTML holds almost no text, so content seems to be rendered by JavaScript (SPA shell, Blazor without prerendering, streamed content); crawlers and link previews see an empty page - rendering-models.md",
    "redirect-temporary": "Use 301/308 for permanent URL normalization, not 302/307 - crawl-and-index.md #3",
    "redirect-chain": "More than one redirect hop; send variants to the final URL directly - crawl-and-index.md #3",
    "variant-duplicate": "URL variant (case or trailing slash) answers 200 with a self canonical - crawl-and-index.md #3",
    "internal-link-redirect": "Internal links point at redirecting URLs; link to the final URL - content-and-discovery.md #1",
    "internal-link-broken": "Internal links lead to 4xx/5xx pages",
    "sitemap-missing": "No sitemap found (robots.txt Sitemap line or /sitemap.xml) - crawl-and-index.md #9",
    "sitemap-invalid": "Sitemap is not well-formed XML - crawl-and-index.md #9",
    "sitemap-foreign-url": "Sitemap lists relative URLs or another host - crawl-and-index.md #9",
    "sitemap-url-not-200": "Sitemap lists URLs that redirect or fail - crawl-and-index.md #9",
    "sitemap-url-noindex": "Sitemap lists noindex pages - crawl-and-index.md #9",
    "sitemap-url-not-canonical": "Sitemap lists URLs whose canonical points elsewhere - crawl-and-index.md #9",
    "sitemap-lastmod": "lastmod is not a W3C date, or is the same 'now' for every URL - crawl-and-index.md #9",
    "sitemap-content-type": "Serve the sitemap as application/xml - crawl-and-index.md #9",
    "robots-missing": "robots.txt missing - crawl-and-index.md #6",
    "robots-no-sitemap": "Add 'Sitemap: https://.../sitemap.xml' to robots.txt - crawl-and-index.md #6",
    "robots-crawl-delay": "Crawl-delay slows Bing/Yandex/Applebot, Google ignores it - crawl-and-index.md #6",
    "robots-blocks-assets": "robots.txt blocks CSS/JS/images that pages need to render - crawl-and-index.md #6",
    "noindex-disallowed": "Page is noindex but robots.txt also blocks it, so crawlers never see the noindex - SKILL.md gotcha 9",
    "title-missing": "Every page needs a <title> - head-and-schema.md #1-2",
    "title-multiple": "More than one <title>; layout and view both write one - head-and-schema.md #1",
    "title-duplicate": "Same title on several pages - head-and-schema.md #2",
    "title-length": "Title very short or long (aim ~50-60 chars) - head-and-schema.md #2",
    "description-missing": "Missing meta description - head-and-schema.md #2",
    "description-duplicate": "Same description on several pages - head-and-schema.md #2",
    "description-length": "Description very short or long (aim ~120-160 chars) - head-and-schema.md #2",
    "canonical-missing": "Missing <link rel=canonical> - crawl-and-index.md #8",
    "canonical-multiple": "More than one canonical; Google ignores them all - crawl-and-index.md #8",
    "canonical-relative": "Canonical should be an absolute https URL - crawl-and-index.md #8",
    "canonical-wrong-origin": "Canonical uses another scheme/host than the site - crawl-and-index.md #1",
    "canonical-target-bad": "Canonical points at a URL that redirects or fails - crawl-and-index.md #8",
    "canonical-elsewhere": "Canonical points to another URL (fine for variants; check it's intended)",
    "noindex-page": "Page is noindex (check it's intended)",
    "private-page-indexable": "Admin/account/login-like page is indexable; add noindex or require auth - crawl-and-index.md #7",
    "lang-missing": "Add <html lang=...> - head-and-schema.md #5",
    "viewport-missing": "Add the viewport meta tag - head-and-schema.md #5",
    "h1-missing": "Page has no <h1> - head-and-schema.md #5",
    "h1-multiple": "Page has several <h1> - head-and-schema.md #5",
    "og-missing": "Open Graph tags missing - head-and-schema.md #3",
    "og-image-relative": "og:image must be an absolute URL - head-and-schema.md #3",
    "og-image-unreachable": "og:image does not load - head-and-schema.md #3",
    "og-image-format": "og:image is WebP/AVIF/SVG; PNG or JPEG previews work everywhere - head-and-schema.md #3",
    "twitter-card-missing": "Add <meta name=twitter:card> - head-and-schema.md #3",
    "jsonld-invalid": "JSON-LD does not parse; serialize with System.Text.Json - head-and-schema.md #4",
    "jsonld-html-entities": "JSON-LD text contains HTML entities (&amp; &lt; &#x27;): a value was HTML-encoded before serializing (Razor interpolation, or a sanitizer that returns encoded text); decode to plain text and serialize objects - SKILL.md gotcha 3",
    "jsonld-none": "No structured data anywhere - head-and-schema.md #4",
    "jsonld-article-fields": "Article JSON-LD missing headline/image/datePublished/author - head-and-schema.md #4",
    "jsonld-date": "JSON-LD date is not ISO 8601 - head-and-schema.md #4",
    "time-datetime-invalid": "<time datetime> must be ISO 8601 - head-and-schema.md #5",
    "img-no-alt": "Images without alt attribute - performance.md #4",
    "img-no-size": "Images without width/height (layout shift) - performance.md #4",
    "img-lazy-first": "First image is lazy-loaded; if it's the LCP image, load it eagerly - performance.md #4",
    "render-blocking-script": "Scripts in <head> without defer/async - performance.md #6 (a tiny script that must run before paint, like a theme setter, is a fair exception)",
    "third-party-fonts": "Fonts loaded from a third-party host - performance.md #5",
    "mixed-content": "http:// resources on an https page",
    "html-not-compressed": "HTML not compressed - performance.md #1",
    "asset-not-compressed": "CSS/JS not compressed - performance.md #1",
    "asset-cache-short": "Versioned asset cached < 30 days - performance.md #2",
    "asset-cache-missing": "Static asset without Cache-Control - performance.md #2",
    "html-cache-long": "HTML cached for more than a day; deploys show late - performance.md #2",
    "hsts-missing": "No Strict-Transport-Security header - crawl-and-index.md #4",
    "feed-none": "No RSS/Atom feed advertised (only matters for sites that publish posts) - content-and-discovery.md #4",
    "feed-invalid": "Feed is not well-formed XML - content-and-discovery.md #4",
    "slow-response": "Slow server response (> 1 s for HTML) - performance.md #3",
    "canonical-local-note": "Canonical points at the public site while auditing locally; pass --site to check it",
}


class Response:
    def __init__(self, url, status=0, headers=None, body=b"", elapsed=0.0, error=None):
        self.url = url
        self.status = status
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.body = body
        self.elapsed = elapsed
        self.error = error

    def header(self, name, default=""):
        return self.headers.get(name.lower(), default)

    @property
    def content_type(self):
        return self.header("content-type").split(";")[0].strip().lower()

    def text(self):
        charset = "utf-8"
        m = re.search(r"charset=([\w-]+)", self.header("content-type"), re.I)
        if m:
            charset = m.group(1)
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


class RobotsRules:
    """Google's matching: the longest matching rule wins, Allow wins a tie, * and $ supported."""

    def __init__(self, rules):
        self.rules = []
        for kind, pattern in rules:
            if kind == "disallow" and not pattern:
                continue
            anchored = pattern.endswith("$")
            body = re.escape(pattern[:-1] if anchored else pattern).replace(r"\*", ".*")
            self.rules.append((len(pattern), kind == "allow", re.compile("^" + body + ("$" if anchored else ""))))

    def allows(self, url):
        p = urlsplit(url)
        target = (p.path or "/") + ("?" + p.query if p.query else "")
        best = None
        for length, allow, rx in self.rules:
            if rx.match(target) and (best is None or length > best[0] or (length == best[0] and allow)):
                best = (length, allow)
        return True if best is None else best[1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Fetcher:
    def __init__(self, insecure, user_agent, delay, timeout, extra_headers=None):
        ctx = ssl.create_default_context()
        if insecure:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        self.opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ctx))
        self.user_agent = user_agent
        self.delay = delay
        self.timeout = timeout
        self.extra_headers = extra_headers or {}
        self.cache = {}
        self.count = 0
        self._last = 0.0

    def get(self, url, accept_encoding="gzip, deflate", accept="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            read_body=True, use_cache=True):
        key = (url, accept_encoding, read_body)
        if use_cache and key in self.cache:
            return self.cache[key]
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={
            "User-Agent": self.user_agent,
            "Accept": accept,
            "Accept-Encoding": accept_encoding,
            **self.extra_headers,
        })
        start = time.time()
        try:
            raw = self.opener.open(req, timeout=self.timeout)
            status, headers = raw.status, dict(raw.headers.items())
            body = raw.read(4_000_000) if read_body else b""
            raw.close()
        except urllib.error.HTTPError as e:
            status, headers = e.code, dict(e.headers.items()) if e.headers else {}
            try:
                body = e.read(4_000_000) if read_body else b""
            except Exception:
                body = b""
        except Exception as e:  # DNS, TLS, timeout, refused
            resp = Response(url, error=f"{type(e).__name__}: {e}", elapsed=time.time() - start)
            self._last = time.time()
            self.count += 1
            self.cache[key] = resp
            return resp
        elapsed = time.time() - start
        self._last = time.time()
        self.count += 1
        if read_body and accept_encoding != "identity":
            body = decompress(body, headers)
        resp = Response(url, status, headers, body, elapsed)
        self.cache[key] = resp
        return resp

    def follow(self, url, max_hops=10):
        """Returns (chain, final) where chain lists (url, status) for each redirect hop."""
        chain, seen, current = [], set(), url
        for _ in range(max_hops):
            resp = self.get(current)
            if resp.error or resp.status not in (301, 302, 303, 307, 308):
                return chain, resp
            location = resp.header("location")
            if not location:
                return chain, resp
            chain.append((current, resp.status))
            nxt = urljoin(current, location)
            if nxt in seen:
                return chain, Response(nxt, error="redirect loop")
            seen.add(current)
            current = nxt
        return chain, Response(current, error="too many redirects")


def decompress(body, headers):
    enc = ""
    for k, v in headers.items():
        if k.lower() == "content-encoding":
            enc = v.lower().strip()
    try:
        if enc == "gzip" or body[:2] == b"\x1f\x8b":
            return gzip.decompress(body)
        if enc == "deflate":
            try:
                return zlib.decompress(body)
            except zlib.error:
                return zlib.decompress(body, -zlib.MAX_WBITS)
    except Exception:
        return body
    return body


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.head_seen = False
        self.lang = None
        self.titles = []
        self._in_title = False
        self.metas = []
        self.links = []
        self.scripts = []  # (attrs, text, in_head)
        self._script = None
        self.h1 = 0
        self.imgs = []
        self.anchors = []
        self.times = []
        self.resources = []
        self.svg_depth = 0
        self.text_len = 0
        self.style_text = ""
        self._in_style = False
        self._hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "svg":
            self.svg_depth += 1
        elif tag == "style":
            self._in_style = True
        elif tag in ("template", "noscript"):
            self._hidden_depth += 1
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "head":
            self.in_head, self.head_seen = True, True
        elif tag == "body":
            self.in_head = False
        elif tag == "title" and self.svg_depth == 0:
            self._in_title = True
            self.titles.append("")
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
            if "stylesheet" in a.get("rel", "").lower() and a.get("href"):
                self.resources.append(a["href"])
        elif tag == "script":
            self._script = [a, "", self.in_head]
            if a.get("src"):
                self.resources.append(a["src"])
        elif tag == "h1":
            self.h1 += 1
        elif tag == "img":
            self.imgs.append(a)
            if a.get("src"):
                self.resources.append(a["src"])
        elif tag == "a" and a.get("href"):
            self.anchors.append(a)
        elif tag == "time" and "datetime" in a:
            self.times.append(a["datetime"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "script" and self._script:
            self.scripts.append(tuple(self._script))
            self._script = None

    def handle_endtag(self, tag):
        if tag == "svg" and self.svg_depth:
            self.svg_depth -= 1
        elif tag == "style":
            self._in_style = False
        elif tag in ("template", "noscript") and self._hidden_depth:
            self._hidden_depth -= 1
        elif tag == "head":
            self.in_head = False
        elif tag == "title":
            self._in_title = False
        elif tag == "script" and self._script is not None:
            self.scripts.append(tuple(self._script))
            self._script = None

    def handle_data(self, data):
        if self._in_title and self.titles:
            self.titles[-1] += data
        if self._script is not None:
            self._script[1] += data
        elif self._in_style:
            self.style_text += data
        elif not self.in_head and not self._hidden_depth and not self._in_title:
            self.text_len += len(data.strip())

    def meta(self, key, attr="name"):
        for m in self.metas:
            if m.get(attr, "").lower() == key:
                return m.get("content", "")
        return None

    def meta_any(self, key):
        v = self.meta(key, "property")
        return v if v is not None else self.meta(key, "name")


class Audit:
    def __init__(self, args):
        self.args = args
        headers = {}
        for h in args.header or []:
            name, _, value = h.partition(":")
            if name.strip() and value.strip():
                headers[name.strip()] = value.strip()
        self.fetch = Fetcher(args.insecure, args.user_agent, args.delay, args.timeout, headers)
        self.issues = defaultdict(lambda: {"severity": "info", "urls": OrderedDict(), "notes": []})
        self.pages = OrderedDict()
        self.robots = None
        self.robots_text = ""
        self.sitemap_urls = []
        self.titles = defaultdict(list)
        self.descriptions = defaultdict(list)
        self.link_targets = defaultdict(set)
        self.jsonld_seen = False
        self.feed_url = None
        self.skipped = 0

    # -- helpers -----------------------------------------------------------
    def add(self, code, severity, url=None, note=None):
        issue = self.issues[code]
        if SEVERITIES.index(severity) < SEVERITIES.index(issue["severity"]) or not issue["urls"] and not issue["notes"]:
            issue["severity"] = severity
        if url is not None:
            issue["urls"][url] = note or issue["urls"].get(url)
        elif note and note not in issue["notes"]:
            issue["notes"].append(note)

    @staticmethod
    def origin(url):
        p = urlsplit(url)
        return f"{p.scheme}://{p.netloc}".lower()

    @staticmethod
    def is_local(url):
        host = urlsplit(url).hostname or ""
        return host in LOCAL_HOSTS or host.endswith(".localhost") or host.endswith(".test")

    def same_site(self, url):
        return self.origin(url) == self.base_origin

    def normalize(self, url):
        url, _ = urldefrag(url)
        p = urlsplit(url)
        path = p.path or "/"
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))

    def allowed(self, url):
        if self.args.ignore_robots or not self.robots:
            return True
        return self.robots.allows(url)

    # -- run ---------------------------------------------------------------
    def run(self):
        started = time.time()
        base = self.args.url.rstrip("/") + "/"
        chain, home = self.fetch.follow(base)
        if home.error or home.status >= 400 or home.status == 0:
            self.add("home-unreachable", "critical", base, home.error or f"HTTP {home.status}")
            return started
        self.home_url = self.normalize(home.url)
        self.base_origin = self.origin(home.url)
        self.site_origin = (self.args.site or self.base_origin).rstrip("/").lower()
        self.local_run = self.is_local(home.url) and not self.args.site
        if chain:
            self.check_chain(base, chain, home, context="home")
        if PLATFORM_HOSTS.search(urlsplit(home.url).hostname or "") and urlsplit(home.url).hostname == urlsplit(base).hostname:
            self.add("platform-host-duplicate", "medium", home.url, "answers 200 on the platform hostname")

        self.check_robots()
        self.check_sitemaps()
        self.check_variants(home)
        self.check_soft_404()
        self.crawl(home)
        self.check_content_soft_404()
        self.check_path_variants()
        self.check_duplicates()
        self.check_link_targets()
        self.check_assets(home)
        self.check_feed()
        if not self.jsonld_seen:
            self.add("jsonld-none", "low", note="No application/ld+json on any crawled page")
        return started

    def check_chain(self, start, chain, final, context):
        statuses = [s for _, s in chain]
        if final.error and "loop" in final.error:
            self.add("redirect-loop", "critical", start, " -> ".join(u for u, _ in chain))
            return
        if any(s in (302, 303, 307) for s in statuses):
            self.add("redirect-temporary", "medium", start, f"{statuses} -> {final.url}")
        if len(chain) > 1:
            self.add("redirect-chain", "medium", start, f"{len(chain)} hops: {statuses} -> {final.url}")

    def check_robots(self):
        url = self.base_origin + "/robots.txt"
        r = self.fetch.get(url, accept="text/plain,*/*")
        if r.error or r.status != 200:
            self.add("robots-missing", "medium", url, r.error or f"HTTP {r.status}")
            return
        self.robots_text = r.text()
        groups = parse_robots_groups(self.robots_text)
        star = groups.get("*", [])
        self.robots = RobotsRules(star)
        if any(d == "/" for kind, d in star if kind == "disallow"):
            self.add("robots-disallow-all", "critical", url, "User-agent: * / Disallow: /")
        for agent in ("googlebot", "bingbot"):
            if any(d == "/" for kind, d in groups.get(agent, []) if kind == "disallow"):
                self.add("robots-disallow-all", "critical", url, f"User-agent: {agent} / Disallow: /")
        if re.search(r"^\s*crawl-delay\s*:", self.robots_text, re.I | re.M):
            self.add("robots-crawl-delay", "low", url)
        for kind, path in star:
            if kind == "disallow" and re.search(r"(\.css|\.js|/css|/js|/lib|/images|/img|/_framework|/static)\b", path, re.I):
                self.add("robots-blocks-assets", "medium", url, f"Disallow: {path}")
        sitemaps = re.findall(r"^\s*sitemap\s*:\s*(\S+)", self.robots_text, re.I | re.M)
        if not sitemaps:
            self.add("robots-no-sitemap", "low", url)
        self.robots_sitemaps = sitemaps

    def check_sitemaps(self):
        candidates = list(getattr(self, "robots_sitemaps", []))
        if not candidates:
            candidates = [self.base_origin + "/sitemap.xml"]
        seen, queue, urls = set(), deque(candidates), []
        found_any = False
        while queue and len(seen) < 6:
            sm = queue.popleft()
            fetch_url = sm
            if self.args.site and self.origin(sm) == self.site_origin and self.site_origin != self.base_origin:
                fetch_url = self.base_origin + urlsplit(sm).path
            if fetch_url in seen:
                continue
            seen.add(fetch_url)
            r = self.fetch.get(fetch_url, accept="application/xml,text/xml,*/*")
            if r.error or r.status != 200:
                continue
            found_any = True
            body = r.body
            if body[:3] == b"\xef\xbb\xbf":
                body = body[3:]
            if body[:1].isspace() and body.lstrip()[:5] == b"<?xml":
                self.add("sitemap-invalid", "high", fetch_url, "whitespace before the <?xml declaration")
                body = body.lstrip()
            try:
                root = ET.fromstring(body)
            except ET.ParseError as e:
                self.add("sitemap-invalid", "high", fetch_url, str(e))
                continue
            if r.content_type not in ("application/xml", "text/xml", "application/x-gzip", "application/gzip"):
                self.add("sitemap-content-type", "low", fetch_url, r.content_type or "none")
            tag = root.tag.split("}")[-1]
            if tag == "sitemapindex":
                for loc in root.iter():
                    if loc.tag.endswith("loc") and loc.text:
                        queue.append(loc.text.strip())
                continue
            lastmods = []
            for url_el in root:
                loc = next((c.text.strip() for c in url_el if c.tag.endswith("loc") and c.text), None)
                lm = next((c.text.strip() for c in url_el if c.tag.endswith("lastmod") and c.text), None)
                if not loc:
                    continue
                urls.append(loc)
                if lm:
                    lastmods.append(lm)
                    if not W3C_DATE.match(lm):
                        self.add("sitemap-lastmod", "low", loc, f"lastmod '{lm}'")
                if not loc.lower().startswith(("http://", "https://")):
                    self.add("sitemap-foreign-url", "high", loc, "relative URL")
                elif self.origin(loc) != self.site_origin:
                    self.add("sitemap-foreign-url", "high", loc, f"host {self.origin(loc)} != {self.site_origin}")
            if len(lastmods) >= 5:
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                if all(l.startswith(today) for l in lastmods):
                    self.add("sitemap-lastmod", "low", fetch_url, "every lastmod is today; use the real content change date")
        if not found_any:
            self.add("sitemap-missing", "high", candidates[0])
        self.sitemap_urls = list(OrderedDict.fromkeys(urls))

    def to_base(self, url):
        """Map a public (--site) URL to the audited base origin."""
        if self.origin(url) == self.site_origin and self.site_origin != self.base_origin:
            p = urlsplit(url)
            return self.base_origin + urlunsplit(("", "", p.path or "/", p.query, ""))
        return url

    def check_variants(self, home):
        host = urlsplit(home.url).hostname or ""
        if not self.is_local(home.url):
            if home.url.startswith("https://"):
                http_url = "http://" + home.url[len("https://"):]
                chain, final = self.fetch.follow(http_url)
                if final.error and "loop" in final.error:
                    self.add("redirect-loop", "critical", http_url)
                elif not chain:
                    if final.status == 200:
                        self.add("http-not-redirected", "high", http_url, "answers 200 over http")
                else:
                    if not final.url.startswith("https://"):
                        self.add("http-not-redirected", "high", http_url, f"ends at {final.url}")
                    self.check_chain(http_url, chain, final, "http")
                if not home.header("strict-transport-security"):
                    self.add("hsts-missing", "low", home.url)
            other = host[4:] if host.startswith("www.") else "www." + host
            other_url = home.url.replace(host, other, 1)
            chain, final = self.fetch.follow(other_url)
            if not final.error:
                if not chain and final.status == 200:
                    self.add("host-duplicate", "high", other_url, "answers 200 without redirect")
                elif chain:
                    self.check_chain(other_url, chain, final, "host")

    def check_soft_404(self):
        token = "".join(random.choice(string.ascii_lowercase) for _ in range(10))
        url = f"{self.base_origin}/seo-audit-missing-{token}"
        chain, final = self.fetch.follow(url)
        if final.error:
            return
        if final.status == 200:
            how = f"redirects ({[s for _, s in chain]}) then 200 at {final.url}" if chain else "answers 200"
            self.add("soft-404", "high", url, how)
        elif chain and final.status == 404:
            self.add("soft-404", "medium", url, f"redirects {[s for _, s in chain]} before the 404; answer 404 directly")

    def crawl(self, home):
        queue = deque([self.home_url])
        sitemap_sample = self.sitemap_urls
        if len(sitemap_sample) > self.args.max_pages // 2:
            step = len(sitemap_sample) / (self.args.max_pages // 2)
            sitemap_sample = [sitemap_sample[int(i * step)] for i in range(self.args.max_pages // 2)]
        for u in sitemap_sample:
            queue.append(self.normalize(self.to_base(u)))
        self.sitemap_set = {self.normalize(self.to_base(u)) for u in self.sitemap_urls}
        seen = set()
        while queue and len(self.pages) < self.args.max_pages:
            url = queue.popleft()
            if url in seen:
                continue
            seen.add(url)
            if not self.allowed(url):
                self.skipped += 1
                continue
            chain, resp = self.fetch.follow(url)
            in_sitemap = url in self.sitemap_set
            if chain:
                self.check_chain(url, chain, resp, "page")
                if in_sitemap:
                    self.add("sitemap-url-not-200", "high", url, f"redirects to {resp.url}")
                final = self.normalize(resp.url)
                if final in seen or not self.same_site(final):
                    continue
                seen.add(final)
                url = final
            if resp.error:
                if "loop" in resp.error:
                    self.add("redirect-loop", "critical", url)
                continue
            if resp.status >= 500:
                self.add("status-5xx", "critical", url, f"HTTP {resp.status}")
                continue
            if resp.status != 200:
                if in_sitemap:
                    self.add("sitemap-url-not-200", "high", url, f"HTTP {resp.status}")
                continue
            if "html" not in resp.content_type:
                continue
            links = self.check_page(url, resp, in_sitemap)
            for link in links:
                if link not in seen:
                    queue.append(link)

    def check_content_soft_404(self):
        """Probe a missing item under a real section, e.g. /blog/<missing>, where controllers often return a 200 'not found' view."""
        parents = OrderedDict()
        for u in self.pages:
            segments = [x for x in urlsplit(u).path.split("/") if x]
            if len(segments) >= 2 and not urlsplit(u).query:
                parents.setdefault("/" + "/".join(segments[:-1]), u)
        token = "".join(random.choice(string.ascii_lowercase) for _ in range(10))
        for parent in list(parents)[:2]:
            url = f"{self.base_origin}{parent}/seo-audit-missing-{token}"
            if not self.allowed(url):
                continue
            chain, final = self.fetch.follow(url)
            if final.error:
                continue
            if final.status == 200:
                how = f"redirects ({[s for _, s in chain]}) then 200 at {final.url}" if chain else "answers 200"
                self.add("soft-404", "high", url, how)

    def check_path_variants(self):
        candidates = [u for u in self.pages if urlsplit(u).path not in ("", "/") and not urlsplit(u).query
                      and not self.pages[u].get("noindex")][:3]
        for url in candidates:
            p = urlsplit(url)
            variants = []
            variants.append(urlunsplit((p.scheme, p.netloc, p.path.rstrip("/") if p.path.endswith("/") else p.path + "/", "", "")))
            if re.search("[a-z]", p.path):
                variants.append(urlunsplit((p.scheme, p.netloc, p.path.upper(), "", "")))
            for v in variants:
                if not self.allowed(v):
                    continue
                chain, resp = self.fetch.follow(v)
                if chain:
                    self.check_chain(v, chain, resp, "variant")
                    continue
                if resp.error or resp.status != 200 or "html" not in resp.content_type:
                    continue
                vp = PageParser()
                try:
                    vp.feed(resp.text())
                except Exception:
                    pass
                canon = next((l.get("href", "") for l in vp.links if "canonical" in l.get("rel", "").lower().split()), "")
                target = self.normalize(self.to_base(urljoin(v, canon))) if canon else ""
                if target != url:
                    severity = "info" if self.is_local(url) else "medium"
                    note = f"200 with canonical {canon or 'missing'}"
                    if self.is_local(url):
                        note += " (redirect middleware is often off in Development; confirm on production)"
                    self.add("variant-duplicate", severity, v, note)

    def check_page(self, url, resp, in_sitemap):
        html = resp.text()
        p = PageParser()
        try:
            p.feed(html)
        except Exception:
            pass
        info = {"status": resp.status, "time_ms": int(resp.elapsed * 1000)}
        self.pages[url] = info
        is_home = url == self.home_url

        if resp.elapsed > 1.0:
            self.add("slow-response", "low", url, f"{resp.elapsed:.2f}s")

        robots_meta = (p.meta("robots") or "") + "," + (p.meta("googlebot") or "")
        robots_header = resp.header("x-robots-tag")
        noindex = "noindex" in robots_meta.lower() or "noindex" in robots_header.lower()
        info["noindex"] = noindex
        if noindex and self.args.ignore_robots and self.robots and not self.robots.allows(url):
            self.add("noindex-disallowed", "medium", url)
        if noindex:
            if is_home:
                self.add("noindex-home", "critical", url, robots_header or robots_meta.strip(","))
            elif in_sitemap:
                self.add("sitemap-url-noindex", "high", url)
            else:
                self.add("noindex-page", "info", url)
        elif re.search(r"/(admin|administrator|account|login|signin|sign-in|register|dashboard|manage|management|cart|checkout)(/|$)",
                       urlsplit(url).path, re.I):
            self.add("private-page-indexable", "medium", url)

        titles = [t.strip() for t in p.titles]
        info["title"] = titles[0] if titles else None
        if not titles or not titles[0]:
            self.add("title-missing", "high", url)
        else:
            if len(titles) > 1:
                self.add("title-multiple", "medium", url, f"{len(titles)} titles")
            t = titles[0]
            if not noindex:
                self.titles[t].append(url)
            if len(t) < 15 or len(t) > 70:
                self.add("title-length", "low", url, f"{len(t)} chars: {t[:80]}")

        desc = p.meta("description")
        info["description"] = desc
        if not desc or not desc.strip():
            self.add("description-missing", "medium", url)
        else:
            if not noindex:
                self.descriptions[desc.strip()].append(url)
            if len(desc) < 50 or len(desc) > 170:
                self.add("description-length", "low", url, f"{len(desc)} chars")

        canon = [l.get("href", "") for l in p.links if "canonical" in l.get("rel", "").lower().split()]
        info["canonical"] = canon[0] if canon else None
        if not canon:
            if not noindex:
                self.add("canonical-missing", "high", url)
        else:
            if len(set(canon)) > 1 or len(canon) > 1:
                self.add("canonical-multiple", "high", url, ", ".join(canon))
            c = canon[0]
            if not c.lower().startswith(("http://", "https://")):
                self.add("canonical-relative", "medium", url, c)
                c = urljoin(url, c)
            c_origin = self.origin(c)
            if c_origin != self.site_origin:
                c_host = urlsplit(c).hostname or ""
                if self.is_local(c) and not self.is_local(self.site_origin):
                    self.add("canonical-foreign-host", "critical", url, c)
                elif re.search(r"(staging|stage|dev|test|preview|azurewebsites\.net|herokuapp|vercel\.app|onrender)", c_host) and c_host not in self.site_origin:
                    self.add("canonical-foreign-host", "critical", url, c)
                elif self.local_run and c_origin.startswith("https://"):
                    self.add("canonical-local-note", "info", note=f"canonical origin is {c_origin}")
                else:
                    self.add("canonical-wrong-origin", "high", url, c)
            else:
                c_base = self.normalize(self.to_base(c))
                if c_base != url:
                    self.add("canonical-elsewhere", "info", url, c)
                    if in_sitemap:
                        self.add("sitemap-url-not-canonical", "medium", url, c)
                    self.link_targets[c_base].add("canonical:" + url)

        if not p.lang:
            self.add("lang-missing", "medium", url)
        if p.meta("viewport") is None:
            self.add("viewport-missing", "medium", url)
        if p.h1 == 0:
            self.add("h1-missing", "medium", url)
        elif p.h1 > 1:
            self.add("h1-multiple", "low", url, f"{p.h1} h1 elements")

        og = {k: p.meta_any(k) for k in ("og:title", "og:description", "og:image", "og:url")}
        missing = [k for k, v in og.items() if not v]
        if missing:
            self.add("og-missing", "medium", url, ", ".join(missing))
        img = og.get("og:image")
        if img:
            if not img.lower().startswith(("http://", "https://")):
                self.add("og-image-relative", "high", url, img)
            else:
                self.check_og_image(url, img)
        if not p.meta_any("twitter:card"):
            self.add("twitter-card-missing", "low", url)

        self.check_jsonld(url, p)

        for dt in p.times:
            if not ISO_DATE.match(dt.strip()):
                self.add("time-datetime-invalid", "low", url, f'datetime="{dt}"')
                break

        no_alt = [i.get("src", "")[:80] for i in p.imgs if "alt" not in i]
        if no_alt:
            self.add("img-no-alt", "medium", url, f"{len(no_alt)} image(s), e.g. {no_alt[0]}")
        no_size = [i.get("src", "")[:80] for i in p.imgs
                   if not (i.get("width") and i.get("height")) and not i.get("src", "").startswith("data:")]
        if no_size:
            self.add("img-no-size", "medium", url, f"{len(no_size)} image(s), e.g. {no_size[0]}")
        content_imgs = [i for i in p.imgs if not i.get("src", "").startswith("data:")]
        if content_imgs and content_imgs[0].get("loading", "").lower() == "lazy":
            self.add("img-lazy-first", "low", url, content_imgs[0].get("src", "")[:80])

        blocking = [s[0].get("src") for s in p.scripts
                    if s[2] and s[0].get("src") and "defer" not in s[0] and "async" not in s[0]
                    and s[0].get("type", "").lower() != "module"]
        if blocking:
            self.add("render-blocking-script", "medium", url, ", ".join(b[:60] for b in blocking[:3]))

        fonts = [l.get("href", "") for l in p.links if any(h in l.get("href", "") for h in FONT_HOSTS)]
        fonts += [f"@import in inline <style> ({h})" for h in FONT_HOSTS if h in p.style_text]
        if fonts:
            self.add("third-party-fonts", "medium", url, fonts[0][:90])

        shell_like = p.text_len < 40 or (p.text_len < 200 and p.h1 == 0 and len(p.anchors) < 3)
        if shell_like and any(s[0].get("src") for s in p.scripts):
            self.add("content-js-only", "high", url, f"only {p.text_len} characters of text in the HTML")

        if url.startswith("https://"):
            mixed = [r for r in p.resources if r.lower().startswith("http://")]
            if mixed:
                self.add("mixed-content", "high", url, mixed[0][:90])

        if not self.feed_url:
            for l in p.links:
                if "alternate" in l.get("rel", "").lower() and l.get("type", "").lower() in (
                        "application/rss+xml", "application/atom+xml"):
                    self.feed_url = urljoin(url, l.get("href", ""))
                    break

        cc = resp.header("cache-control").lower()
        m = re.search(r"max-age=(\d+)", cc)
        if m and int(m.group(1)) > 86400 and "no-cache" not in cc:
            self.add("html-cache-long", "low", url, cc)

        links = []
        for a in p.anchors:
            href = a.get("href", "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                continue
            target = self.normalize(urljoin(url, href))
            target = self.to_base(target) if self.origin(target) == self.site_origin else target
            target = self.normalize(target)
            if not self.same_site(target):
                continue
            path = urlsplit(target).path
            if ASSET_EXT.search(path):
                continue
            if ACTION_WORDS.search(target) or "nofollow" in a.get("rel", "").lower():
                self.skipped += 1
                continue
            self.link_targets[target].add(url)
            links.append(target)
        return links

    def check_og_image(self, page, img):
        if not hasattr(self, "_og_checked"):
            self._og_checked = {}
        if img in self._og_checked or len(self._og_checked) >= 10:
            return
        fetch_url = self.to_base(img)
        r = self.fetch.get(fetch_url, accept="image/*,*/*", read_body=False)
        self._og_checked[img] = r
        if r.error or r.status != 200:
            self.add("og-image-unreachable", "medium", page, f"{img} -> {r.error or r.status}")
        elif r.content_type in ("image/webp", "image/avif", "image/svg+xml"):
            self.add("og-image-format", "low", page, f"{img} ({r.content_type})")

    def check_jsonld(self, url, p):
        for attrs, text, _ in p.scripts:
            if attrs.get("type", "").lower() != "application/ld+json":
                continue
            self.jsonld_seen = True
            raw = text.strip()
            try:
                data = json.loads(raw)
            except ValueError as e:
                self.add("jsonld-invalid", "high", url, str(e)[:120])
                continue
            strings = list(walk_strings(data))
            entity = next((s for s in strings if HTML_ENTITY.search(s)), None)
            if entity:
                self.add("jsonld-html-entities", "medium", url, entity[:100])
            for node in walk_nodes(data):
                types = node.get("@type")
                types = types if isinstance(types, list) else [types]
                if any(t in ("Article", "BlogPosting", "NewsArticle", "TechArticle") for t in types):
                    missing = [k for k in ("headline", "image", "datePublished", "author") if not node.get(k)]
                    if missing:
                        self.add("jsonld-article-fields", "medium", url, ", ".join(missing))
                for key in ("datePublished", "dateModified", "startDate", "endDate", "uploadDate"):
                    v = node.get(key)
                    if isinstance(v, str) and not ISO_DATE.match(v.strip()):
                        self.add("jsonld-date", "medium", url, f"{key}: {v}")

    def check_duplicates(self):
        for t, urls in self.titles.items():
            if len(urls) > 1:
                for u in urls:
                    self.add("title-duplicate", "medium", u, t[:80])
        for d, urls in self.descriptions.items():
            if len(urls) > 1:
                for u in urls:
                    self.add("description-duplicate", "medium", u, d[:80])

    def check_link_targets(self):
        budget = self.args.max_link_checks
        checked = 0
        for target, sources in self.link_targets.items():
            if target in self.pages:
                continue
            if checked >= budget:
                break
            if not self.allowed(target):
                continue
            checked += 1
            chain, resp = self.fetch.follow(target)
            canonical_sources = sorted(s for s in sources if s.startswith("canonical:"))
            from_canonical = bool(canonical_sources)
            source = canonical_sources[0] if from_canonical else sorted(sources)[0]
            if chain:
                if from_canonical:
                    self.add("canonical-target-bad", "high", source[10:], f"{target} redirects to {resp.url}")
                else:
                    self.add("internal-link-redirect", "low", target,
                             f"linked from {source} -> {[s for _, s in chain]} {resp.url}")
            if resp.error:
                continue
            if resp.status >= 400:
                if from_canonical:
                    self.add("canonical-target-bad", "high", source[10:], f"{target} -> HTTP {resp.status}")
                else:
                    self.add("internal-link-broken", "high" if resp.status != 404 else "medium", target,
                             f"HTTP {resp.status}, linked from {source}")

    def check_assets(self, home):
        r = self.fetch.get(home.url, accept_encoding="br, gzip, deflate", read_body=False, use_cache=False)
        size = len(self.fetch.get(home.url).body)
        if not r.error and r.status == 200 and size > 1400 and not r.header("content-encoding"):
            self.add("html-not-compressed", "high", home.url, f"{size} bytes, no Content-Encoding")
        p = PageParser()
        try:
            p.feed(self.fetch.get(home.url).text())
        except Exception:
            pass
        assets = []
        for l in p.links:
            if "stylesheet" in l.get("rel", "").lower() and l.get("href"):
                assets.append(urljoin(home.url, l["href"]))
        for s in p.scripts:
            if s[0].get("src"):
                assets.append(urljoin(home.url, s[0]["src"]))
        assets = [a for a in assets if self.same_site(a)][:6]
        for css in [a for a in assets if ".css" in urlsplit(a).path.lower()][:2]:
            body = self.fetch.get(css, accept="text/css,*/*").text()
            host = next((h for h in FONT_HOSTS if h in body), None)
            if host:
                self.add("third-party-fonts", "medium", home.url, f"{host} referenced from {css[:80]}")
        for a in assets:
            r = self.fetch.get(a, accept_encoding="br, gzip, deflate", accept="*/*", read_body=False)
            if r.error or r.status != 200:
                continue
            length = int(r.header("content-length") or 0)
            if not r.header("content-encoding") and (length == 0 or length > 1400):
                self.add("asset-not-compressed", "medium", a)
            cc = r.header("cache-control").lower()
            if not cc:
                self.add("asset-cache-missing", "low", a)
                continue
            m = re.search(r"max-age=(\d+)", cc)
            age = int(m.group(1)) if m else 0
            if FINGERPRINT.search(a) and age < 30 * 86400:
                self.add("asset-cache-short", "medium", a, cc)

    def check_feed(self):
        if not self.feed_url:
            self.add("feed-none", "info", note="No <link rel=alternate type=application/rss+xml> on the home page")
            return
        r = self.fetch.get(self.to_base(self.feed_url), accept="application/rss+xml,application/xml,*/*")
        if r.error or r.status != 200:
            self.add("feed-invalid", "medium", self.feed_url, r.error or f"HTTP {r.status}")
            return
        try:
            ET.fromstring(r.body.lstrip(b"\xef\xbb\xbf"))
        except ET.ParseError as e:
            self.add("feed-invalid", "medium", self.feed_url, str(e))

    # -- output --------------------------------------------------------------
    def counts(self):
        c = {s: 0 for s in SEVERITIES}
        for issue in self.issues.values():
            c[issue["severity"]] += 1
        return c

    def report_md(self, started):
        a = self.args
        lines = [f"# SEO audit: {a.url}", ""]
        lines.append(f"- Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
        lines.append(f"- Audited origin: {getattr(self, 'base_origin', a.url)}; public origin: {getattr(self, 'site_origin', '-')}")
        lines.append(f"- HTML pages checked: {len(self.pages)}; sitemap URLs: {len(self.sitemap_urls)}; "
                     f"requests: {self.fetch.count}; skipped (robots/actions): {self.skipped}; "
                     f"time: {time.time() - started:.0f}s")
        lines.append("")
        counts = self.counts()
        lines.append("| Severity | Distinct issues |")
        lines.append("|---|---|")
        for s in SEVERITIES:
            lines.append(f"| {s} | {counts[s]} |")
        lines.append("")
        for s in SEVERITIES:
            group = [(code, i) for code, i in self.issues.items() if i["severity"] == s]
            if not group:
                continue
            lines.append(f"## {s.capitalize()}")
            lines.append("")
            group.sort(key=lambda x: -len(x[1]["urls"]))
            for code, i in group:
                n = len(i["urls"])
                scope = f" ({n} URL{'s' if n != 1 else ''})" if n else ""
                lines.append(f"- **{code}**{scope}: {FIX.get(code, '')}")
                for u, note in list(i["urls"].items())[:5]:
                    lines.append(f"  - {u}" + (f" - {note}" if note else ""))
                if n > 5:
                    lines.append(f"  - ... and {n - 5} more")
                for note in i["notes"][:3]:
                    lines.append(f"  - {note}")
            lines.append("")
        if self.pages:
            lines.append("## Pages checked")
            lines.append("")
            lines.append("| URL | ms | noindex | Title | Canonical |")
            lines.append("|---|---|---|---|---|")
            for u, info in list(self.pages.items())[:200]:
                title = (info.get("title") or "").replace("|", "/")[:60]
                canon = info.get("canonical") or ""
                canon = "self" if canon and self.normalize(self.to_base(urljoin(u, canon))) == u else canon
                lines.append(f"| {u} | {info['time_ms']} | {'yes' if info.get('noindex') else ''} | {title} | {canon[:70]} |")
        return "\n".join(lines) + "\n"

    def report_json(self):
        return {
            "tool": f"seo_audit.py {VERSION}",
            "url": self.args.url,
            "site": getattr(self, "site_origin", None),
            "counts": self.counts(),
            "issues": [
                {"code": code, "severity": i["severity"], "fix": FIX.get(code, ""),
                 "urls": [{"url": u, "note": n} for u, n in i["urls"].items()], "notes": i["notes"]}
                for code, i in sorted(self.issues.items(), key=lambda x: SEVERITIES.index(x[1]["severity"]))
            ],
            "pages": self.pages,
        }


def parse_robots_groups(text):
    groups, agents, last_was_agent = {}, [], False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not last_was_agent:
                agents = []
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
            last_was_agent = True
        elif key in ("allow", "disallow"):
            for a in agents:
                groups.setdefault(a, []).append((key, value))
            last_was_agent = False
        else:
            last_was_agent = False
    return groups


def walk_nodes(data):
    if isinstance(data, dict):
        yield data
        for v in data.values():
            yield from walk_nodes(v)
    elif isinstance(data, list):
        for v in data:
            yield from walk_nodes(v)


def walk_strings(data):
    if isinstance(data, str):
        yield data
    elif isinstance(data, dict):
        for v in data.values():
            yield from walk_strings(v)
    elif isinstance(data, list):
        for v in data:
            yield from walk_strings(v)


def main():
    ap = argparse.ArgumentParser(description="SEO audit of a running website (GET only).")
    ap.add_argument("url", help="Base URL of the running site, e.g. https://localhost:5001 or https://example.com")
    ap.add_argument("--site", help="Public origin the site should use in canonical/sitemap URLs, e.g. https://example.com")
    ap.add_argument("--max-pages", type=int, default=60, help="HTML pages to check (default 60)")
    ap.add_argument("--max-link-checks", type=int, default=40, help="Extra internal links to status-check (default 40)")
    ap.add_argument("--delay", type=float, default=0.25, help="Seconds between requests (default 0.25)")
    ap.add_argument("--timeout", type=float, default=20, help="Request timeout in seconds")
    ap.add_argument("--insecure", action="store_true", help="Accept invalid TLS certificates (local dev certs)")
    ap.add_argument("--ignore-robots", action="store_true", help="Crawl paths robots.txt disallows (local runs)")
    ap.add_argument("--user-agent", default=f"Mozilla/5.0 (compatible; dotnet-seo-audit/{VERSION})")
    ap.add_argument("--header", action="append", metavar="'Name: value'",
                    help="Extra request header, repeatable, e.g. for a staging site behind basic auth")
    ap.add_argument("--out", help="Write the Markdown report to this file (default: print it)")
    ap.add_argument("--json", help="Also write raw findings as JSON to this file")
    ap.add_argument("--fail-on", choices=SEVERITIES[:4], help="Exit 1 if any issue at this severity or worse")
    args = ap.parse_args()
    if not args.url.lower().startswith(("http://", "https://")):
        args.url = "https://" + args.url

    audit = Audit(args)
    started = audit.run()
    report = audit.report_md(started)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        c = audit.counts()
        print(f"Wrote {args.out}: " + ", ".join(f"{c[s]} {s}" for s in SEVERITIES))
    else:
        sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
        print(report)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(audit.report_json(), f, indent=2)
    if args.fail_on:
        limit = SEVERITIES.index(args.fail_on)
        if any(SEVERITIES.index(i["severity"]) <= limit for i in audit.issues.values()):
            sys.exit(1)


if __name__ == "__main__":
    main()
