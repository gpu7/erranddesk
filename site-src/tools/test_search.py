#!/usr/bin/env python3
"""Checks for the static site search.

From the repo root:
    python3 site-src/tools/test_search.py

Builds the site twice in temporary directories (it does not write erranddesk-site/).
"""
import hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "site-src"))
import searchindex  # noqa: E402

JS = ROOT / "site-src" / "src" / "assets" / "search.js"
BUILD = ROOT / "site-src" / "build.py"

QUERIES = [
    ("denver", "/denver/"),
    ("DENVER", "/denver/"),
    ("DeNvEr", "/denver/"),
    ("scanning", "/guides/scanning/"),
    ("scan", "/guides/scanning/"),
    ("apostille", "/guides/apostille/"),
    ("money orders", "/guides/money-orders/"),
    ("money order", "/guides/money-orders/"),
    ("passport photo", "/guides/passport-photo-prices/"),
    ("passport photos", "/guides/passport-photo-prices/"),
    ("notary", "/guides/notary-options/"),
    ("free notary", "/guides/free-notary/"),
    ("fax", "/guides/fax-prices/"),
    ("map", "/map/"),
    ("city guides map", "/map/"),
    ("st. louis", "/st-louis/"),
    ("ST LOUIS", "/st-louis/"),
    ("kansas city", "/kansas-city/"),
    ("aurora", "/aurora/"),
    ("aurora illinois", "/aurora-il/"),
    ("portland", "/portland/"),
    ("portland maine", "/portland-me/"),
    ("shredding", "/guides/shredding/"),
    ("where to get an apostille", "/guides/apostille/"),
]


def build(out):
    subprocess.run([sys.executable, str(BUILD), "--out", str(out)], check=True, cwd=ROOT)


def tree_hash(out):
    h = hashlib.sha256()
    for p in sorted(out.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(out).as_posix().encode())
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()


def main_block(html):
    a = html.index('<main id="main" class="wrap">')
    b = html.index("</main>", a)
    return html[a:b]


def head_block(html):
    head = html.split("</head>", 1)[0]
    return re.sub(r"style\.css\?v=[0-9a-f]+", "style.css?v=HASH", head)


def tail_block(html):
    return html.split('<footer class="site-footer">', 1)[1]


def origin_bytes(path):
    r = subprocess.run(["git", "show", f"origin/main:erranddesk-site/{path}"], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout


def origin_file(path):
    raw = origin_bytes(path)
    return None if raw is None else raw.decode()


def retarget_folded(text):
    def repl(m):
        return f'href="/{FOLDED_CITIES[m.group(1)]}/#{m.group(1)}"'
    slugs = "|".join(sorted(FOLDED_CITIES, key=len, reverse=True))
    text = re.sub(rf'href="/({slugs})/"', repl, text)
    # The Lewiston hub was retitled Lewiston–Auburn; same-state nav labels follow cities.json.
    text = text.replace(">Lewiston</a>", ">Lewiston–Auburn</a>")
    return text


_STATE_NAV = re.compile(br'\n?<nav class="more-in-state\b.*?</nav>\n?', re.S)


POLICY_FOOTER_LINKS = (
    '    <p class="small"><a href="/about/">About</a> · <a href="/disclosure/">Disclosure</a> '
    '· <a href="/privacy/">Privacy</a> · <a href="/contact/">Contact</a></p>\n'
)
POLICY_FOOTER_LINKS_B = POLICY_FOOTER_LINKS.encode("utf-8")
FOLDED_CITIES = {
    "gresham": "portland",
    "pearl-city": "honolulu",
    "waipahu": "honolulu",
    "east-honolulu": "honolulu",
    "edmond": "oklahoma-city",
    "newark": "wilmington",
    "middletown": "wilmington",
    "lakewood": "arvada",
    "auburn": "lewiston",
    "biloxi": "gulfport",
}
HUB_CITIES = set(FOLDED_CITIES.values())
FOLDED_URLS = {"/" + slug + "/" for slug in FOLDED_CITIES}
HUB_URLS = {"/" + slug + "/" for slug in HUB_CITIES}
FOLDED_SITEMAP = {"https://erranddesk.com/" + slug + "/" for slug in FOLDED_CITIES}
SITEMAP_AFTER = 282
NEW_POLICY_URLS = {"/privacy/", "/contact/"}
NEW_POLICY_FILES = {"privacy/index.html", "contact/index.html"}
NEW_POLICY_SITEMAP = {
    "https://erranddesk.com/privacy/",
    "https://erranddesk.com/contact/",
}
# California notary fee cap, written for the Jan. 1, 2027 effective date of AB 1597.
CA_FEE_LASTMOD = {
    "https://erranddesk.com/fresno/": ("2026-10-30", "2026-12-17"),
    "https://erranddesk.com/los-angeles/": ("2026-12-07", "2026-12-17"),
    "https://erranddesk.com/san-diego/": ("2026-10-30", "2026-12-17"),
    "https://erranddesk.com/san-francisco/": ("2026-10-30", "2026-12-17"),
    "https://erranddesk.com/san-jose/": ("2026-10-30", "2026-12-17"),
    "https://erranddesk.com/guides/mobile-notary/": ("2026-10-27", "2026-12-17"),
    "https://erranddesk.com/guides/notary-options/": ("2026-10-28", "2026-12-17"),
}
CA_FEE_URLS = {
    "/fresno/", "/los-angeles/", "/san-diego/", "/san-francisco/", "/san-jose/",
    "/guides/mobile-notary/", "/guides/notary-options/",
}
CA_FEE_FILES = {
    "fresno/index.html", "los-angeles/index.html", "san-diego/index.html",
    "san-francisco/index.html", "san-jose/index.html",
    "guides/mobile-notary/index.html", "guides/notary-options/index.html",
}


def drop_policy_footer(text):
    """Remove the Privacy/Contact footer line added in November 2026."""
    if isinstance(text, bytes):
        return text.replace(POLICY_FOOTER_LINKS_B, b"")
    return text.replace(POLICY_FOOTER_LINKS, "")


def norm_published(raw):
    """Ignore the injected state nav, the style.css fingerprint, and the policy footer links."""
    raw = drop_policy_footer(raw)
    raw = _STATE_NAV.sub(b"", raw)
    return re.sub(br"style\.css\?v=[0-9a-f]+", b"style.css?v=HASH", raw)


def norm_outside_faq(raw):
    """Normalized page bytes without JSON-LD or question disclosures."""
    text = norm_published(raw).decode()
    text = re.sub(r'<script type="application/ld\+json">.*?</script>\n?', "", text, flags=re.S)

    def keep(match):
        question = re.sub(r"<[^>]+>", "", match.group(1))
        question = re.sub(r"\s+", " ", question).strip()
        return "" if question.endswith("?") else match.group(0)

    return re.sub(r"<details><summary>(.*?)</summary>.*?</details>\n?", keep, text, flags=re.S)


def check_synthetic():
    index = searchindex.build_index([
        {"url": "/", "title": "Home", "description": "Start here", "body": "<h1>Home</h1><p>Welcome aboard.</p>"},
        {"url": "/zeta-city/", "title": "Zeta City errands", "description": "A brand new city page",
         "body": "<h1>Zeta City errands</h1><p>Uniquezebrafax is offered at the library.</p>"},
    ])
    urls = [d["u"] for d in index["docs"]]
    assert urls == ["/", "/zeta-city/"], urls
    assert "uniquezebrafax" in index["post"], "a new page's body text must be indexed without a manual URL list"
    blob = searchindex.dumps(index)
    assert blob == searchindex.dumps(searchindex.build_index([
        {"url": "/zeta-city/", "title": "Zeta City errands", "description": "A brand new city page",
         "body": "<h1>Zeta City errands</h1><p>Uniquezebrafax is offered at the library.</p>"},
        {"url": "/", "title": "Home", "description": "Start here", "body": "<h1>Home</h1><p>Welcome aboard.</p>"},
    ])), "index bytes must not depend on input order"
    assert "javascript:" not in blob
    skipped = searchindex.build_index([{
        "url": "/denver/",
        "title": "Denver document errands",
        "description": "Denver only",
        "body": '<h1>Denver</h1><p>Library fax.</p><nav class="more-in-state" data-search-skip>'
                '<a href="/aurora/">Aurora, Colorado</a><a href="/pueblo/">Pueblo</a></nav>',
    }])
    assert "aurora" not in skipped["post"] and "pueblo" not in skipped["post"] and "colorado" not in skipped["post"]
    assert "fax" in skipped["post"]
    assert searchindex.plain('<p>Denver fax.</p><nav data-search-skip><a href="/aurora/">Aurora</a></nav>') == "Denver fax."


def check_stop_list():
    text = JS.read_text()
    m = re.search(r"var STOP_LIST = \[(.*?)\];", text, re.S)
    js = [w.strip().strip('"') for w in m.group(1).split(",") if w.strip()]
    assert js == sorted(js), "STOP_LIST should be sorted"
    assert set(js) == searchindex.STOP, (set(js) ^ searchindex.STOP)


def check_js_has_no_html_injection():
    text = JS.read_text()
    for banned in ("innerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert banned not in text, banned


def flags_by_url(index):
    """token flags keyed by canonical URL, so inserted pages do not shift ids."""
    id_to_url = {i: doc["u"] for i, doc in enumerate(index["docs"])}
    out = {}
    for token, packed in index["post"].items():
        for number in packed:
            url = id_to_url[number // 16]
            flags = out.setdefault(url, {})
            flags[token] = flags.get(token, 0) | (number % 16)
    return out


def question_faq_html(html):
    chunks = []
    for q, a in re.findall(r"<details><summary>(.*?)</summary>(.*?)</details>", html, re.S):
        text = re.sub(r"<[^>]+>", "", q)
        text = re.sub(r"\s+", " ", text).strip()
        if text.endswith("?"):
            chunks.append(q + a)
    return chunks


def faq_changed_urls(out):
    """URLs whose visible question FAQs differ from origin/main."""
    changed = set()
    for path in out.rglob("index.html"):
        rel = path.relative_to(out).as_posix()
        old = origin_bytes(rel)
        if old is None:
            continue
        new = path.read_bytes()
        if question_faq_html(old.decode()) != question_faq_html(new.decode()):
            url = "/" if rel == "index.html" else "/" + rel[: -len("index.html")]
            changed.add(url)
    return changed


def assert_search_index_except_faq(old_bytes, new_bytes, changed_urls):
    """Titles, descriptions and the URL set stay. Body tokens may change only
    where a visible FAQ changed. Excerpt openings stay. Duluth is not edited.
    """
    old, new = json.loads(old_bytes), json.loads(new_bytes)
    assert old["v"] == new["v"] == 1
    assert old["n"] == new["n"] == SITEMAP_AFTER
    old_by = {doc["u"]: doc for doc in old["docs"]}
    new_by = {doc["u"]: doc for doc in new["docs"]}
    assert set(new_by) == (set(old_by) | NEW_POLICY_URLS) - FOLDED_URLS
    for url, before in old_by.items():
        if url in FOLDED_URLS:
            assert url not in new_by, url
            continue
        after = new_by[url]
        if url == "/los-angeles/":
            assert before.get("t") == after.get("t"), url
            assert "the $20 notary cap" in (after.get("d") or "")
            assert "the $15 notary cap" not in (after.get("d") or "")
        elif url not in HUB_URLS:
            assert before.get("t") == after.get("t"), url
            assert before.get("d") == after.get("d"), url
        elif url == "/lewiston/":
            assert "Lewiston" in (after.get("t") or "") and "Auburn" in (after.get("t") or ""), after.get("t")
        old_x, new_x = before.get("x") or "", after.get("x") or ""
        if url in {"/about/", "/contact/"}:
            assert len(new_x) > 80, url
            continue
        if old_x != new_x:
            if url == "/sioux-falls/":
                assert new_x.startswith(
                    "City guide · Sioux Falls, South Dakota · Details last checked Nov 8, 2026"
                ), new_x[:160]
            elif url in {
                "/birmingham/", "/montgomery/", "/phoenix/", "/tucson/",
                "/mesa/", "/gilbert/", "/chandler/",
                "/knoxville/", "/bangor/", "/columbus-ga/",
            }:
                assert "Details last checked Nov 9, 2026" in new_x[:160], (url, new_x[:160])
            elif url == "/hartford/":
                assert "Details last checked Nov 16, 2026" in new_x[:160], (url, new_x[:160])
            elif url in HUB_URLS:
                assert "Details last checked Nov 30, 2026" in new_x[:200] or "All details last checked Nov 30, 2026" in new_x[:200], (url, new_x[:200])
            elif url == "/guides/certified-copies/":
                assert new_x.startswith("Guide · Certified copies · Updated Dec 10, 2026"), new_x[:160]
            elif url in CA_FEE_URLS:
                assert "Dec 17, 2026" in new_x[:240], (url, new_x[:240])
            else:
                assert old_x[:120] == new_x[:120], url
            assert len(new_x) > 80, url
    assert new_by["/privacy/"]["t"] == "Privacy policy"
    assert new_by["/contact/"]["t"] == "Contact Errand Desk"
    old_flags, new_flags = flags_by_url(old), flags_by_url(new)
    recheck_paths = {
        "/birmingham/", "/montgomery/", "/phoenix/", "/tucson/",
        "/mesa/", "/gilbert/", "/chandler/", "/sioux-falls/",
        "/knoxville/", "/bangor/", "/columbus-ga/", "/hartford/",
    }
    for url in old_by:
        if url in FOLDED_URLS or url in HUB_URLS or url in {"/map/", "/guides/"}:
            continue
        if url in changed_urls or url in recheck_paths or url in CA_FEE_URLS or url in {"/about/", "/contact/"}:
            continue
        assert old_flags.get(url, {}) == new_flags.get(url, {}), url
    assert "/duluth/" not in changed_urls
    assert new_by["/guides/notary-options/"]["t"] == old_by["/guides/notary-options/"]["t"]
    assert new_by["/duluth/"]["t"] == old_by["/duluth/"]["t"]
    assert new_by["/duluth/"]["d"] == old_by["/duluth/"]["d"]
    assert old_flags["/duluth/"] == new_flags["/duluth/"]


def check_site(out):
    index = json.loads((out / "assets" / "search-index.json").read_text())
    assert index["v"] == 1 and index["n"] == len(index["docs"])
    urls = [d["u"] for d in index["docs"]]
    assert urls == sorted(urls)
    assert len(urls) == len(set(urls))
    for u in urls:
        assert u == "/" or (u.startswith("/") and u.endswith("/") and ".." not in u.split("/"))
        assert "/assets/" not in u and not u.endswith(".js") and not u.endswith(".css")
        assert "sitemap" not in u and u != "/404.html"
    sm = (out / "sitemap.xml").read_text()
    sm_urls = []
    for line in sm.splitlines():
        m = re.search(r"<loc>https://erranddesk.com([^<]*)</loc>", line)
        if not m:
            continue
        sm_urls.append(m.group(1) or "/")
    assert sorted(sm_urls) == urls, (len(sm_urls), len(urls), set(sm_urls) ^ set(urls))
    for token in searchindex.STOP:
        assert token not in index["post"]
    home = (out / "index.html").read_text()
    assert "search-index" not in home and "search.js" not in home
    assert "/assets/search.css?v=" in home
    assert home.count('<form class="site-search"') == 1
    assert home.index("plain answers for paperwork errands") < home.index('<form class="site-search"')
    form_at = home.index('<form class="site-search"')
    assert home.index("<nav", form_at) > form_at
    assert 'action="/search/"' in home and 'method="get"' in home and 'type="submit"' in home
    assert '<label for="q">Search</label>' in home and 'id="q"' in home
    assert home.index('<form class="site-search"') - home.index("plain answers for paperwork errands") < 220
    brand = home.index('<a class="brand"')
    brand_end = home.index("</a>", brand)
    assert form_at > brand_end
    # Home keeps its title, description, canonical, JSON-LD, search form, main column and footer.
    # style.css may gain the same-state link rules, so only that fingerprint may differ.
    published_home = origin_file("index.html")
    assert main_block(retarget_folded(published_home)) == main_block(home)
    assert drop_policy_footer(tail_block(published_home)) == drop_policy_footer(tail_block(home))
    assert head_block(published_home) == head_block(home)
    search_html = (out / "search" / "index.html").read_text()
    assert search_html.count('<form class="site-search"') == 1
    assert "/assets/search.js?v=" in search_html and "/assets/search-index.json?v=" in search_html
    assert "/assets/search.css?v=" in search_html
    assert 'rel="canonical" href="https://erranddesk.com/search/"' in search_html
    assert "<title>Search Errand Desk</title>" in search_html
    assert "application/ld+json" not in search_html
    for rel in ("denver/index.html", "about/index.html", "map/index.html", "guides/scanning/index.html",
                "guides/apostille/index.html", "guides/money-orders/index.html", "guides/notary-options/index.html",
                "aurora-il/index.html", "404.html"):
        text = (out / rel).read_text()
        assert "site-search" not in text and "search.css" not in text and "search.js" not in text, rel
    assert "Aurora, Illinois Birth Certificates and Errands" in (out / "aurora-il/index.html").read_text()
    assert "email or USB" in (out / "guides/scanning/index.html").read_text()
    assert "which documents go to your state" in (out / "guides/apostille/index.html").read_text()
    assert "Cost and Limit" in (out / "guides/money-orders/index.html").read_text()
    assert 'href="/guides/free-notary/"' in (out / "guides/notary-options/index.html").read_text()
    # Search script, stylesheet and shared CSS stay byte-identical.
    # Visible FAQ text can change the index payload. /search/ may differ only by that hash.
    for rel in ("assets/search.js", "assets/search.css"):
        old = origin_bytes(rel)
        assert old is not None and old == (out / rel).read_bytes(), rel
    index_bytes = (out / "assets" / "search-index.json").read_bytes()
    changed_urls = faq_changed_urls(out)
    assert_search_index_except_faq(origin_bytes("assets/search-index.json"), index_bytes, changed_urls)
    digest = hashlib.sha256(index_bytes).hexdigest()[:10]
    assert f"/assets/search-index.json?v={digest}" in search_html
    old_search = origin_file("search/index.html")
    def hide_hash(text):
        return re.sub(r"search-index\.json\?v=[0-9a-f]+", "search-index.json?v=HASH", text)
    assert hide_hash(drop_policy_footer(old_search)) == hide_hash(drop_policy_footer(search_html))
    assert "style.css?v=78dec13e70" in home
    old_sm = origin_bytes("sitemap.xml").decode()
    new_sm = (out / "sitemap.xml").read_text()
    old_rows = dict(re.findall(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>", old_sm))
    new_rows = dict(re.findall(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>", new_sm))
    assert len(old_rows) == len(new_rows) == SITEMAP_AFTER
    assert set(new_rows) == (set(old_rows) | NEW_POLICY_SITEMAP) - FOLDED_SITEMAP
    assert new_rows["https://erranddesk.com/about/"] == "2026-11-26"
    assert new_rows["https://erranddesk.com/privacy/"] == "2026-11-10"
    assert new_rows["https://erranddesk.com/contact/"] == "2026-11-10"
    recheck_lastmod = {
        "https://erranddesk.com/sioux-falls/": ("2026-11-08", "2026-11-08"),
        "https://erranddesk.com/birmingham/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/montgomery/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/phoenix/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/tucson/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/mesa/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/gilbert/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/chandler/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/knoxville/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/bangor/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/columbus-ga/": ("2026-11-09", "2026-11-09"),
        "https://erranddesk.com/hartford/": ("2026-11-16", "2026-11-16"),
    }
    for loc, (old_d, new_d) in recheck_lastmod.items():
        assert old_rows[loc] == old_d and new_rows[loc] == new_d, loc
    policy_lastmod = {
        "https://erranddesk.com/about/",
        "https://erranddesk.com/privacy/",
        "https://erranddesk.com/contact/",
    }
    hub_sitemap = {"https://erranddesk.com/" + slug + "/" for slug in HUB_CITIES}
    for loc in hub_sitemap:
        assert new_rows[loc] == "2026-12-07", (loc, new_rows.get(loc))
    certified_loc = "https://erranddesk.com/guides/certified-copies/"
    assert old_rows[certified_loc] == new_rows[certified_loc] == "2026-12-10"
    for loc, (old_d, new_d) in CA_FEE_LASTMOD.items():
        assert old_rows[loc] == old_d and new_rows[loc] == new_d, (loc, old_rows.get(loc), new_rows.get(loc))
    frozen_lastmod = set(recheck_lastmod) | policy_lastmod | FOLDED_SITEMAP | hub_sitemap | {certified_loc} | set(CA_FEE_LASTMOD)
    assert {k: v for k, v in old_rows.items() if k not in frozen_lastmod} == {
        k: v for k, v in new_rows.items() if k not in frozen_lastmod
    }
    assert origin_bytes("assets/style.css") == (out / "assets" / "style.css").read_bytes()
    key_files = [p for p in out.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}\.txt", p.name)]
    assert len(key_files) == 1, [p.name for p in key_files]
    assert key_files[0].read_text() == key_files[0].stem
    assert 'href="/guides/passport-acceptance-visit/"' in (out / "guides" / "passport-checklist" / "index.html").read_text()
    assert 'href="/guides/in-person-vs-remote-notary/"' in (out / "guides" / "notary-options" / "index.html").read_text()
    assert 'href="/guides/library-printing/"' in (out / "guides" / "printing-prices" / "index.html").read_text()
    # Pages match origin/main once the stylesheet fingerprint and state nav are ignored,
    # except question FAQs and the JSON-LD built from them.
    for rel in sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()):
        if rel in ("index.html", "search/index.html", "sitemap.xml") or rel.startswith("assets/search"):
            continue
        old = origin_bytes(rel)
        if old is None:
            name = Path(rel).name
            if re.fullmatch(r"[0-9a-f]{32}\.txt", name):
                assert (out / rel).read_text() == Path(rel).stem, rel
                continue
            if rel not in NEW_POLICY_FILES:
                raise SystemExit(f"unexpected new file {rel}")
            text = (out / rel).read_text()
            title = re.search(r"<title>(.*?)</title>", text).group(1)
            assert len(title) <= 60, (rel, len(title), title)
            assert "erranddesk@protonmail.com" in text
            if rel == "privacy/index.html":
                assert "Cloudflare Web Analytics" in text
                assert "Amazon S3" in text and "CloudFront" in text
                assert "Google Analytics" in text
                assert 'datetime="2026-11-10"' in text
                assert "user accounts" in text
            else:
                assert "not a government office" in text
                assert "can't process applications" in text
                assert 'datetime="2026-11-10"' in text
            continue
        new = (out / rel).read_bytes()
        if rel == "assets/style.css":
            assert old == new, rel
            continue
        if rel == "about/index.html":
            text = new.decode()
            assert "corrections contact will be added" not in text
            assert "erranddesk@protonmail.com" in text
            assert 'href="/contact/"' in text
            continue
        if rel == "sioux-falls/index.html":
            assert question_faq_html(old.decode()) == question_faq_html(new.decode())
            text = new.decode()
            assert "guests can use a shredder" in text
            assert "does not offer shredding events" in text
            assert "reported, not a public library page" in text
            assert "That page's feature list does not include shredding" in text
            assert "2601 S Minnesota Ave" in text
            continue
        if rel in {
            "birmingham/index.html", "montgomery/index.html", "phoenix/index.html",
            "tucson/index.html", "mesa/index.html", "gilbert/index.html", "chandler/index.html",
            "knoxville/index.html", "bangor/index.html", "columbus-ga/index.html",
        }:
            text = new.decode()
            assert 'datetime="2026-11-09"' in text
            if rel == "knoxville/index.html":
                assert "no longer notarizes documents" in text
            elif rel == "bangor/index.html":
                assert "bangormaine.gov/173/City-Clerk-Treasury" in text
                assert "195/City-Clerk" not in text
            elif rel == "columbus-ga/index.html":
                assert "100 10th St., 2nd Floor, Columbus, GA 31901" in text
                assert "moving this week" not in text
            continue
        if rel == "hartford/index.html":
            text = new.decode()
            assert 'datetime="2026-11-16"' in text
            assert "hplct.org/find-borrow/using-your-library/mobile-printing/" in text
            continue
        if rel == "guides/certified-copies/index.html":
            text = new.decode()
            assert 'id="timing"' in text
            assert 'datetime="2026-12-10"' in text
            assert "How long does a birth certificate take?" in text
            assert re.search(r"<title>(.*?)</title>", text).group(1) == re.search(r"<title>(.*?)</title>", old.decode()).group(1)
            continue
        if rel in CA_FEE_FILES:
            text = new.decode()
            assert 'datetime="2026-12-17"' in text, rel
            assert "$20 per signature" in text, rel
            if rel == "guides/notary-options/index.html":
                assert "$15 in Colorado" in text
                assert "$15 (California" not in text
            if rel == "guides/mobile-notary/index.html":
                assert "$15 per document" in text
                assert "$15 per signature for an acknowledgment" not in text
            if rel == "fresno/index.html":
                assert "$15 a signature" in text
            continue
        if rel in {slug + "/index.html" for slug in HUB_CITIES} or rel in ("map/index.html", "llms.txt", "guides/index.html"):
            if rel == "llms.txt":
                text = new.decode()
                assert "258 city guides" in text or "255 city guides" in text, text[:500]
                for slug in FOLDED_CITIES:
                    assert f"https://erranddesk.com/{slug}/" not in text
            elif rel.endswith("/index.html") and rel.split("/")[0] in HUB_CITIES:
                text = new.decode()
                assert 'datetime="2026-12-07"' in text
            continue
        if rel.endswith((".html", ".xml", ".txt", ".json")):
            old = retarget_folded(old.decode()).encode()
        if norm_published(old) == norm_published(new):
            continue
        assert norm_outside_faq(old) == norm_outside_faq(new), rel
        assert question_faq_html(old.decode()) != question_faq_html(new.decode()), rel
    broken = []
    for html_path in out.rglob("*.html"):
        text = html_path.read_text()
        for href in re.findall(r'\shref="([^"]+)"', text):
            if not href.startswith("/") or href.startswith("//"):
                continue
            path = href.split("#", 1)[0].split("?", 1)[0]
            target = out / "index.html" if path == "/" else (out / path.strip("/") / "index.html" if path.endswith("/") else out / path.strip("/"))
            if not target.is_file():
                broken.append(f"{html_path.relative_to(out)} -> {href}")
    assert not broken, broken[:20]
    return index


NODE_CHECK = r"""
const fs = require("fs");
const s = require(process.argv[1]);
const index = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const queries = JSON.parse(process.argv[3]);
let failed = 0;
function top(q, n) {
  const out = s.search(index, q);
  return {kind: out.kind, urls: (out.results || []).slice(0, n).map(r => r.url + ":" + r.score)};
}
for (const [q, expect] of queries) {
  const out = s.search(index, q);
  const got = out.results && out.results[0] && out.results[0].url;
  if (out.kind !== "hit" || got !== expect) {
    failed++;
    console.log("FAIL", JSON.stringify(q), "expected", expect, "got", got, top(q, 5));
  }
}
const both = s.search(index, "kansas city");
const urls = both.results.slice(0, 3).map(r => r.url);
if (urls[0] !== "/kansas-city/" || !urls.includes("/kansas-city-mo/")) {
  failed++;
  console.log("FAIL kansas city top", urls);
}
for (const q of ["", "   ", "\n"]) {
  const out = s.search(index, q);
  if (out.kind !== "empty" || out.results.length) { failed++; console.log("FAIL blank", q, out.kind); }
}
const vague = s.search(index, "the a of");
if (vague.kind !== "vague") { failed++; console.log("FAIL vague", vague); }
const none = s.search(index, "zzzzqqqjjj-not-a-page");
if (none.kind !== "none" || none.results.length) { failed++; console.log("FAIL none", none.kind); }
const xss = '<img src=x onerror="alert(1)"><script>alert(1)</script>';
const nasty = s.search(index, xss);
if (nasty.kind !== "none" && nasty.kind !== "vague") {
  // A weird query may match ordinary words such as "src" or "alert". That is fine.
  // The query itself must not be turned into HTML by the renderer.
}
const parts = s.highlight(xss, s.termsOf(xss));
const joined = parts.map(p => p.t).join("");
if (joined !== xss) { failed++; console.log("FAIL highlight altered text", joined); }
if (JSON.stringify(parts).indexOf("innerHTML") !== -1) { failed++; console.log("FAIL parts"); }
const evilUrl = s.safeUrl("javascript:alert(1)");
const dot = s.safeUrl("/../denver/");
const scheme = s.safeUrl("//evil.example/");
if (evilUrl || dot || scheme) { failed++; console.log("FAIL safeUrl", evilUrl, dot, scheme); }
if (s.safeUrl("/denver/") !== "/denver/" || s.safeUrl("/") !== "/") { failed++; console.log("FAIL safeUrl allow"); }
// Body-only token: one document, body flag only, not in the title.
const TITLE = 1, URL = 2, DESC = 4, BODY = 8;
let bodyTok = null, bodyUrl = null;
for (const [tok, list] of Object.entries(index.post)) {
  if (list.length !== 1) continue;
  const flags = list[0] % 16;
  if ((flags & BODY) && !(flags & (TITLE | URL | DESC)) && tok.length > 6) {
    bodyTok = tok;
    bodyUrl = index.docs[Math.floor(list[0] / 16)].u;
    break;
  }
}
if (!bodyTok) { failed++; console.log("FAIL no body-only token"); }
else {
  const out = s.search(index, bodyTok);
  if (!out.results.length || out.results[0].url !== bodyUrl) {
    failed++;
    console.log("FAIL body", bodyTok, bodyUrl, out.results.slice(0, 3).map(r => r.url));
  } else {
    const snip = out.results[0].parts.map(p => p.t).join("").toLowerCase();
    const doc = index.docs.find(d => d.u === bodyUrl);
    const hay = ((doc.t || "") + " " + (doc.d || "") + " " + (doc.x || "")).toLowerCase();
    if (hay.indexOf(bodyTok) !== -1 && snip.indexOf(bodyTok) === -1) {
      failed++;
      console.log("FAIL snippet missing body token", bodyTok, snip.slice(0, 160));
    }
  }
}
const upper = s.search(index, "ApOsTiLlE");
if (!upper.results.length || upper.results[0].url !== "/guides/apostille/") {
  failed++;
  console.log("FAIL case", upper.results.slice(0, 2));
}
const protoBefore = Object.getOwnPropertyNames(Object.prototype).sort().join("\n");
const hostile = [
  "__proto__", "constructor", "prototype", "constructor.prototype",
  "__proto__,constructor", '{"__proto__":{"polluted":true}}',
  "hasOwnProperty", "toString", "valueOf",
  "__proto__=polluted", "constructor[prototype]",
  "<script>alert(1)</script>", "javascript:alert(1)"
];
for (const q of hostile) {
  let out;
  try { out = s.search(index, q); }
  catch (err) { failed++; console.log("FAIL hostile throw", q, err); continue; }
  if (!out || !out.kind || out.kind === "error") {
    failed++;
    console.log("FAIL hostile kind", q, out && out.kind);
  }
  const badUrl = (out.results || []).some(r => !s.safeUrl(r.url));
  if (badUrl) { failed++; console.log("FAIL hostile url", q); }
}
if (s.termsOf("__proto__").join(",") !== "proto") {
  failed++;
  console.log("FAIL proto token", s.termsOf("__proto__"));
}
if (s.termsOf("constructor prototype").join(",") !== "constructor,prototype") {
  failed++;
  console.log("FAIL property tokens", s.termsOf("constructor prototype"));
}
const protoAfter = Object.getOwnPropertyNames(Object.prototype).sort().join("\n");
if (protoBefore !== protoAfter || ({}).polluted) {
  failed++;
  console.log("FAIL prototype changed");
}
const still = s.search(index, "denver");
if (!still.results.length || still.results[0].url !== "/denver/") {
  failed++;
  console.log("FAIL ranking after hostile queries", still.results && still.results[0]);
}
if (failed) process.exit(1);
console.log("node checks ok");
"""


def main():
    check_synthetic()
    check_stop_list()
    check_js_has_no_html_injection()
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        print("building", a)
        build(a)
        print("building", b)
        build(b)
        ha, hb = tree_hash(Path(a)), tree_hash(Path(b))
        assert ha == hb, "rebuild was not byte-identical"
        index = check_site(Path(a))
        blob = (Path(a) / "assets" / "search-index.json").read_bytes()
        js = (Path(a) / "assets" / "search.js").read_bytes()
        print(f"search-index.json {len(blob)} bytes, search.js {len(js)} bytes, pages {index['n']}")
        subprocess.run(
            ["node", "-e", NODE_CHECK, str(JS), str(Path(a) / "assets" / "search-index.json"), json.dumps(QUERIES)],
            check=True,
        )
    print("ok")


if __name__ == "__main__":
    main()
