#!/usr/bin/env python3
"""
American English 埃森美語 — SEO build step.

Bakes into each static page (so non-JS / AI crawlers see them):
  - FAQPage JSON-LD  (from .faq-item)
  - BreadcrumbList JSON-LD  (from .breadcrumb)
  - hreflang alternates (zh-Hant-TW + x-default)
  - the header nav + drawer + progress bar (the chrome app.js used to inject)
  - the site footer (address, phone, map link) on every page that has none of its own
  - a "last updated" line, a share image where the page declares none, and one
    consistent Organization / author / Article graph
Also regenerates sitemap.xml — <lastmod> comes from data/lastmod.json, a ledger keyed on a
content signature of each page (see content_signature), never from mtime or git date —
and bumps app.js?v=.

lastmod policy (also drives the visible "最後更新" date and JSON-LD dateModified):
  a page's date moves only when what the reader gets changes: its words, where its links go,
  which pictures and audio it uses, the scripts it carries inline (practice data and the
  renderer written into the page). Ignored on purpose: markup
  (classes, attributes, tag order), a picture's file format, alt text, the <head> (titles,
  descriptions), JSON-LD, the author line, button labels, every block this script injects,
  the tool-owned link blocks (AE:ROUTE, AE:GEPTPRX), the pack offer and the pre-rendered
  copy of practice questions (AE:PRE — the page's own data script is what counts).
  - A wording edit that is not a content update (a relabelled line, one more "read next"
    link): run  tools/backfill_lastmod.py --cosmetic page-a,page-b  — it records the pages
    in data/lastmod_cosmetic.json under today's date and dates them from their history.
  - tools/backfill_lastmod.py with no arguments recomputes every date from git history (the
    day the present content first appeared). Run it after changing content_signature itself.
  - tools/rebaseline_lastmod.py re-hashes and keeps every date as it is.

--strict (used by tools/build_all.sh): exit non-zero when a title or description will be cut
off in a search result, when a page points at a local file that is not on disk, or when a
downloadable PDF carries the fonts Apple's viewer draws wrongly (tools/check_pdfs.py).

Idempotent: re-running replaces the marked blocks instead of duplicating.
app.js is guarded to skip anything already present (see assets/app.js).

Run:  ~/.claude/skills/seo/.venv/bin/python3 seo_build.py
(Lives OUTSIDE site/ so it is never deployed.)
"""
import os, re, sys, json, datetime, hashlib, subprocess, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autolink                                   # tools/autolink.py
import kw_sections                                # tools/kw_sections.py
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo


def tw_today():
    """Today's date in Taiwan. The weekly GitHub Action (school-calendars.yml) runs this module on
    a UTC server at 22:00 UTC, which is already the next morning in Taipei."""
    return datetime.datetime.now(ZoneInfo("Asia/Taipei")).date()
from html import unescape as _unescape, escape as _escape
from bs4 import BeautifulSoup

SITE   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root, wherever the checkout lives
ORIGIN = "https://americanenglish.com.tw"
def _appjs_ver():
    """Content hash of app.js, like styles.css: the cache key changes exactly when the file does."""
    return hashlib.md5(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                         "assets", "app.js"), "rb").read()).hexdigest()[:8]
_APPJS = _appjs_ver()
LINE = "https://lin.ee/W9J8TuQ"
FACEBOOK = "https://www.facebook.com/profile.php?id=61576014571186"   # 埃森美語 - American English Institute
LOGO = "/assets/img/american-english-banqiao-logo.jpg"
# the header/footer show the logo at 38px: a 3 KB WebP there, the 24 KB JPEG stays for schema and sharing
LOGO_SMALL = "/assets/img/american-english-banqiao-logo-96.webp"
NAV  = [("首頁","/"),("課程","/courses/"),("劍橋英檢","/exams/"),("全民英檢","/gept/"),("分級讀本","/chris-and-cora-readers/"),("文法書","/english-grammar-books/"),("師資","/certified-american-teacher-banqiao/"),
        ("家長見證","/banqiao-parent-testimonials/"),("部落格","/blog/")]

SEO_START, SEO_END       = "<!-- AE:SEO-LD start -->", "<!-- AE:SEO-LD end -->"
CHROME_START, CHROME_END = "<!-- AE:CHROME start -->", "<!-- AE:CHROME end -->"
CRIT_START, CRIT_END     = "<!-- AE:CRIT start -->", "<!-- AE:CRIT end -->"
GTM_START, GTM_END       = "<!-- AE:GTM start -->", "<!-- AE:GTM end -->"
FOOT_START, FOOT_END     = "<!-- AE:FOOT start -->", "<!-- AE:FOOT end -->"
PMETA_START, PMETA_END   = "<!-- AE:PAGEMETA start -->", "<!-- AE:PAGEMETA end -->"
POP_START, POP_END       = "<!-- AE:POPULAR start -->", "<!-- AE:POPULAR end -->"
NEXT_START, NEXT_END     = "<!-- AE:NEXT start -->", "<!-- AE:NEXT end -->"
# One quiet line under a page's free-PDF box: the reader has just taken something useful, which
# is the moment to say what the school can do next. Tagged cta_position=mid_page in GA4.
# (the third link says where the school is: most readers of the reference pages are not in
#  Banqiao, and it gives the local page a link from inside the text of the busiest pages)
_NEXT_TAIL = (f'<a href="{LINE}" target="_blank" rel="noopener">加 LINE 預約程度評估</a>'
              f'　·　<a href="/free-trial/">試聽怎麼進行</a>'
              f'　·　<a href="/banqiao-english-cram-school/">教室在板橋中正路</a></p>{NEXT_END}')
# the local pages (school and area guides) had no link in their text to the school's own page,
# its address or how a trial works: 37 of 43 did not link the main local page at all
_LOCAL_TAIL = ('<a href="/banqiao-english-cram-school/">板橋英文補習班完整介紹</a>'
               '　·　<a href="/contact/">地址與交通</a>'
               f'　·　<a href="/free-trial/">試聽怎麼進行</a></p>{NEXT_END}')
LOCAL_SKIP = {"banqiao-english-cram-school", "banqiao-parent-testimonials"}
# not classed as local pages, but their readers are local parents and they had no link in
# the text to the school's own page (the PDF hub and the "falling behind" guide)
LOCAL_EXTRA = {"download", "elementary-english-catch-up"}
_LOCAL = None
def local_pages():
    global _LOCAL
    if _LOCAL is None:
        try:
            cls = json.load(open(os.path.join(SITE, "data", "page_classes.json"), encoding="utf-8"))["classes"]
            _LOCAL = ({k for k, v in cls.items() if v == "local / cram school"} | LOCAL_EXTRA) - LOCAL_SKIP
        except (OSError, ValueError, KeyError):
            _LOCAL = set()
    return _LOCAL
NEXT_LINE = f'{NEXT_START}<p class="ae-cta">下載之後：想知道孩子現在的英文程度？' + _NEXT_TAIL
# ...and worded for what was just downloaded, where the page has a clear subject (the one
# sentence above sat under all 32 PDF boxes).
NEXT_PDF_ASK = {"sound": "下載之後：想知道孩子哪幾個音還發不準？", "words": "下載之後：想知道孩子的單字量到哪裡？",
                "grammar": "下載之後：想知道孩子的文法卡在哪裡？", "exam": "下載之後：想知道孩子適合考哪一級？",
                "speak": "下載之後：想聽孩子把這些句子說出口？"}
NEXT_PDF = {
    "kk-phonetic-chart": "sound", "phonics-rules-chart": "sound", "english-pronunciation": "sound", "english-alphabet-guide": "sound",
    "moe-1200-words-guide": "words", "sight-words-guide": "words", "sight-words-heart-words-guide": "words",
    "animals-english-vocabulary": "words", "body-parts-english": "words", "colors-english-vocabulary": "words",
    "fruits-english-vocabulary": "words", "countries-english": "words", "jobs-english": "words",
    "english-numbers-guide": "words", "ordinal-numbers-english": "words", "months-english": "words",
    "days-of-week-english": "words", "english-abbreviations-guide": "words",
    "english-tenses-chart": "grammar", "irregular-verbs-list": "grammar",
    "starters-vocabulary-practice": "exam", "movers-vocabulary-practice": "exam", "flyers-vocabulary-practice": "exam",
    "kids-english-levels": "exam",
    "happy-birthday-english": "speak", "mid-autumn-festival-english": "speak", "thank-you-english": "speak", "cheer-up-english": "speak",
}
def next_line(pdir):
    q = NEXT_PDF_ASK.get(NEXT_PDF.get(pdir, ""))
    return f'{NEXT_START}<p class="ae-cta">{q}' + _NEXT_TAIL if q else NEXT_LINE
# The same line for pages with no PDF box, placed at the end of the page's first real section
# (the pass-mark table, the comparison table, the first how-to). The question is worded for
# what the reader came for: a pass mark, a choice of exam, or simply where the child stands.
NEXT_ASK = {"pass": "想知道孩子離通過標準還差多少？", "which": "想知道孩子適合考哪一級？", "level": "想知道孩子現在的英文程度？",
            "local": "想先看看埃森美語怎麼上課？"}
NEXT_MID = {
    "gept-elementary-guide": "pass", "gept-intermediate-guide": "pass", "gept-elementary-speaking-writing": "pass",
    "ket-prep-guide": "pass", "pet-prep-guide": "pass", "fce-prep-guide": "pass",
    "cambridge-english-levels": "which", "cambridge-starters-guide": "which", "cambridge-movers-guide": "which",
    "cambridge-flyers-guide": "which", "ket-vs-gept-comparison": "which", "cambridge-exam-worth-it": "which",
    "kids-english-exams-guide": "which", "gept-kids-guide": "which",
    "cap-english-guide": "level", "english-dates-guide": "level", "english-letter-writing-guide": "level",
    "english-capitalization-guide": "level", "english-self-introduction-kids": "level", "graded-readers-guide": "level",
    "when-to-start-english-for-kids": "level", "kids-english-guide": "level",
}
# No booking line here: the readers are pupils looking for the ministry's login page.
NEXT_SKIP = {"cool-english-guide"}

def next_mid(html, kind):
    """Insert the booking line at the end of the first real section after the hero: the first
    of the two opening sections that holds a table, else the second section."""
    hero = html.find('<section class="page-hero')
    if hero == -1:
        return html
    pos, secs = html.find("</section>", hero), []
    end_main = html.rfind("</main>")
    while len(secs) < 2:
        a = html.find("<section", pos)
        if a == -1 or (end_main != -1 and a > end_main):
            break
        b = html.find("</section>", a)
        if b == -1:
            break
        secs.append((a, b)); pos = b
    if len(secs) < 2:
        return html          # a single long section: the line would land at the very end
    a, b = next(((a, b) for a, b in secs if "<table" in html[a:b]), secs[1])
    # stop before any block another pass put at the end of the section (the seasonal strips are
    # wrappers of their own, some hidden): the line belongs to the section's own content
    cut = min([i for i in (html.find(SEASON_START, a, b), html.find(ASSESS_START, a, b)) if i != -1] or [b])
    at = html.rfind("</div>", a, cut)
    if at == -1:
        return html
    line = f'{NEXT_START}<p class="ae-cta ae-cta-mid">{NEXT_ASK[kind]}' + (_LOCAL_TAIL if kind == "local" else _NEXT_TAIL)
    return html[:at] + line + html[at:]

# The pages people actually arrive on, one click from the homepage, the blog index and the
# 404 page. The top search page sat four clicks deep and six pages could not be reached from
# the homepage at all (2026-10 audit). Order: reference charts, phrases, exams, practice.
POPULAR = [("KK 音標表", "/kk-phonetic-chart/"), ("自然發音規則總表", "/phonics-rules-chart/"),
           ("教育部 1200 單字表", "/moe-1200-words-guide/"), ("不規則動詞三態表", "/irregular-verbs-list/"),
           ("英文 12 時態總表", "/english-tenses-chart/"), ("英文字母表", "/english-alphabet-guide/"),
           ("月份英文", "/months-english/"), ("星期英文", "/days-of-week-english/"), ("序數英文", "/ordinal-numbers-english/"),
           ("英文名字怎麼取", "/english-names/"), ("生日快樂英文", "/happy-birthday-english/"),
           ("中秋節英文", "/mid-autumn-festival-english/"), ("謝謝英文", "/thank-you-english/"), ("加油英文", "/cheer-up-english/"),
           ("劍橋英檢等級對照", "/cambridge-english-levels/"), ("全民英檢初級攻略", "/gept-elementary-guide/"),
           ("會考英文級距", "/cap-english-guide/"), ("Cool English 怎麼用", "/cool-english-guide/"),
           ("學習扶助是什麼", "/learning-support-guide/"), ("領思 Linguaskill", "/linguaskill-guide/"),
           ("英文聽力怎麼練", "/english-listening-practice/"), ("英文口說怎麼練", "/english-speaking-practice/"),
           ("英文閱讀怎麼練", "/english-reading-practice/"), ("英文寫作怎麼練", "/english-writing-practice/"),
           ("颱風英文", "/typhoon-english/"), ("早安英文", "/good-morning-english/"), ("晚安英文", "/good-night-english/"),
           ("星座英文", "/zodiac-signs-english/"), ("科目英文", "/school-subjects-english/"),
           ("免費 A4 學習單下載", "/download/")]
POPULAR_ON = {"index.html", "blog/index.html", "404.html"}

MAPS      = "https://maps.app.goo.gl/hLChkEqAMKCsMWpm6"
TEACHER   = "/certified-american-teacher-banqiao/"
ORG_ID    = ORIGIN + "/#organization"
CREATOR   = {"@type": "Organization", "name": "埃森美語 American English", "url": ORIGIN + "/"}   # ImageObject.creator, inline
LICENSE_URL = ORIGIN + "/chart-license/"
COPYRIGHT = "© 2026 American English 埃森美語 — 免費使用，請註明出處並連回 americanenglish.com.tw/chart-license/"
_OWN_IMG = re.compile(re.escape(ORIGIN) + r"/assets/img/(?:charts|share)/")

def own_image(obj):
    """Licence fields on the school's own images (charts, share cards) so Google can show the
    "Licensable" badge; chart images from build_chart_images.py already had them. Never on the
    blog photos — many are Pexels pictures, not the school's to license. (2026-10-13 plan, H12)"""
    # copyrightNotice too (2026-10-26): Search Console's image-metadata report flagged 41 share
    # cards for it; the chart images from build_chart_images.py carry the same notice.
    if isinstance(obj, dict) and "ImageObject" in _types(obj) and ("license" not in obj or "copyrightNotice" not in obj) and \
            _OWN_IMG.match(str(obj.get("contentUrl") or obj.get("url") or "")):
        obj.update({"license": LICENSE_URL, "acquireLicensePage": LICENSE_URL,
                    "creditText": obj.get("creditText") or "埃森美語 American English", "creator": obj.get("creator") or dict(CREATOR),
                    "copyrightNotice": obj.get("copyrightNotice") or COPYRIGHT})
        return True
    return False

_IMG_DIMS = {}
def image_dims(url):
    """(width, height) of a local image, read from the file (cached per build)."""
    if not url.startswith(ORIGIN + "/"):
        return None
    if url not in _IMG_DIMS:
        f = os.path.join(SITE, url[len(ORIGIN) + 1:].split("?")[0])
        try:
            from PIL import Image
            with Image.open(f) as im:
                _IMG_DIMS[url] = im.size
        except Exception:
            _IMG_DIMS[url] = None
    return _IMG_DIMS[url]
PERSON_ID = ORIGIN + "/#christopher"
OG_DEFAULT = "/assets/img/og-default.jpg"
BYLINE_LINK = f'<a class="byl" href="{TEACHER}">Christopher</a>'      # earlier form, still undone on read
BYL_START, BYL_END = "<!-- AE:BYL start -->", "<!-- AE:BYL end -->"
BYLINE_RE = re.compile(r'(<p[^>]*>(?:作者：Christopher|(?:本文)?由埃森美語創辦人 Christopher (?:撰寫|整理))[^<]*)(</p>)')
# Pictures that were copied onto other pages as their share image along with the template they
# were built from: file name -> the one page that may keep it ("" = none: the second was a
# close-up of a RUSSIAN dictionary, the share image of twenty English-vocabulary pages).
COPIED_IMG = {"kk-phonetics-dictionary-pronunciation-symbols.webp": "kk-phonetics-vs-phonics/",
              "kk-chart-dictionary-closeup.webp": "",
              # build_vocab_topic_pages.py copies its head from the KK page, so a new vocabulary page
              # arrived sharing the KK chart (time/weather/food-english, found by the 2026-10-08 audit)
              "kk-phonetic-chart-full.webp": "kk-phonetic-chart/"}
# Icons: the same three tags on every page. Hand-written pages carried a 340px JPEG logo,
# generated pages carried nothing, so any icon tag found in the page is dropped and the set
# below goes into the SEO block (Google wants a square icon of 48px or a multiple of it).
ICON_ANY_RE = re.compile(r'<link\b(?=[^>]*\brel="(?:shortcut )?icon")[^>]*>\n?')
ICON_NEW = ('<link rel="icon" href="/favicon.ico" sizes="48x48">\n'
            '<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">\n'
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
# The Google rating is on screen on these pages only. Google ignores a rating a business
# marks up about itself, and marking it up where the reader cannot see it is against the
# review-snippet guidelines — so the markup stays where the number is visible.
RATING_PAGES = {"index.html", "banqiao-parent-testimonials/index.html"}
# Pages that are not articles: no "last updated" line and no injected Article node.
NOT_ARTICLE = {"index.html", "404.html", "courses/index.html", "free-trial/index.html", "blog/index.html",
               "download/index.html", "chart-license/index.html", "contact/index.html",
               "banqiao-parent-testimonials/index.html", "cambridge-practice-exam-pack/index.html"}

GA_ID = "G-CH7TGR171G"
# Everything above this stylesheet section is above-the-fold and gets inlined.
# Self-contained landing pages: they ship their own complete <style> AND their own
# header/progress bar, and never link styles.css. Injecting the site CSS overrides their
# design (the site's `.split .stack` rule right-aligns /line/'s mobile hero copy), and
# injecting the chrome gives them a second <header> with duplicate id="siteHeader" /
# id="progress" — invalid HTML and a visibly doubled header on a paid-ad landing page.
# They still get hreflang + breadcrumb + FAQ JSON-LD via the SEO block.
SELF_CONTAINED = {"line/index.html",
                  # private pack delivery: standalone styling, no site nav,
                  # and it must stay out of the crawl surface entirely
                  "pack-9rvvw6p3nnmls4/index.html",
                  # the free flip books (Level 1 since 11-11, all 36 since 12-06): full-screen page-turners with their
                  # own GA4 tag (tools/build_book_pages.py), noindex, so no site nav or footer around them
                  *(f"chris-and-cora-readers/read/{L}{x}/index.html" for L in range(1, 13) for x in "abc")}

def html_escape(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))

# Every other stylesheet and script under /assets/ (calc.css, calc.js, pron.css, pron.js) carried
# a hand-typed ?v=1. They are cached for a year, so an edit without a bump never reached a
# returning visitor: the contrast fixes of 2026-10-01 in calc.css and pron.css did not.
# The key is now the file's content hash, like styles.css and app.js.
_ASSET_HASH = {}
ASSET_VER_RE = re.compile(r'(/assets/(?!styles\.css|app\.js)[A-Za-z0-9_-]+\.(?:css|js))\?v=[0-9A-Za-z]+')
def _asset_ver(m):
    rel = m.group(1)
    if rel not in _ASSET_HASH:
        try:
            _ASSET_HASH[rel] = hashlib.md5(open(os.path.join(SITE, rel.lstrip("/")), "rb").read()).hexdigest()[:8]
        except OSError:
            _ASSET_HASH[rel] = None
    return f"{rel}?v={_ASSET_HASH[rel]}" if _ASSET_HASH[rel] else m.group(0)

def css_fingerprint():
    """Content hash of styles.css — cache-busts automatically whenever the CSS changes,
    which also guarantees the inlined critical block below can never go stale."""
    raw = open(os.path.join(SITE, "assets", "styles.css"), "rb").read()
    return hashlib.md5(raw).hexdigest()[:8]

def critical_css():
    """Kept for callers (tools/build_calendar_page.py passes its result to process_page).
    The site no longer inlines a critical slice of styles.css; see crit_block()."""
    return ""

# Web fonts, the same on every page, declared right in the page instead of through Google's
# stylesheet, and loaded so that they can never move the page:
#   - @font-face rules inline (latin + latin-ext of the five files), so the browser knows the
#     font files as soon as it reads <head>. The old route was page -> Google stylesheet ->
#     font file, two extra hops, and the font landed after the first paint.
#   - the two heading faces and the label face are preloaded.
#   - font-display: optional. A font that is there when the page is first drawn is used; one
#     that arrives later is kept for the next page view and never swapped in. A swap re-wraps
#     headings and the text in the download boxes: 0.04-0.15 layout shift in Lighthouse.
#     Checked on a first visit with an instant local server (the hardest case): the heading
#     and body fonts were in use on 4 loads of 5.
# The file addresses are Google's versioned, immutable ones (v23 / v17). If a face is ever
# retired the text falls back to the system font; nothing breaks. tools/fetch_fonts.py copies
# the ten files into assets/fonts/, and from then on the pages use those (see fonts_block).
FONTS_START, FONTS_END = "<!-- AE:FONTS start -->", "<!-- AE:FONTS end -->"
GSTATIC = "https://fonts.gstatic.com/s/"
FONT_DIR = os.path.join(SITE, "assets", "fonts")
_U_LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
            "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
_U_LATIN_EXT = ("U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,"
                "U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF")
# (family, style, weight range, latin file, latin-ext file, preload)
FONT_FACES = [
    ("DM Serif Display", "normal", "400", "dmserifdisplay/v17/-nFnOHM81r4j6k0gjAW3mujVU2B2G_Bx0vrx52g.woff2",
     "dmserifdisplay/v17/-nFnOHM81r4j6k0gjAW3mujVU2B2G_5x0vrx52jJ3Q.woff2", True),
    ("DM Serif Display", "italic", "400", "dmserifdisplay/v17/-nFhOHM81r4j6k0gjAW3mujVU2B2G_VB0PD2xWr53A.woff2",
     "dmserifdisplay/v17/-nFhOHM81r4j6k0gjAW3mujVU2B2G_VB3vD2xWr53BJl.woff2", True),
    ("Baloo 2", "normal", "500 800", "baloo2/v23/wXKrE3kTposypRyd51jcAM4olXc.woff2",
     "baloo2/v23/wXKrE3kTposypRyd51bcAM4olXcLtA.woff2", True),
    ("DM Sans", "normal", "400 900", "dmsans/v17/rP2Hp2ywxg089UriCZOIHTWEBlw.woff2",
     "dmsans/v17/rP2Hp2ywxg089UriCZ2IHTWEBlwu8Q.woff2", False),
    ("DM Sans", "italic", "400", "dmsans/v17/rP2Wp2ywxg089UriCZaSExdy3sGt9zz86GPwyKy58UfivUw.woff2",
     "dmsans/v17/rP2Wp2ywxg089UriCZaSExdy3sGt9zz86GPwyKK58UfivUw4aw.woff2", False),
]
def font_local_name(remote):
    """dmsans/v17/rP2H….woff2 -> dmsans-v17-rP2H….woff2 (one flat folder under assets/fonts/)."""
    return remote.replace("/", "-")

def fonts_block():
    """Google's copies by default; the site's own copies once tools/fetch_fonts.py has put all
    ten files in assets/fonts/ (same connection as the page, so no second handshake)."""
    local = all(os.path.exists(os.path.join(FONT_DIR, font_local_name(f)))
                for fam, st, w, a, b, pre in FONT_FACES for f in (a, b))
    url = (lambda f: "/assets/fonts/" + font_local_name(f)) if local else (lambda f: GSTATIC + f)
    face = lambda fam, style, weight, f, rng: (
        f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};font-display:optional;"
        f"src:url({url(f)}) format('woff2');unicode-range:{rng}}}")
    return (f"{FONTS_START}\n"
            + ("" if local else '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n')
            + "".join(f'<link rel="preload" as="font" type="font/woff2" crossorigin href="{url(f)}">\n'
                      for fam, st, w, f, fx, pre in FONT_FACES if pre)
            + "<style>" + "".join(face(fam, st, w, f, _U_LATIN) + face(fam, st, w, fx, _U_LATIN_EXT)
                                  for fam, st, w, f, fx, pre in FONT_FACES) + "</style>\n"
            + f"{FONTS_END}\n")
FONTS_BLOCK = fonts_block()
OLD_FONTS_RE = re.compile(r'(?:<noscript>\s*)?<link\b[^>]*\bhref="https://fonts\.(?:googleapis|gstatic)\.com[^"]*"[^>]*>(?:\s*</noscript>)?\n?')

def crit_block(ver, crit=""):
    """The stylesheet, loaded the plain way. Until 2026-10 the top of styles.css was inlined
    in every page and the file itself loaded late; that painted a moment sooner, but the
    inlined part did not cover article text, tables or download boxes, so those were re-laid
    when the full file arrived (0.03-0.05 layout shift on a slow phone, hidden only because the
    page content used to start invisible). One 13 KB request on the connection that is already
    open, and the page is drawn once."""
    return f'{CRIT_START}\n<link rel="stylesheet" href="/assets/styles.css?v={ver}">\n{CRIT_END}\n'

META_PIXEL_ID = "1023907773471013"

def gtm_block():
    """GA4 loaded on first interaction, or 2.5s after load — whichever comes first.
    Config is queued into dataLayer immediately, so no events are lost, but GTM's
    ~190ms of script evaluation and its long tasks leave the critical path."""
    return (
        f"{GTM_START}\n<script>(function(){{window.dataLayer=window.dataLayer||[];"
        "function gtag(){dataLayer.push(arguments);}window.gtag=gtag;"
        f"gtag('js',new Date());gtag('config','{GA_ID}');"
        # Meta Pixel on every page, same deferred loader. The stub queues init and
        # PageView now and fbevents.js drains the queue when it loads, so the
        # landing-page view still registers -- Meta needs it on the destination page
        # to optimise for landing page views at all. This is the ONE place the pixel
        # is initialised; pages that fire their own events (Lead on /line/, 購買 taps
        # on the pack page) call fbq but must not init or track PageView again.
        "if(!window.fbq){var n=window.fbq=function(){n.callMethod?"
        "n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
        "window._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];}"
        f"fbq('init','{META_PIXEL_ID}');fbq('track','PageView');"
        "var loaded=0,load=function(){if(loaded)return;loaded=1;"
        "var s=document.createElement('script');s.async=1;"
        f"s.src='https://www.googletagmanager.com/gtag/js?id={GA_ID}';"
        "document.head.appendChild(s);"
        "var f=document.createElement('script');f.async=1;"
        "f.src='https://connect.facebook.net/en_US/fbevents.js';"
        "document.head.appendChild(f);};"
        "['pointerdown','keydown','touchstart','scroll'].forEach(function(e){"
        "addEventListener(e,load,{once:true,passive:true});});"
        f"addEventListener('load',function(){{setTimeout(load,2500);}});}})();</script>\n{GTM_END}\n"
    )

# the original eager GA4 pair, replaced by the deferred loader above
OLD_GTM_RE = re.compile(
    r'<script async src="https://www\.googletagmanager\.com/gtag/js\?id=' + GA_ID + r'"></script>\s*'
    r'<script>window\.dataLayer=window\.dataLayer\|\|\[\];function gtag\(\)\{dataLayer\.push\(arguments\);\}'
    r"gtag\('js',new Date\(\)\);gtag\('config','" + GA_ID + r"'\);</script>\s*")
# any bare stylesheet link (superseded by the inlined critical block + preload)
PLAIN_CSS_RE = re.compile(r'<link rel="stylesheet" href="/assets/styles\.css(?:\?v=[^"]*)?">\s*')

def jd(obj):  # compact, unicode-preserving (matches existing static JSON-LD); "<" escaped so
    # a FAQ answer or headline containing "</script>" cannot end the JSON-LD element early
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

def page_key(path):  # mirror app.js pageKey()
    p = path.split("?")[0].split("#")[0].rstrip("/")
    p = p.split("/")[-1].replace(".html", "")
    return p or "index"

def nav_links(active_key, is_drawer):
    out = []
    for t, h in NAV:
        active = ' class="active"' if page_key(h) == active_key else ""
        out.append(f'<a href="{h}"{active}>{t}</a>')
    cls = "btn btn-primary" + ("" if is_drawer else " nav-cta")
    out.append(f'<a href="{LINE}" target="_blank" rel="noopener" class="{cls}">LINE 預約試聽</a>')
    return "".join(out)

def chrome_block(active_key):
    return (
        f"{CHROME_START}\n"
        '<div class="progress" id="progress"></div>\n'
        '<header class="site-header" id="siteHeader"><div class="wrap nav">'
        f'<a href="/" class="brand"><img class="brand-logo" src="{LOGO_SMALL}" '
        'alt="American English 埃森美語 logo" width="38" height="38" fetchpriority="high">埃森<b>美語</b></a>'
        f'<nav class="nav-links" aria-label="主選單">{nav_links(active_key, False)}</nav>'
        '<button class="hamburger" id="hamburger" aria-label="開啟選單" aria-expanded="false" '
        'aria-controls="drawer"><span></span><span></span><span></span></button>'
        "</div></header>\n"
        f'<nav class="drawer" id="drawer" aria-label="行動版選單">{nav_links(active_key, True)}</nav>\n'
        f"{CHROME_END}\n"
    )

def footer_block():
    """The same footer the homepage carries, baked into the page so a crawler that does
    not run scripts still finds the address, phone and map on every URL."""
    tel = "+886928067772"
    return (
        f"{FOOT_START}\n"
        '<footer class="site-footer"><div class="wrap"><div class="foot-grid"><div>'
        f'<div class="foot-logo"><img class="foot-logo-img" src="{LOGO_SMALL}" alt="American English 埃森美語 logo" '
        'width="34" height="34" loading="lazy" decoding="async">American English 埃森美語</div>'
        '<p class="foot-tag">板橋中正路在地深耕的美籍外師英文補習班。100% 美籍持證教師、每班 12 人小班制。</p>'
        f'<p class="foot-nap">220 新北市板橋區中正路89巷4號1樓<span class="foot-sep">　｜　</span><a href="tel:{tel}">☎ 0928-067-772</a></p></div>'
        '<nav class="foot-links" aria-label="頁尾導覽">'
        '<div class="foot-col"><p class="foot-h">課程</p><a href="/banqiao-english-cram-school/">板橋英文補習班</a>'
        '<a href="/courses/">課程總覽</a><a href="/kids-english-banqiao/">兒童美語</a>'
        '<a href="/junior-high-english-banqiao/">國中英文</a><a href="/free-trial/">預約試聽</a></div>'
        '<div class="foot-col"><p class="foot-h">學習資源</p><a href="/exams/">劍橋英檢</a><a href="/gept/">全民英檢</a>'
        '<a href="/english-pronunciation/">英文發音</a><a href="/download/">免費下載</a>'
        '<a href="/chart-license/">圖表授權</a></div>'
        f'<div class="foot-col"><p class="foot-h">關於</p><a href="{TEACHER}">師資介紹</a>'
        '<a href="/banqiao-parent-testimonials/">家長見證</a><a href="/blog/">部落格</a>'
        '<a href="/contact/">聯絡與交通</a></div>'
        f'<div class="foot-col"><p class="foot-h">聯絡</p><a href="tel:{tel}">電話 0928-067-772</a>'
        f'<a href="{LINE}" target="_blank" rel="noopener">LINE 線上預約</a>'
        f'<a href="{MAPS}" target="_blank" rel="noopener">Google 地圖位置</a>'
        f'<a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook 粉絲專頁</a></div>'
        '</nav></div>'
        '<div class="foot-bottom"><span>© 2026 American English 埃森美語</span>'
        '<span>私立埃森美語文理短期補習班　｜　新北市政府立案 社補教社字第115026號　｜　統一編號 61476523</span>'
        '<span>220 新北市板橋區中正路89巷4號1樓</span></div>'
        '<div class="foot-pref"><div google-add-preferred-source-btn data-theme="dark" data-lang="zh-TW"></div></div>'
        f"</div></footer>\n{FOOT_END}\n")

def popular_block():
    links = "".join(f'<a href="{h}">{t}</a>' for t, h in POPULAR
                    if os.path.exists(os.path.join(SITE, h.strip("/"), "index.html")))
    return (f"{POP_START}\n"
            '<section class="section bg-soft pop-sec"><div class="wrap">'
            '<div class="center stack"><span class="eyebrow eyebrow-yellow">熱門學習資源</span>'
            '<h2>家長最常查的<em>英文對照表與指南</em></h2></div>'
            f'<nav class="pop-links" aria-label="熱門學習資源">{links}</nav>'
            f"</div></section>\n{POP_END}\n")

def pmeta_block(date):
    """'Last updated' strip for pages with no byline; sits at the end of <main>."""
    y, m, d = date.split("-")
    return (f"{PMETA_START}\n"
            f'<div class="page-meta"><div class="wrap"><span>最後更新：<time datetime="{date}">{y} 年 {int(m)} 月 {int(d)} 日</time></span>'
            f'<span>內容製作：<a href="{TEACHER}">埃森美語 American English</a></span></div></div>\n'
            f"{PMETA_END}\n")

def byline_date(date):
    """The same date, appended to the byline. Plain text on purpose: a link inside this short
    paragraph makes text extractors (trafilatura) drop the whole author line."""
    y, m, d = date.split("-")
    return (f'{PMETA_START}｜<span class="byl-d">最後更新 <time datetime="{date}">{y} 年 {int(m)} 月 {int(d)} 日</time></span>'
            f'{PMETA_END}')

# The link to the author's page sits in a strip at the END of <main>, not under the byline:
# a link-only paragraph next to the byline made text extractors (trafilatura) drop the author
# line, the date and often the <h1> with it (6 of 90 pages kept the author; 38 of 40 without).
BYL_MORE = (f'{BYL_START}<div class="page-meta"><div class="wrap"><span>作者：<a href="{TEACHER}">Christopher｜埃森美語創辦人</a>'
            f'（<a href="{TEACHER}">關於作者</a>）</span></div></div>\n{BYL_END}')

def snippet_width(t):
    """Display width the way a search result measures it: a CJK or full-width character
    takes two units, a Latin one takes one. Counting characters hid every overflow on
    this site — 37 Chinese characters "fit" a 60-character limit and still get cut."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in t)

TITLE_MAX, DESC_MIN, DESC_MAX = 60, 100, 160     # width units; title is measured without the brand suffix
BRAND_SUFFIX = "｜埃森美語"
BRAND_RE = re.compile(r"(｜| — )埃森美語$")

# Search-result titles and descriptions live in ONE file, data/snippets.json, keyed by the
# page's folder. Whatever a page or its generator wrote, the build puts these in the head —
# so a snippet is edited in one place and a regenerated page cannot bring the old one back.
SNIPPETS_FILE = os.path.join(SITE, "data", "snippets.json")
_SNIPPETS = None
def apply_snippet(html, rel):
    global _SNIPPETS
    if _SNIPPETS is None:
        try:
            _SNIPPETS = json.load(open(SNIPPETS_FILE, encoding="utf-8"))
        except FileNotFoundError:
            _SNIPPETS = {}
    e = _SNIPPETS.get(os.path.dirname(rel) or os.path.splitext(rel)[0])
    if not isinstance(e, dict):
        return html
    def meta(html, attr, name, value):
        v = html_escape(value)
        pat = re.compile(r'<meta\s+(?:%s="%s"\s+content="[^"]*"|content="[^"]*"\s+%s="%s")\s*/?>' % (attr, re.escape(name), attr, re.escape(name)))
        return pat.sub(lambda m: f'<meta {attr}="{name}" content="{v}">', html, count=1)
    if e.get("title"):
        t = e["title"]
        html = re.sub(r"<title>.*?</title>", lambda m: "<title>" + t.replace("&", "&amp;").replace("<", "&lt;") + "</title>", html, count=1, flags=re.S)
        short = BRAND_RE.sub("", t)
        html = meta(html, "property", "og:title", short)
        html = meta(html, "name", "twitter:title", short)
    if e.get("description"):
        d = e["description"]
        html = meta(html, "name", "description", d)
        html = meta(html, "property", "og:description", d)
        html = meta(html, "name", "twitter:description", d)
    return html

PUBLISHED_LEDGER = os.path.join(SITE, "data", "published.json")
_PUBLISHED = None
_GIT_ADDS = None
def _git_first_add(rel):
    """Day the file first entered the repo, or None when git cannot say (a shallow CI clone
    reports every file as added in its single commit, so it is not trusted)."""
    global _GIT_ADDS
    if _GIT_ADDS is None:
        _GIT_ADDS = {}
        try:
            shallow = subprocess.run(["git", "-C", SITE, "rev-parse", "--is-shallow-repository"],
                                     capture_output=True, text=True).stdout.strip()
            if shallow == "false":
                out = subprocess.run(["git", "-C", SITE, "log", "--diff-filter=A", "--name-only", "--format=@%as"],
                                     capture_output=True, text=True).stdout
                day = None
                for line in out.splitlines():
                    if line.startswith("@"):
                        day = line[1:]
                    elif line.strip():
                        _GIT_ADDS[line.strip()] = day     # log runs newest first: the last write wins = first add
        except Exception:
            pass
    return _GIT_ADDS.get(rel)

def published_date(rel, today):
    """Publication date of a page. Kept in data/published.json so the weekly CI job and a
    local build always agree; a page seen for the first time is dated from git, else today."""
    global _PUBLISHED
    if _PUBLISHED is None:
        try:
            _PUBLISHED = json.load(open(PUBLISHED_LEDGER, encoding="utf-8"))
        except FileNotFoundError:
            _PUBLISHED = {}
    if rel not in _PUBLISHED:
        _PUBLISHED[rel] = _git_first_add(rel) or today
        os.makedirs(os.path.dirname(PUBLISHED_LEDGER), exist_ok=True)
        json.dump(_PUBLISHED, open(PUBLISHED_LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    return _PUBLISHED[rel]

PERSON_REF = {"@type": "Person", "@id": PERSON_ID, "name": "Christopher", "url": ORIGIN + TEACHER}
# an author that names itself in place (Google's Article check wants author.name, not just an @id)
ORG_REF = {"@type": "EducationalOrganization", "@id": ORG_ID, "name": "埃森美語 American English", "url": ORIGIN + "/"}
WEBSITE_ID = ORIGIN + "/#website"
# list pages: a set of links to other pages, not an article of their own
HUB_PAGES = {"english-names/index.html", "english-vocabulary-by-topic/index.html", "english-pronunciation/index.html"}
PAGE_KIND = {"index.html": "WebPage", "blog/index.html": "CollectionPage", "download/index.html": "CollectionPage",
             "courses/index.html": "WebPage", "free-trial/index.html": "WebPage",
             "banqiao-parent-testimonials/index.html": "WebPage",
             # the three selling pages carried only a Product node (audit 11-17): say what the page itself is
             "chris-and-cora-readers/index.html": "WebPage", "english-grammar-books/index.html": "WebPage",
             "cambridge-practice-exam-pack/index.html": "WebPage"}

_FULL_ORG = None
def full_org():
    """The homepage's Organization node is the single source; every other page gets a copy
    without the rating. Before this, four different Organization blocks were in circulation."""
    global _FULL_ORG
    if _FULL_ORG is None:
        src = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', strip_block(src, SEO_START, SEO_END), re.S):
            try:
                d = json.loads(m.group(1))
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("@id") == ORG_ID and "geo" in d:
                _FULL_ORG = d
                break
        if _FULL_ORG is None:
            _FULL_ORG = dict(ORG_LD)
    return _FULL_ORG

def org_node(rel, own=None):
    d = json.loads(json.dumps(full_org()))
    d["url"] = ORIGIN + "/"
    if isinstance(d.get("founder"), dict):
        d["founder"] = dict(PERSON_REF)
    d.pop("review", None)           # the marked-up review texts were not the quotes shown on the page
    # one source for the rating: the home page's node. A page's own copy used to win here, so
    # the testimonials page kept publishing 4.9 / 208 after the home node was corrected to what
    # the Google listing shows.
    if rel not in RATING_PAGES:
        d.pop("aggregateRating", None)
    return d

ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle"}
OWN_TYPES = ARTICLE_TYPES | {"CollectionPage", "Quiz", "WebApplication", "Product", "ItemList", "WebPage", "Course", "LearningResource"}

def _types(node):
    t = node.get("@type")
    return set(t) if isinstance(t, list) else {t}

DATED_TYPES = {"Quiz", "CollectionPage", "WebApplication", "WebPage", "LearningResource"}

def normalize_ld(html, rel, canon, headline, desc, image, published, modified, has_byline, seo_title="", has_faq=False):
    """One consistent graph out of the hand-written JSON-LD: the same Organization node on
    every page, one author that matches the visible credit, dates that follow the page, and
    no Article block describing a different URL (nine pages were shipping the BlogPosting
    of the article they had been copied from). Returns (html, types found)."""
    found = set()
    author = dict(PERSON_REF) if has_byline else dict(ORG_REF)
    def refs(v):
        """Swap an inline copy of the school ({"@type":"Organization","name":…}) for a reference."""
        ch = own_image(v)
        if isinstance(v, dict):
            for k, x in list(v.items()):
                if k == "creator" and isinstance(x, dict) and (x.get("@id") == ORG_ID or (
                        _types(x) & {"Organization", "EducationalOrganization"} and re.search("埃森|American English", str(x.get("name", ""))))):
                    # Google's image-metadata check reads `creator` in place and does not follow an
                    # @id: a bare reference is "Invalid object type for field creator" (GSC 10-02).
                    # No @id here either: a page whose html contains the org @id is taken to define
                    # the org node, and the build would then drop the real one (tried 10-02).
                    if x != CREATOR:
                        v[k] = dict(CREATOR); ch = True
                elif k == "provider" and isinstance(x, dict) and (x.get("@id") == ORG_ID or (
                        _types(x) & {"Organization", "EducationalOrganization"} and re.search("埃森|American English", str(x.get("name", ""))))):
                    # a Course's provider is read in place too: name it, as ORG_REF does for authors
                    if x != ORG_REF:
                        v[k] = dict(ORG_REF); ch = True
                elif isinstance(x, dict) and "@id" not in x and (_types(x) & {"Organization", "EducationalOrganization"}) \
                   and re.search("埃森|American English", str(x.get("name", ""))):
                    v[k] = {"@id": ORG_ID}; ch = True
                elif isinstance(x, dict) and "@id" not in x and "WebSite" in _types(x):
                    v[k] = {"@id": WEBSITE_ID}; ch = True        # an inline copy of the site node
                else:
                    ch = refs(x) or ch
        elif isinstance(v, list):
            for x in v:
                ch = refs(x) or ch
        return ch
    def article_for_other_page(node):
        if not (isinstance(node, dict) and _types(node) & ARTICLE_TYPES):
            return False
        me = node.get("mainEntityOfPage")
        me = me.get("@id") if isinstance(me, dict) else me
        return me != canon

    docs = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>\n?', html, flags=re.S):
        try:
            docs.append((m, json.loads(m.group(1))))
        except ValueError:
            docs.append((m, None))
    def nodes_of(d):
        if isinstance(d, dict):
            return d["@graph"] if isinstance(d.get("@graph"), list) else [d]
        return d if isinstance(d, list) else []
    # a FAQPage the page wrote itself (the practice hubs) counts as "has a FAQ" too: their page
    # node was never linked to it because only the FAQ built from the visible list was counted
    if not has_faq:
        has_faq = any(isinstance(n, dict) and "FAQPage" in _types(n) and n.get("@id") == canon + "#faq"
                      for _, d in docs if d is not None for n in nodes_of(d))
    # a page-level node of its own (a calculator's WebApplication, a generated Article …)
    # means a copied Article block is a leftover: drop it rather than rewrite it
    own = any(isinstance(n, dict) and (_types(n) & OWN_TYPES) and not article_for_other_page(n)
              for _, d in docs if d is not None for n in nodes_of(d))
    # Two article nodes about this same URL (five pronunciation pages kept the BlogPosting of
    # the article they were copied from next to their own Article): keep the page's own one —
    # the block under the AE:ARTICLE-LD marker — else the first, and drop the rest.
    mine = [(m, n) for m, d in docs if d is not None for n in nodes_of(d)
            if isinstance(n, dict) and (_types(n) & ARTICLE_TYPES) and not article_for_other_page(n)]
    extra = set()
    if len(mine) > 1:
        marked = [n for m, n in mine if html[:m.start()].rstrip().endswith("<!-- AE:ARTICLE-LD -->")]
        keep_node = marked[0] if marked else mine[0][1]
        extra = {id(n) for _, n in mine if n is not keep_node}

    def fix(node):
        changed = False
        ts = _types(node)
        found.update(t for t in ts if t)
        if node.get("@id") == ORG_ID and ts & {"EducationalOrganization", "LocalBusiness", "Organization"}:
            new = org_node(rel, node)
            if new != node:
                node.clear(); node.update(new); changed = True
        elif "Person" in ts and node.get("name") == "Christopher" and "jobTitle" in node:
            for k, v in (("@id", PERSON_ID), ("url", ORIGIN + TEACHER)):
                if node.get(k) != v:
                    node[k] = v; changed = True
            if isinstance(node.get("hasCredential"), str):
                node["hasCredential"] = {"@type": "EducationalOccupationalCredential",
                                         "credentialCategory": node["hasCredential"]}
                changed = True
        elif ts & ARTICLE_TYPES:
            if article_for_other_page(node):          # the page's only page-level block: rewrite it
                node["headline"], node["description"], node["mainEntityOfPage"] = headline[:110], desc, canon
                # the copied page's identity goes too: another page's @id on this page made two nodes
                # with one id describing different content
                if "@id" in node: node["@id"] = canon + "#article"
                if "url" in node: node["url"] = canon
                node["datePublished"] = published
                if image: node["image"] = image
                changed = True
            pub = node.get("datePublished") or published
            mod = max(modified, pub[:10])
            if node.get("dateModified") != mod:
                node["dateModified"] = mod; changed = True
            if "@id" not in node:
                node["@id"] = canon + "#article"; changed = True
            if image and (not node.get("image") or (isinstance(node.get("image"), str)
                          and node["image"].endswith((OG_DEFAULT, LOGO)) and node["image"] != image)):
                node["image"] = image; changed = True
            # the headline is the title a reader sees (the <h1>); the search title, when it is
            # worded differently, is kept as alternativeHeadline. 46 of 139 article nodes carried
            # the search title as headline and so disagreed with the page.
            if headline and node.get("headline") != headline[:110]:
                node["headline"] = headline[:110]; changed = True
            alt = seo_title if seo_title and seo_title != headline[:110] else None
            if node.get("alternativeHeadline") != alt:
                if alt: node["alternativeHeadline"] = alt
                else: node.pop("alternativeHeadline", None)
                changed = True
            if rel in HUB_PAGES and node.get("@type") == "Article":
                node["@type"] = "CollectionPage"; node.setdefault("name", headline[:110]); changed = True
        elif ts & DATED_TYPES:
            pub = node.get("datePublished") or published
            mod = max(modified, pub[:10])
            if node.get("datePublished") != pub or node.get("dateModified") != mod:
                node["datePublished"], node["dateModified"] = pub, mod; changed = True
        if node.get("@id") != ORG_ID:
            changed = refs(node) or changed
        # the author in the markup is whoever the page credits on screen: the founder where
        # there is a byline, the school where the page says "內容製作：埃森美語"
        au = node.get("author")
        if isinstance(au, dict) and (au.get("name") == "Christopher" or au.get("@id") in (PERSON_ID, ORG_ID)) and au != author:
            node["author"] = dict(author); changed = True
        # every page-level node says who made it, who publishes it and which site it belongs to
        # (the practice hubs, the calculators and all WebPage nodes had no author)
        if ts & (ARTICLE_TYPES | DATED_TYPES) and not article_for_other_page(node):
            for k, v in (("author", dict(author)), ("publisher", {"@id": ORG_ID}), ("isPartOf", {"@id": WEBSITE_ID}),
                         ("inLanguage", "zh-Hant-TW")):
                if k not in node:
                    node[k] = v; changed = True
            if ts & {"WebPage", "CollectionPage"}:
                if "@id" not in node:
                    node["@id"] = canon + "#webpage"; changed = True
                if "url" not in node:
                    node["url"] = canon; changed = True
                pi = node.get("primaryImageOfPage")
                if isinstance(pi, str) or (pi is None and image and "image" not in node):
                    node["primaryImageOfPage"] = {"@type": "ImageObject", "url": pi or image}; changed = True
                    own_image(node["primaryImageOfPage"])
                # the page's own share picture, not the brand card it had before it got one
                # (a hub converted from Article leaves the Article branch, which did this swap)
                pi = node.get("primaryImageOfPage")
                if image and isinstance(pi, dict) and str(pi.get("url", "")).endswith((OG_DEFAULT, LOGO)) and pi["url"] != image:
                    pi["url"] = image; changed = True
                if image and isinstance(node.get("image"), str) and node["image"].endswith((OG_DEFAULT, LOGO)) and node["image"] != image:
                    node["image"] = image; changed = True
            faq_ref = {"@id": canon + "#faq"}
            if has_faq and ts & (ARTICLE_TYPES | {"WebPage", "CollectionPage"}):
                hp = node.get("hasPart")
                if hp is None:
                    node["hasPart"] = faq_ref; changed = True
                elif isinstance(hp, list) and faq_ref not in hp:      # a hub that lists its pages
                    hp.append(faq_ref); changed = True
            elif not has_faq and node.get("hasPart") == faq_ref:
                del node["hasPart"]; changed = True
        # the exam pack is a download: tiers told apart by sku, no shipping block
        if "Product" in ts:
            offers = node.get("offers")
            for of in (offers if isinstance(offers, list) else [offers] if isinstance(offers, dict) else []):
                if "shippingDetails" in of:
                    del of["shippingDetails"]; changed = True
                if "sku" not in of and of.get("price"):
                    of["sku"] = "ae-exam-pack-" + str(of["price"]); changed = True
        return changed

    for m, d in reversed(docs):
        if d is None:
            continue
        changed = False
        if id(d) in extra or (own and article_for_other_page(d)):
            html = html[:m.start()] + html[m.end():]
            continue
        for holder in ([d["@graph"]] if isinstance(d, dict) and isinstance(d.get("@graph"), list) else [d] if isinstance(d, list) else []):
            keep = [n for n in holder if not (id(n) in extra or (own and article_for_other_page(n)))]
            if len(keep) != len(holder):
                holder[:] = keep; changed = True
        for n in nodes_of(d):
            if isinstance(n, dict):
                changed = fix(n) or changed
        if changed:
            tail = "\n" if m.group(0).endswith("\n") else ""
            html = html[:m.start()] + f'<script type="application/ld+json">{jd(d)}</script>{tail}' + html[m.end():]
    return html, found

# ---- heading outline ---------------------------------------------------------------------
# A heading that skips a level (an <h4> card title straight under an <h2>, the task box under
# the <h1>) reads as a broken outline to a screen reader and fails the heading-order check on
# 42 pages. The tag and its styling stay; the level announced is corrected to "one deeper than
# the heading before it". Recomputed on every build from the tags alone, so it is idempotent.
HEAD_TAG_RE = re.compile(r"<h([1-6])\b([^>]*)>")
ARIA_LVL_RE = re.compile(r'\s*role="heading" aria-level="\d"')
def heading_levels(html):
    parts = re.split(r"(<script\b.*?</script>|<template\b.*?</template>|<!--.*?-->)", html, flags=re.S)
    path = {}                                  # tag level -> level announced, for the open branch
    def fix(m):
        lvl, attrs = int(m.group(1)), ARIA_LVL_RE.sub("", m.group(2))
        for k in [k for k in path if k >= lvl]:      # a heading closes every deeper or equal one
            del path[k]
        above = max(path) if path else 0
        eff = path[above] + 1 if above else lvl      # one deeper than its parent; same tag = same level
        path[lvl] = eff
        return f'<h{lvl} role="heading" aria-level="{eff}"{attrs}>' if eff != lvl else f"<h{lvl}{attrs}>"
    for i in range(0, len(parts), 2):
        parts[i] = HEAD_TAG_RE.sub(fix, parts[i])
    return "".join(parts)

# ---- readable text colours (WCAG AA) -------------------------------------------------------
# The page generators write their own <style> blocks, and they colour small labels with the
# bright brand hues (white on LINE green is 2.3:1, sky blue on white 2.4:1) and with light
# greys (2.6-3.7:1). AA asks 4.5:1. Editing twenty generators (four of which no longer run)
# would drift; this pass runs on every page after whatever generator wrote it, and changes
# TEXT colour only: fills, borders and pictures keep the brand colours.
#   blue / green text          -> the darker inks defined in styles.css (:root)
#   text in a card's own hue   -> color-mix(): the same hue, 45% darker
#   light grey text            -> var(--muted), except in rules for dark panels
#   white text on a bright fill-> navy (the yellow and pastel buttons already did this)
# Idempotent: nothing it writes matches again. <style id="crit"> is styles.css itself and is
# left alone; so are JSON-LD and scripts.
INK_GREYS = r"#94a3b8|#8a94a3|#8b9bb0|#7c8797|#7b8794|#a3b0c2|#6b7a8d|#9aa5b4|#9ca3af|#a0aec0|#8a93a8"
INK_FILLS = r"var\(--(?:blue|green|coral|purple|yellow|c|gc|pc)\)|#1cb0f6|#06c755|#ce82ff|#f0997b|#ffc828|#ec6f9e"
# literal colours used as text, and the darker shade of the same hue that reaches 4.5:1 on
# white and on the pale tint it usually sits on
INK_HEX = {"#1cb0f6": "var(--blue-ink)", "#1391cc": "var(--blue-ink)", "#06c755": "var(--green-ink)",
           "#04a046": "var(--green-ink)", "#049b48": "var(--green-ink)", "#16a34a": "#12873d", "#2bac5b": "#207f43",
           "#c96a48": "#a8502f", "#d9704c": "#a8502f", "#d9534f": "#c9302c", "#e5484d": "#d3262c",
           "#e65100": "#b13e00", "#827717": "#6f6612", "#2e7d32": "#286e2c", "#c62828": "#b42424",
           "#1565c0": "#135db1", "#418944": "#3a7a3d", "#b8860b": "#8e6708", "#a94fe0": "#9238cf",
           "#ce82ff": "#8a3fc9", "#f0997b": "#a8502f", "#ec6f9e": "#b83a6f", "#4c6fe7": "#4868e0",
           "#ffc828": "#8e6900", "#ffb000": "#8e6900", "#f5a000": "#8e6900", "#e0a800": "#8e6900"}
_COLOR = r"(?<![-\w])color:\s*"
def _ink_decls(body, dark=False, inline=False):
    b = re.sub(_COLOR + r"var\(--blue(?:-dk)?(?:,\s*#1cb0f6)?\)", "color:var(--blue-ink)", body, flags=re.I)
    b = re.sub(_COLOR + r"var\(--green(?:-dk)?(?:,\s*#06c755)?\)", "color:var(--green-ink)", b, flags=re.I)
    b = re.sub(_COLOR + r"var\(--pd,\s*var\(--pc\)\)", "color:color-mix(in srgb,var(--pc) 50%,#000)", b)
    filled = re.search(r"background(?:-color)?:\s*(?:" + INK_FILLS + ")", b, re.I)
    if not dark:
        # (yellow is left alone: it is used for stars and for figures on the navy panels; and an
        #  inline style gives no selector to tell a dark panel by, so theme hues stay as written there)
        if not inline:
            b = re.sub(_COLOR + r"var\(--(c|gc|pc|w|purple|coral)\)", r"color:color-mix(in srgb,var(--\1) 50%,#000)", b)
        b = re.sub(_COLOR + "(?:" + INK_GREYS + r")\b", "color:var(--muted)", b, flags=re.I)
        b = re.sub(_COLOR + r"(#[0-9a-f]{6})\b", lambda m: "color:" + INK_HEX.get(m.group(1).lower(), m.group(1)), b, flags=re.I)
    if filled:
        b = re.sub(_COLOR + r"(?:#fff(?:fff)?|white)\b", "color:var(--navy)", b, flags=re.I)
    return b

def ink_pass(html):
    def css(m):
        if 'id="crit"' in m.group(1):
            return m.group(0)
        def rule(r):
            dark = bool(re.search(r"navy|dark|footer|\.bg-n|\.site-f|stage|glyph|night", r.group(1)))
            return r.group(1) + "{" + _ink_decls(r.group(2), dark) + "}"
        return m.group(1) + re.sub(r"([^{}]+)\{([^{}]*)\}", rule, m.group(2)) + m.group(3)
    html = re.sub(r"(<style\b[^>]*>)(.*?)(</style>)", css, html, flags=re.S)
    # inline style="" attributes, outside <script> (quiz data and JSON-LD carry no CSS)
    parts = re.split(r"(<script\b.*?</script>)", html, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r'(\sstyle=")([^"]*)(")', lambda a: a.group(1) + _ink_decls(a.group(2), inline=True) + a.group(3), parts[i])
    return "".join(parts)

H1_RE = re.compile(r"(<h1\b[^>]*>)(.*?)(</h1>)", re.S)
def h1_unwrap(html):
    """Undo h1_segments (each wrapper closes right before a <br> or the </h1>)."""
    m = H1_RE.search(html)
    if not m or '<span class="h1s' not in m.group(2):
        return html
    inner = re.sub(r'<span class="h1s(?: kp)?">', "", m.group(2))
    inner = re.sub(r"</span>(<br\s*/?>)", r"\1", inner)
    inner = re.sub(r"</span>$", "", inner)
    inner = re.sub(r"<wbr\s*/?>", "", inner)
    return html[:m.start(2)] + inner + html[m.end(2):]

H1_LINE = 18          # display units that fit one headline line on a 360px phone (9 Chinese characters)
# Phrase boundaries marked by hand for the busiest pages whose title has no punctuation to
# break at: (text as written, same text with <wbr> where a line may break). Applied at build,
# so a regenerated page keeps its hint.
H1_WBR = {
    "gept-elementary-guide": [("</em>準備完整指南", "</em><wbr>準備完整指南")],
    "english-alphabet-guide": [("26 個字母大小寫一次學會", "26 個字母大小寫<wbr>一次學會")],
    "cool-english-guide": [("教育部免費英語平台怎麼用", "教育部免費<wbr>英語平台<wbr>怎麼用")],
    "phonics-rules-chart": [("</em>規則總表＋口訣表", "</em>規則<wbr>總表＋口訣表"), ("從字母音到長母音的完整整理", "從字母音到長母音的<wbr>完整整理")],
    "irregular-verbs-list": [("</em>完整列表", "</em><wbr>完整列表"), ("分類記憶法與常錯排行", "分類記憶法與<wbr>常錯排行")],
    "moe-2000-words-guide": [("完整字表線上查・下載", "完整字表<wbr>線上查・下載")],   # 「完整字表線｜上查」 split
    "english-tenses-chart": [("12 時態用法與最常錯的地方", "12 時態用法與<wbr>最常錯的地方")],
    "graded-readers-guide": [("主要系列比較與使用方法", "主要系列比較<wbr>與使用方法")],
    "cambridge-exam-registration-taiwan": [("考場、流程與費用須知（2026）", "考場、流程與費用<wbr>須知（2026）")],
    "ket-prep-guide": [("（A2 Key for Schools）準備完整指南", "（A2 Key for Schools）<wbr>準備完整指南")],
    "english-dates-guide": [("11 號、13 日、", "11&nbsp;號、13&nbsp;日、")],      # keep the number with its counter
    "gept": [(" 頁練習全部免費", "&nbsp;頁練習<wbr>全部免費"),                       # 「39｜頁」 and 「免｜費」 split
             ("&nbsp;頁練習全部免費", "&nbsp;頁練習<wbr>全部免費")],                 # (the page keeps the &nbsp; once written)
    "jobs-english": [("108 種工作的英文說法與", "108&nbsp;種工作的<wbr>英文說法<wbr>與"),       # as generated
                     ("108&nbsp;種工作的英文說法與", "108&nbsp;種工作的<wbr>英文說法<wbr>與")],  # after a build
    "linguaskill-guide": [("成績對照與報名指南", "成績對照與<wbr>報名指南")],
    "chinese-name-to-english": [("護照英文名字線上查", "護照英文名字<wbr>線上查")],   # 「線｜上查」 split (12-01)
    "how-to-choose-banqiao-english-cram-school": [("美籍教師直說<em>", "美籍教師直說<wbr><em>")],   # 「直說你｜不敢問」 split
}
for _n in range(1, 8):                                                     # 「閱讀與英｜語運用」 split a word
    H1_WBR[f"fce-ruoe-practice-part{_n}"] = [("FCE 閱讀與英語運用 Part", "FCE 閱讀與<wbr>英語運用 Part")]
for _lv in ("starters", "movers", "flyers", "ket", "pet", "fce"):          # 「X 題庫：免費線上模擬試題 N 頁」
    H1_WBR[_lv + "-practice-tests"] = [("免費線上模擬試題", "免費線上<wbr>模擬試題")]
def _phrase_safe(part):
    """True when the part can be told to break only at punctuation and spaces (.kp) without
    leaving a line of under four characters or a phrase too long for one line. Chinese has
    no spaces, so a browser otherwise balances by cutting through a word (通｜過標準)."""
    if "<wbr" in part:
        return True                      # the author marked the phrase boundaries by hand
    text = re.sub(r"[ \t\r\n]+", " ", _unescape(re.sub(r"<[^>]+>", "", part))).strip()   # a no-break space stays inside its piece
    pieces = [x for x in re.findall(r"[^ 、，：？！・]+[、，：？！・]*|[、，：？！・]+", text) if x]
    gaps = [m.group(0) for m in re.finditer(r" +", text)]
    if len(pieces) < 2 or any(snippet_width(x) > H1_LINE for x in pieces):
        return False
    if snippet_width(text) <= H1_LINE:
        return False                     # one line anyway
    lines, cur = [], 0
    for i, x in enumerate(pieces):
        wx = snippet_width(x)
        sp = 1 if (i and text[text.find(x) - 1:text.find(x)] == " ") else 0
        if cur and cur + sp + wx > H1_LINE:
            lines.append(cur); cur = wx
        else:
            cur += sp + wx
    lines.append(cur)
    return min(lines) >= 8

# A two-line headline is "<span>A</span><br><span>B</span>": when Google shows the H1 instead of the
# title it reads "AB" as one run-on string (seen live: 「生日快樂英文20 句祝福＋卡片寫法」). Line A gets a
# full-width colon when it is a complete phrase, otherwise a plain space (invisible at the line end).
# Not the homepage (owner rule); the CTR-test pages wait until their 11-05 readout is done.
H1_SEP_SKIP = {""}
H1_FROZEN = {"happy-birthday-english", "english-names-boys", "english-names-girls", "english-alphabet-guide",
             "kk-phonetic-chart", "animals-english-vocabulary", "ordinal-numbers-english", "days-of-week-english",
             "months-english", "english-dates-guide", "english-numbers-guide", "cool-english-guide"}
H1_FROZEN_UNTIL = datetime.date(2026, 11, 6)
_H1_END = set("：:？?！!、，,。；;）)」』　 ")
_H1_START = set("：:？?！!、，,。；;＋+—–-・｜|（(「『")
_H1_GLUE = set("的才就也還卻但而與和及在把被對")          # line B continues line A's sentence

def h1_separator(a, b):
    ta = _unescape(re.sub(r"<[^>]+>", "", a)).rstrip("\n\t")
    tb = _unescape(re.sub(r"<[^>]+>", "", b)).strip()
    if not ta.strip() or not tb or ta[-1] in _H1_END or tb[0] in _H1_START:
        return a                                   # already separated (or nothing to separate)
    whole = ta.strip()
    if "：" in whole or ":" in whole or whole[-1] in _H1_GLUE or tb[0] in _H1_GLUE:
        return a.rstrip() + " "
    return a.rstrip() + "："


def h1_segments(html, page=""):
    """A title written as two lines (<br>) is not balanced by the browser, so a phone left
    one or two characters alone on a line on 48 pages. Each part gets its own inline-block
    (.h1s), which the browser does balance; parts that divide cleanly at punctuation also get
    .kp (break at phrase boundaries only)."""
    m = H1_RE.search(html)
    if not m:
        return html
    body = m.group(2)
    for old, new in H1_WBR.get(page, []):
        body = body.replace(old, new)
    parts = re.split(r"<br\s*/?>", body)
    if any(len(re.findall(r"<(?!/|br\b|wbr\b)[a-zA-Z][^>]*>", p)) != len(re.findall(r"</[a-zA-Z0-9]+>", p)) for p in parts):
        return html          # a tag runs across the break: leave it alone
    if len(parts) < 2 and not _phrase_safe(parts[0]):
        return html[:m.start(2)] + body + html[m.end(2):]     # one part: the browser balances it natively
    if len(parts) == 2 and page not in H1_SEP_SKIP and not (page in H1_FROZEN and tw_today() < H1_FROZEN_UNTIL):
        parts[0] = h1_separator(parts[0], parts[1])
    inner = "<br>".join(f'<span class="h1s{" kp" if _phrase_safe(p) else ""}">{p}</span>' for p in parts)
    return html[:m.start(2)] + inner + html[m.end(2):]

def h1_text(h1):
    """Text of an <h1>: a <br> is a space, an inline <em> is not (get_text(" ") turned
    「<em>真正的</em>」 into 「 真正的 」). No space after full-width punctuation: a line that
    ends in ？ or ： needs none (「怎麼說？ 祝福語」 read as a typo in 11 headlines)."""
    for br in h1.find_all("br"):
        br.replace_with(" ")
    t = re.sub(r"\s+", " ", h1.get_text()).strip()
    return re.sub(r"([？！：，、。；）」])\s+", r"\1", t)

def faq_ld(soup):
    faqs = []
    for item in soup.select(".faq-item"):
        q, a = item.select_one(".faq-q"), item.select_one(".faq-a")
        if not (q and a):
            continue
        for pm in q.select(".pm"):
            pm.extract()
        qt = q.get_text(strip=True)
        at = a.get_text(" ", strip=True)
        if qt and at:
            faqs.append({"@type": "Question", "name": qt,
                         "acceptedAnswer": {"@type": "Answer", "text": at}})
    if faqs:
        return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faqs}
    return None

def breadcrumb_ld(soup, page_url):
    crumb = soup.select_one(".breadcrumb")
    if not crumb:
        return None
    parts, i = [], 1
    for a in crumb.select("a"):
        parts.append({"@type": "ListItem", "position": i,
                      "name": a.get_text(strip=True),
                      "item": urljoin(page_url, a.get("href", ""))})
        i += 1
    h1 = soup.select_one("h1")
    name = h1_text(h1) if h1 else (soup.title.get_text(strip=True) if soup.title else "")
    parts.append({"@type": "ListItem", "position": i, "name": name})
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": parts}

def strip_block(html, start, end):
    return re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", "", html, flags=re.S)

# Publisher node for generated pages (practice/grammar/vocab): the question-bank builders
# emit no JSON-LD, so those pages carried only the injected BreadcrumbList and lost the
# entity/E-E-A-T association every hand-written page has. Injected only when the page does
# not already define the canonical #organization node itself. Deliberately compact — and
# deliberately WITHOUT aggregateRating, which stays on the hand-written pages only.
ORG_LD = {"@context": "https://schema.org",
          "@type": ["EducationalOrganization", "LocalBusiness"],
          "@id": ORIGIN + "/#organization",
          "name": "埃森美語 American English",
          "alternateName": ["埃森美語", "American English 埃森美語", "American English"],
          "url": ORIGIN,
          "logo": ORIGIN + LOGO,
          "telephone": "+886-928-067-772",
          "address": {"@type": "PostalAddress", "streetAddress": "中正路89巷4號1樓",
                      "addressLocality": "板橋區", "addressRegion": "新北市",
                      "postalCode": "220", "addressCountry": "TW"}}

# ---------------------------------------------------------------------------
# Heading anchors + an in-page table of contents (2026-10-07). The competitors that beat
# AE's reference pages on CTR at the same position all show "jump to" links under their
# result: Google builds those from headings that carry an id. None of AE's 1,476 H2s had
# one. anchor_headings() gives every H2/H3 inside <main> a stable id made from its own
# words; add_toc() lists the page's H2s as pill links above the first content block. Both
# are rebuilt on every run; the TOC is an injected block (see _INJECTED) and ids are not in
# SIG_ATTRS, so neither moves a page's lastmod.
TOC_START, TOC_END = "<!-- AE:TOC -->", "<!-- /AE:TOC -->"

def _heading_slug(text, used):
    t = re.sub(r"[\s　]+", "-", re.sub(r"[^\w一-鿿\s]", "", _unescape(text)).strip())[:40].strip("-") or "sec"
    s, n = t, 2
    while s in used:
        s, n = f"{t}-{n}", n + 1
    used.add(s)
    return s

def anchor_headings(html):
    """Give every <h2>/<h3> inside <main> an id from its own words; existing ids are kept."""
    m = re.search(r"<main\b.*?</main>", html, re.S)
    if not m:
        return html
    used = set(re.findall(r'\bid="([^"]+)"', html))
    def fix(mm):
        tag, attrs, inner = mm.group(1), mm.group(2), mm.group(3)
        if re.search(r"\bid=", attrs):
            return mm.group(0)
        text = re.sub(r"<[^>]+>", "", inner)
        return f'<{tag} id="{_heading_slug(text, used)}"{attrs}>{inner}</{tag}>'
    body = re.sub(r"<(h[23])\b([^>]*)>(.*?)</\1>", fix, m.group(0), flags=re.S)
    return html[:m.start()] + body + html[m.end():]

def toc_entries(html):
    """The H2s a reader would jump to: everything up to and including the FAQ heading, never
    the closing sales / route sections. Fewer than five is not worth the space."""
    m = re.search(r"<main\b.*?</main>", html, re.S)
    if not m:
        return []
    main = m.group(0)
    for a, b in _INJECTED + [("<!-- AE:KKLOOKUP start -->", "<!-- AE:KKLOOKUP end -->")]:   # nor is the lookup tool above the list
        main = re.sub(re.escape(a) + r".*?" + re.escape(b), "", main, flags=re.S)
    out = []
    for mm in re.finditer(r"<h2\b([^>]*)>(.*?)</h2>", main, re.S):
        attrs, inner = mm.group(1), mm.group(2)
        idm = re.search(r'\bid="([^"]+)"', attrs)
        # a tag boundary (<em>, <wbr>, <span>) becomes a space only between a Latin/digit run
        # and a Chinese character ("祝福<em>10 句" → "祝福 10 句"), never inside Chinese text
        t = re.sub(r"<br\s*/?>", " ", inner)
        t = re.sub(r"<[^>]+>", "\0", t)
        def _edge(mm):
            a, b = mm.group(1), mm.group(2)
            cjk = lambda c: "一" <= c <= "鿿"
            return a + (" " if (cjk(a) != cjk(b) and (a.isalnum() and b.isalnum())) else "") + b
        t = re.sub(r"(.)\0+(.)", _edge, t).replace("\0", "")
        text = re.sub(r"\s+", " ", t).strip()
        before = main[:mm.start()]
        sec = before.rfind("<section")
        sec_tag = main[sec:sec + 160] if sec >= 0 else ""
        if "region-cta" in sec_tag or "bg-blue" in sec_tag or "cta-box" in before[-400:]:
            break
        if idm:
            out.append((idm.group(1), text))
        if "常見問題" in text:
            break
    return out if len(out) >= 5 else []

def _first_wrap_after_hero(html):
    """Index just inside the first <div class="wrap"> after the page hero, or -1. A pack-offer card
    placed directly under the hero (exams/, gept/, the GEPT hubs) is a sales block owned by another
    tool: the contents list and the GEPT box go after it, never inside it."""
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    if not hero:
        return -1
    start = hero.end()
    po = html.find("<!-- AE:PACKOFFER -->", start)
    if po != -1 and not html[start:po].strip():
        end = html.find("<!-- /AE:PACKOFFER -->", po)
        if end != -1:
            start = end + len("<!-- /AE:PACKOFFER -->")
    # the KK / pronunciation lookup tool (tools/kk_lookup.py) sits right under the hero on purpose:
    # the tool is what those searchers came for, so the contents list goes after it
    kl = html.find("<!-- AE:KKLOOKUP start -->", start)
    if kl != -1 and not html[start:kl].strip():
        end = html.find("<!-- AE:KKLOOKUP end -->", kl)
        if end != -1:
            start = end + len("<!-- AE:KKLOOKUP end -->")
    wrap = re.search(r'<div class="wrap">', html[start:])
    return start + wrap.end() if wrap else -1

def add_toc(html):
    """Insert (or refresh) the TOC as the first child of the first .wrap after the page hero."""
    html = re.sub(r"\n?" + re.escape(TOC_START) + r".*?" + re.escape(TOC_END) + r"\n?", "", html, flags=re.S)
    ents = toc_entries(html)
    if not ents:
        return html
    at = _first_wrap_after_hero(html)
    if at == -1:
        return html
    links = "".join(f'<a href="#{i}">{_escape(_unescape(t))}</a>' for i, t in ents)
    block = (f'\n{TOC_START}<nav class="pg-toc" aria-label="本頁內容"><span class="lbl">本頁內容</span>'
             f'{links}</nav>{TOC_END}\n')
    return html[:at] + block + html[at:]


# ---------------------------------------------------------------------------
# Seasonal strip (2026-10-11). The festival pages earn their traffic in the weeks before the
# day (Mid-Autumn: 110k impressions in one month), but the busiest reference pages did not link
# to them. In each window below, the pages in SEASON_PAGES carry one strip pointing at the
# coming festival, placed after their main table. The build writes the current window's strip AND
# the next five (about a year ahead), each tagged with its dates; a tiny script shows only the one whose window contains
# today in Taiwan time. So the strip changes on the right day even when nobody builds (CI only runs
# this script for the school-calendar page) and never announces a festival that has passed. Without JavaScript the strip that was
# current at build time shows. An injected block: it never moves lastmod.
SEASON_START, SEASON_END = "<!-- AE:SEASON -->", "<!-- /AE:SEASON -->"
# shows only the strip whose window contains today's Taiwan date (UTC+8)
SEASON_JS = ('<script>(function(){var d=new Date(Date.now()+288e5).toISOString().slice(0,10);'
             'document.querySelectorAll(".season-strip[data-from]").forEach(function(a){'
             'a.parentNode.style.display=(a.dataset.from<=d&&d<=a.dataset.to)?"":"none";});})();</script>')
SEASONS = [   # (first day, last day, page, icon, headline, line) — Taiwan dates, festival dates checked
    ("2026-10-01", "2026-10-31", "halloween-english", "🎃", "萬聖節（10/31）快到了", "萬聖節英文怎麼說？祝福語、單字、課堂遊戲一次學會"),
    ("2026-11-01", "2026-12-25", "christmas-english", "🎄", "聖誕節（12/25）快到了", "聖誕快樂英文祝福 100 句、卡片範例、50 個單字"),
    ("2026-12-26", "2027-01-01", "new-year-english", "🎆", "新年（1/1）快到了", "新年快樂英文祝福語、單字與 email 範本"),
    ("2027-01-02", "2027-02-06", "new-year-english", "🧧", "農曆新年（2/6）快到了", "新年快樂英文、紅包與年夜飯的英文說法"),
    ("2027-02-07", "2027-02-14", "valentines-day-english", "💌", "情人節（2/14）快到了", "給朋友、家人的英文祝福與卡片寫法"),
    # 3k plan D6: the strip was empty from 02-15 to 08-19. School starts mid-February (開學) and the
    # junior-high 會考 falls in mid-May; no exam date is printed here until cap.rcpet.edu.tw publishes it.
    ("2027-02-15", "2027-02-28", "english-self-introduction-kids", "🎒", "開學了", "開學第一堂英文課：孩子的英文自我介紹這樣說"),
    ("2027-04-20", "2027-05-16", "cap-english-guide", "✏️", "會考快到了", "會考英語科考什麼？聽力、閱讀與計分一次看"),
    ("2027-08-20", "2027-09-15", "mid-autumn-festival-english", "🥮", "中秋節（9/15）快到了", "中秋節快樂英文怎麼說？祝福語與單字"),
    ("2027-10-01", "2027-10-31", "halloween-english", "🎃", "萬聖節（10/31）快到了", "萬聖節英文怎麼說？祝福語、單字、課堂遊戲一次學會"),
]
# The reference pages that land the most visitors (GA4 + GSC, 28 days to 2026-10-10)
SEASON_PAGES = {"mid-autumn-festival-english", "kk-phonetic-chart", "phonics-rules-chart", "english-names-boys",
                "english-names-girls", "moe-1200-words-guide", "months-english", "days-of-week-english",
                "happy-birthday-english", "irregular-verbs-list", "english-tenses-chart", "cool-english-guide",
                "english-alphabet-guide", "ordinal-numbers-english", "english-dates-guide", "english-numbers-guide",
                "kk-phonetics-vs-phonics", "animals-english-vocabulary", "english-symbol-names", "thank-you-english",
                # the topic-vocabulary pages (2026-10-13 plan, N2): they send festival readers too
                "colors-english-vocabulary", "body-parts-english", "food-english", "weather-english",
                "time-english", "jobs-english", "countries-english",
                # 2026-11-11: the pages that became top landers since October (GSC 30 days to 11-09),
                # plus the wishes / card pages whose readers want the festival page next
                "english-alphabet-worksheet", "junior-high-english-grammar", "english-cursive",
                "english-worksheet-maker", "moe-2000-words-guide", "english-wishes", "english-card-writing",
                "chinese-name-to-english", "english-name-generator", "english-address"}


# ---------------------------------------------------------------------------
# GEPT dates box (2026-10-11). GEPT is the site's biggest topic and its searches spike around
# results days and registration windows, but no page said when they are. Sources: 2026 dates from
# LTTC's 2026 網路報名須知 (verified item by item 2026-09-30, ~/Downloads/AE-gept-research/
# 01-official-truth-set.md §5.2 and 08-gept-kids.md); 2027 first sittings from LTTC's
# GEPTschedule.pdf (2027 sheet, modified 2026-09-10); the full 2027 year from LTTC's GEPT_2027_schedule.pdf
# (gept.org.tw/GEPT1/doc/, created 2026-10-02). Rows past their last day are dropped at
# build time and hidden by the inline script between builds. Injected block: never moves lastmod.
GEPTD_START, GEPTD_END = "<!-- AE:GEPTDATES -->", "<!-- /AE:GEPTDATES -->"
GEPT_DATES = [   # (last day shown, levels, kind, date label, text) — kind reg = a registration window
    ("2026-10-21", "i hi", "notice", "10/21（三）", "中級、中高級 10/31 場考試通知寄出"),
    ("2026-10-28", "e", "results", "10/28（三）", "初級說寫（9/12–13 場）成績公布"),
    ("2026-10-31", "i hi", "test", "10/31（六）", "中級聽讀、中高級聽讀＋一日考"),
    ("2026-11-07", "e", "test", "11/7（六）", "初級聽讀測驗（考試通知 10/28 寄出）"),
    ("2026-11-15", "i", "test", "11/14–15（六、日）", "中級說寫測驗"),
    ("2026-11-16", "hi", "results", "11/16（一）", "中高級聽讀（10/31 場）成績公布"),
    ("2026-11-18", "e i", "results", "11/18（三）", "初級聽讀（11/7 場）、中級聽讀（10/31 場）成績公布"),
    ("2026-11-22", "kids", "test", "11/22（日）", "小學英檢（臺北、桃園、臺中、臺南、高雄；報名已截止）"),
    ("2026-12-18", "hi", "results", "12/18（五）", "中高級一日考（10/31 場）成績公布"),
    ("2026-12-19", "hi", "test", "12/19（六）", "中高級說寫測驗"),
    ("2026-12-19", "kids", "test", "12/19（六）", "小學英檢花蓮場"),
    ("2026-12-24", "i", "results", "12/24（四）", "中級說寫（11/14–15 場）成績公布"),
    ("2026-12-31", "kids", "results", "12/31（四）", "小學英檢（11/22 場）成績公布"),
    ("2027-01-09", "e", "test", "2027/1/9（六）", "初級聽讀測驗"),
    ("2027-01-15", "kids", "results", "2027/1/15（五）", "小學英檢花蓮場（12/19）成績公布"),
    ("2027-01-30", "i", "test", "2027/1/30（六）", "中級聽讀＋一日考"),
    ("2027-02-03", "hi", "results", "2027/2/3（三）", "中高級說寫（12/19 場）成績公布"),
    ("2026-10-27", "kids", "reg", "報名至 10/27（二）", "小學英檢 12/19 花蓮場"),
    ("2026-11-16", "hi", "reg", "10/19–11/16", "中高級說寫（12/19 考）"),
    ("2026-11-26", "e", "reg", "報名至 11/26（四）下午 5 點", "2027/1/9 初級聽讀"),          # LTTC extended (gepttestdate.aspx, read 2026-11-22)
    ("2026-11-30", "i", "reg", "報名至 11/30（一）下午 5 點", "2027/1/30 中級聽讀"),
    ("2026-11-23", "i", "reg", "報名至 11/23（一）下午 5 點", "2027/1/30 中級一日考"),
    ("2026-12-30", "e", "notice", "12/30（三）", "初級 1/9 場考試通知寄出（email）"),
    ("2027-01-20", "i", "notice", "2027/1/20（三）", "中級 1/30 場考試通知寄出（email）"),
    # 2027 (LTTC GEPT_2027_schedule.pdf, created 2026-10-02; transcribed 2026-10-13, weekdays computed)
    ("2027-01-21", "e", "results", "2027/1/21（四）", "初級聽讀（1/9 場）成績公布"),
    ("2027-01-21", "e", "reg", "2027/1/4–1/21", "初級說寫（3/20–21 考）"),
    ("2027-03-21", "e", "test", "2027/3/20–21（六、日）", "初級說寫測驗"),
    ("2027-04-29", "e", "reg", "2027/3/15–4/29", "初級聽讀（6/13 考）"),
    ("2027-04-29", "e", "results", "2027/4/29（四）", "初級說寫（3/20–21 場）成績公布"),
    ("2027-06-13", "e", "test", "2027/6/13（日）", "初級聽讀測驗"),
    ("2027-07-19", "e", "reg", "2027/6/15–7/19", "初級說寫（9/11–12 考）"),
    ("2027-06-30", "e", "results", "2027/6/30（三）", "初級聽讀（6/13 場）成績公布"),
    ("2027-09-01", "e", "reg", "2027/7/5–9/1", "初級聽讀（10/30 考）"),
    ("2027-09-12", "e", "test", "2027/9/11–12（六、日）", "初級說寫測驗"),
    ("2027-10-29", "e", "results", "2027/10/29（五）", "初級說寫（9/11–12 場）成績公布"),
    ("2027-10-30", "e", "test", "2027/10/30（六）", "初級聽讀測驗"),
    ("2027-11-19", "e", "results", "2027/11/19（五）", "初級聽讀（10/30 場）成績公布"),
    ("2027-03-05", "i", "reg", "2027/1/29–3/5", "中級說寫（4/17–18 考）"),
    ("2027-03-12", "i", "reg", "2027/2/1–3/12", "中級聽讀（5/8 考）"),
    ("2027-02-26", "i", "results", "2027/2/26（五）", "中級聽讀（1/30 場）成績公布"),
    ("2027-03-05", "i", "results", "2027/3/5（五）", "中級一日考（1/30 場）成績公布"),
    ("2027-04-18", "i", "test", "2027/4/17–18（六、日）", "中級說寫測驗"),
    ("2027-05-28", "i", "reg", "2027/4/26–5/28", "中級說寫（7/17 考）"),
    ("2027-05-08", "i", "test", "2027/5/8（六）", "中級聽讀測驗"),
    ("2027-06-14", "i", "reg", "2027/5/10–6/14", "中級聽讀（8/14 考）"),
    ("2027-05-25", "i", "results", "2027/5/25（二）", "中級聽讀（5/8 場）成績公布"),
    ("2027-05-28", "i", "results", "2027/5/28（五）", "中級說寫（4/17–18 場）成績公布"),
    ("2027-07-17", "i", "test", "2027/7/17（六）", "中級說寫測驗"),
    ("2027-09-14", "i", "reg", "2027/7/26–9/14", "中級聽讀（11/6 考）"),
    ("2027-08-14", "i", "test", "2027/8/14（六）", "中級聽讀測驗"),
    ("2027-09-20", "i", "reg", "2027/8/16–9/20", "中級說寫（11/13–14 考）"),
    ("2027-08-24", "i", "results", "2027/8/24（二）", "中級說寫（7/17 場）成績公布"),
    ("2027-09-03", "i", "results", "2027/9/3（五）", "中級聽讀（8/14 場）成績公布"),
    ("2027-11-06", "i", "test", "2027/11/6（六）", "中級聽讀測驗"),
    ("2027-11-14", "i", "test", "2027/11/13–14（六、日）", "中級說寫測驗"),
    ("2027-11-26", "i", "results", "2027/11/26（五）", "中級聽讀（11/6 場）成績公布"),
    ("2027-12-23", "i", "results", "2027/12/23（四）", "中級說寫（11/13–14 場）成績公布"),
    ("2027-03-29", "hi", "reg", "2027/2/22–3/29", "中高級聽讀＋一日考（5/22 考）"),
    ("2027-05-22", "hi", "test", "2027/5/22（六）", "中高級聽讀＋一日考"),
    ("2027-06-23", "hi", "reg", "2027/5/31–6/23", "中高級說寫（7/31 考）"),
    ("2027-07-26", "hi", "reg", "2027/6/1–7/26", "中高級聽讀（9/25 考）"),
    ("2027-06-11", "hi", "results", "2027/6/11（五）", "中高級聽讀（5/22 場）成績公布"),
    ("2027-08-09", "hi", "reg", "2027/6/21–8/9", "中高級說寫（9/25 考）"),
    ("2027-06-23", "hi", "results", "2027/6/23（三）", "中高級一日考（5/22 場）成績公布"),
    ("2027-07-31", "hi", "test", "2027/7/31（六）", "中高級說寫測驗"),
    ("2027-09-01", "hi", "results", "2027/9/1（三）", "中高級說寫（7/31 場）成績公布"),
    ("2027-09-25", "hi", "test", "2027/9/25（六）", "中高級聽讀、說寫測驗"),
    ("2027-11-11", "hi", "reg", "2027/10/12–11/11", "中高級說寫（12/18 考）"),
    ("2027-10-22", "hi", "results", "2027/10/22（五）", "中高級聽讀（9/25 場）成績公布"),
    ("2027-11-05", "hi", "results", "2027/11/5（五）", "中高級說寫（9/25 場）成績公布"),
    ("2027-12-18", "hi", "test", "2027/12/18（六）", "中高級說寫測驗"),
    ("2028-01-18", "hi", "results", "2028/1/18（二）", "中高級說寫（12/18 場）成績公布"),
]
GEPT_LEVEL = [("gept-kids", "kids"), ("gept-elementary", "e"), ("gept-intermediate", "i"), ("gept-high-intermediate", "hi")]
GEPT_PREP = [("e", "/gept-elementary-exam-prep/", "初級"), ("i", "/gept-intermediate-exam-prep/", "中級"),
             ("hi", "/gept-high-intermediate-speaking-writing/", "中高級複試")]
GEPT_HUBS = {"gept", "gept-practice-tests"}
GEPT_DATE_PAGES = GEPT_HUBS | {"gept-results-lookup", "gept-kids-guide", "gept-kids-practice", "gept-elementary-guide",
    "gept-elementary-practice", "gept-elementary-speaking-writing", "gept-elementary-vocabulary",
    "gept-intermediate-guide", "gept-intermediate-practice", "gept-high-intermediate-practice",
    "english-exam-dates-guide",
    "gept-elementary-exam-prep", "gept-intermediate-exam-prep", "gept-high-intermediate-speaking-writing"}      # 11-22 exam-prep pages; it promised an annual schedule and listed no dates (2026-10-13 plan, H19)
GEPT_SRC = "https://www.gept.org.tw/GEPT1/gepttestdate.aspx"
# removes rows (then an emptied column, then an emptied box) whose last day has passed in Taiwan time
GEPT_JS = ('<script>(function(){var n=new Date();document.querySelectorAll(".gept-dates [data-gd-end]").forEach(function(r){'
           'if(new Date(r.getAttribute("data-gd-end")+"T23:59:59+08:00")<n)r.remove();});'
           'document.querySelectorAll(".gept-dates ul").forEach(function(u){if(!u.children.length)u.parentNode.remove();});'
           'document.querySelectorAll(".gept-dates").forEach(function(b){if(!b.querySelector("li"))b.remove();});})();</script>')


def gept_dates(html, rel, today=None):
    """The next GEPT tests, results days and registration windows, under the contents strip of the GEPT hubs."""
    html = re.sub(r"\n?" + re.escape(GEPTD_START) + r".*?" + re.escape(GEPTD_END) + r"\n?", "", html, flags=re.S)
    slug = os.path.dirname(rel)
    if slug not in GEPT_DATE_PAGES:
        return html
    lv = next((v for p, v in GEPT_LEVEL if slug.startswith(p)), None)
    day = (today or tw_today()).isoformat()
    rows = [r for r in GEPT_DATES if r[0] >= day and (lv is None or lv in r[1].split())]
    if slug == "gept-results-lookup":
        cols = [("", [r for r in rows if r[2] == "results"])]
    else:
        reg = sorted((r for r in rows if r[2] == "reg"), key=lambda r: r[0])
        ev = [r for r in rows if r[2] != "reg" and (lv or r[2] != "notice")]
        cols = [("考試・成績", sorted(ev, key=lambda r: r[0])), ("報名時間", reg)]
    cols = [(h, rs) for h, rs in cols if rs]
    if not cols:
        return html
    body = "".join(
        "<div>" + (f'<div class="gd-sub">{h}</div>' if h else "") + "<ul>"
        + "".join(f'<li data-gd-end="{r[0]}"><b>{r[3]}</b>{r[4]}</li>' for r in rs) + "</ul></div>"
        for h, rs in cols)
    more = "" if slug == "gept-results-lookup" else ' · <a href="/gept-results-lookup/">成績怎麼查</a>'
    # 11-28: the three exam-prep pages (11-22) had one inbound link each (the /gept/ hub) and Google had not
    # crawled them in 6 days ("Discovered - currently not indexed"). The dates box sits on the 16 busiest GEPT
    # pages, so it now points at the prep page for the page's level (all three on the hubs and mixed pages).
    prep = [(k, u, t) for k, u, t in GEPT_PREP if (lv is None or lv == k) and u.strip("/") != slug]
    if lv != "kids" and prep:
        more += " · 考前準備：" + "、".join(f'<a href="{u}">{t}</a>' for _, u, t in prep)
    title = ("全民英檢成績公布日" if slug == "gept-results-lookup" else
             "小學英檢近期日程" if lv == "kids" else "全民英檢近期日程")
    # every upcoming row is rendered; the stylesheet shows the first 4 (6 on the results page), so
    # when the script drops a passed row the next one slides up, even weeks after the last build
    block = (f'\n{GEPTD_START}<aside class="gept-dates{" gd-res" if slug == "gept-results-lookup" else ""}" aria-label="{title}"><div class="gd-h">📅 {title}</div>'
             f'<div class="gd-cols">{body}</div><p class="gd-src">日期以 <a href="{GEPT_SRC}" target="_blank" rel="noopener">LTTC 官方測驗日程</a>為準{more}</p>'
             f'{GEPT_JS}</aside>{GEPTD_END}\n')
    at = html.find(TOC_END)
    if at >= 0:
        at += len(TOC_END)
    else:
        at = _first_wrap_after_hero(html)
        if at == -1:
            return html
    return html[:at] + block + html[at:]


# ---------------------------------------------------------------------------
# Free level-assessment card (2026-10-11) on the 5 biggest Google landing pages. They bring a
# third of the site's visits but convert 0.2-0.6% to a LINE tap (the home page: 18.6%); on them the
# floating button took nearly every positioned tap and the text line under the PDF box got 1 in 28
# days, so this is a real button where the reader has just got what they came for: after the main
# table, or after the PDF box where the first table is the whole page (1200 words: a 63,000 px list)
# or starts 7,600 px down (phonics). Wording rule: the trial CLASS is paid and 免費試聽 is never
# written; the standalone level assessment IS free (Chris, 2026-06-29). Measured in GA4 as line_tap
# with cta_position assess_card (app.js). Injected block: never moves lastmod.
ASSESS_START, ASSESS_END = "<!-- AE:ASSESS -->", "<!-- /AE:ASSESS -->"
# the founder's AI guide, mentioned quietly at the bottom of every footer: learning English
# also makes AI tools easier to use (typing needs no character picking; most AI is trained on English)
AINOTE_START, AINOTE_END = "<!-- AE:AINOTE -->", "<!-- /AE:AINOTE -->"
AINOTE_URL = "https://essenindustries.com/"
def ainote(html):
    html = re.sub(re.escape(AINOTE_START) + r".*?" + re.escape(AINOTE_END) + r"\n*", "", html, flags=re.S)
    i = html.find('<div class="foot-bottom">')
    if i == -1:
        return html
    block = (f'{AINOTE_START}<p class="foot-ai">英文好，用 AI 也更順手 · <a href="{AINOTE_URL}">essenindustries.com</a></p>{AINOTE_END}\n')
    return html[:i] + block + html[i:]
ASSESS_PAGES = {   # slug: (anchor, hook)
    "mid-autumn-festival-english": ("table", "祝福語學會了，孩子敢開口說嗎？"),
    "kk-phonetic-chart": ("table", "看得懂 KK 音標，不代表唸得準。"),
    "english-names-boys": ("table", "取好英文名字，下一步是讓孩子敢用英文介紹自己。"),
    "phonics-rules-chart": ("pdf", "孩子看到沒學過的字，能自己拼讀出來嗎？"),
    "moe-1200-words-guide": ("pdf", "1200 字，孩子真的會用的有幾個？"),
}

BOOKS_START, BOOKS_END = "<!-- AE:BOOKS -->", "<!-- /AE:BOOKS -->"
# The school's own books, offered where a reader has just taken a free list or is reading about
# that kind of book (Chris 2026-11-08: "the books link present on the 1200 words pages").
# slug: (where, kind, hook, line). where = "pdf" (after the PDF box and its assess card),
# "table" (after the first table) or "h2:<id>" (at the end of that H2's section).
BOOKS_PAGES = {
    "moe-1200-words-guide": ("pdf", "readers", "這 1,200 字，放進故事裡讀",
        "我們寫來教孩子自己讀英文的 36 本分級讀本，用到教育部字表 1,211 條裡的 1,199 條：每一級只加幾個新字、一再重複，"
        "孩子從第一本的 Look at Bobo! 一路讀到整段故事。每一本都可以邊聽邊讀，36 本都免費：第 1–3 級線上讀、第 4 級起加 LINE 索取。"),
    "moe-2000-words-guide": ("h2:2000-字和考試的真實關係", "grammar", "單字有了，句子要用對文法",
        "國一上到國三下每學期一本文法書：每個重點一頁規則與圖解，每單元一頁練習、一頁寫作應用，附測驗與解答。"
        "每個年級都有一頁免費試讀。"),
    "graded-readers-guide": ("h2:在台灣去哪裡取得分級讀物", "readers", "也可以從我們自己寫的這套開始",
        "Chris and Cora 是寫來教孩子自己讀英文的：12 級 36 本，場景是台灣的城市，字彙依教育部 1,200 字排序。每本 48 頁，左頁文字、右頁整頁插圖；"
        "PDF 加翻頁電子書，36 本都免費：第 1–3 級線上讀、第 4 級起加 LINE 索取。"),
    "english-picture-books-guide": ("h2:在台灣去哪裡找英文繪本", "readers", "想要孩子自己讀得懂的第一本",
        "Chris and Cora 是教孩子自己讀英文的分級讀本，第 1 級的 3 本只用 26 個教育部單字，每一頁一句、配一整頁插圖，適合從共讀過渡到自己讀。36 本都免費：第 1–3 級線上讀、第 4 級起加 LINE 索取。"),
    "sight-words-guide": ("h2:家長版每天-5-分鐘的高頻字練習", "readers", "高頻字認得了，放進故事裡讀",
        "Chris and Cora 是教孩子自己讀英文的分級讀本，第 1 級從 a、and、is、look、see 這些高頻字開始，每一頁一句、配一整頁插圖，"
        "一個字在書裡重複好幾次。36 本都免費：第 1–3 級線上讀、第 4 級起加 LINE 索取。"),
    "junior-high-english-grammar": ("pdf", "grammar", "總整理看完，想一個重點一個重點練？",
        "這份總整理的完整版：國一上到國三下每學期一本文法書，每個重點一頁規則、圖解和例句，每單元有練習和寫作應用，"
        "附複習測驗、期中期末測驗與解答。每個年級都有一頁免費試讀。"),
    # english-alphabet-worksheet and phonics-rules-chart had this card 11-10 → 11-15 (2 taps from 253 visitors, 0 from 212):
    # they now get the read-a-real-page challenge instead (NEXTLEVEL_PAGES)
}
BOOKS_KIND = {
    "readers": dict(href="/chris-and-cora-readers/", free="/chris-and-cora-readers/#read-book", free_t="免費開始第 1 級",
                    all_t="看全部 36 本", tag="教孩子自己讀英文的 12 級讀本", label="Chris and Cora 英語分級讀本",
                    covers=[("/assets/img/readers/covers/1a.webp", "This Is Bobo! 封面"),
                            ("/assets/img/readers/covers/6a.webp", "A Night at the Night Market 封面"),
                            ("/assets/img/readers/covers/11a.webp", "The Mountain Night 封面")], ch=454),
    "grammar": dict(href="/english-grammar-books/", free="/english-grammar-books/#free", free_t="免費試讀頁",
                    all_t="看文法書", tag="埃森美語原創文法書", label="英文文法書",
                    covers=[("/assets/img/grammar-books/covers/G7-1.webp", "國一上英文文法書封面"),
                            ("/assets/img/grammar-books/covers/G8-1.webp", "國二上英文文法書封面"),
                            ("/assets/img/grammar-books/covers/G9-1.webp", "國三上英文文法書封面")], ch=424),
}

PAYSAFE_START, PAYSAFE_END = "<!-- AE:PAYSAFE -->", "<!-- /AE:PAYSAFE -->"
PAYSAFE_SRC = os.path.join(SITE, "data", "pay_safe.html")

def pay_safe_block(html, rel):
    """Bottom of every page that sells something (11-15, Chris): who you are buying from, what the card page
    shows, LINE order by bank transfer. Written by tools/build_book_pages.py (data/pay_safe.html)."""
    html = re.sub(r"\n?" + re.escape(PAYSAFE_START) + r".*?" + re.escape(PAYSAFE_END) + r"\n?", "\n", html, flags=re.S)
    sells = "lemonsqueezy.com/checkout" in html or 'href="/pay/buy/' in html   # NewebPay checkout since 2026-12-04
    if not sells or "</main>" not in html or not os.path.exists(PAYSAFE_SRC):
        return html
    d = os.path.dirname(rel)
    kind = "readers" if d.startswith("chris-and-cora-readers") else "grammar" if d == "english-grammar-books" else "exam-pack"
    block = open(PAYSAFE_SRC, encoding="utf-8").read().replace("__KIND__", kind)
    i = html.rfind("</main>")
    return html[:i] + PAYSAFE_START + "\n" + block + PAYSAFE_END + "\n" + html[i:]

def books_card(html, rel):
    """A card for the school's own books (BOOKS_PAGES), after the free PDF box or in a chosen section."""
    html = re.sub(r"\n?" + re.escape(BOOKS_START) + r".*?" + re.escape(BOOKS_END) + r"\n?", "", html, flags=re.S)
    spec = BOOKS_PAGES.get(os.path.dirname(rel))
    if not spec:
        return html
    where, kind, hook, line = spec
    K = BOOKS_KIND[kind]
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    start = hero.end() if hero else 0
    if where.startswith("h2:"):          # at the end of that H2's section, inside its .wrap
        h = html.find(f'<h2 id="{where[3:]}"', start)
        sec = html.find("</section>", h) if h != -1 else -1
        at = html.rfind("</div>", h, sec) if sec != -1 else -1
        if at == -1:
            return html
    else:
        m = (re.compile(r"</table>(\s*</div>)?") if where == "table"
             else re.compile(r'<div class="magnet-box[^>]*>.*?</div>', re.S)).search(html, start)
        if not m:
            return html
        # after the PDF box's own AE:NEXT line and assess card, when the page has them right there
        at = re.compile(r"(?:\s*" + re.escape(NEXT_START) + r".*?" + re.escape(NEXT_END) + r")?"
                        r"(?:\s*" + re.escape(ASSESS_START) + r".*?" + re.escape(ASSESS_END) + r")?", re.S).match(html, m.end()).end()
    covers = "".join(f'<img src="{s}" alt="{_escape(alt)}" width="320" height="{K["ch"]}" loading="lazy" decoding="async">'
                     for s, alt in K["covers"])
    block = (f'\n{BOOKS_START}<aside class="bk-card" aria-label="{K["label"]}">'
             f'<a class="bk-covers" href="{K["href"]}" data-book="{kind}" data-book-item="covers" tabindex="-1" aria-hidden="true">{covers}</a>'
             f'<div class="bk-txt"><span class="bk-tag">{K["tag"]}</span><b>{hook}</b><span>{line}</span>'
             f'<span class="bk-btns"><a class="btn btn-primary" href="{K["free"]}" data-book="{kind}" data-book-item="free">{K["free_t"]}</a>'
             f'<a class="btn btn-outline" href="{K["href"]}" data-book="{kind}" data-book-item="page">{K["all_t"]}</a></span>'
             + (f'<a class="bk-more" href="/english-reading-comprehension/" data-book="readers" data-book-item="reading-tests" style="font-size:14px;font-weight:700">免費閱讀測驗 12 級（故事＋題目）→</a>' if kind == "readers" else "")
             + f'</div>'
             f'</aside>{BOOKS_END}\n')
    return html[:at] + block + html[at:]


NL_START, NL_END = "<!-- AE:NEXTLEVEL -->", "<!-- /AE:NEXTLEVEL -->"
NL_SRC = os.path.join(SITE, "data", "next_level.json")
NL_SPLIT = "<!--nl-split-->"      # between the challenge box and the three-levels box; never reaches the page
# The books as the next level after the sound pages (Chris 2026-11-15: "put the grammar and readers on the kk phonics
# pages … as a next level … something creative"). A plain card did not work there (BOOKS_PAGES note), so the reader
# gets four real pages of the free book to read aloud — printed in KK on the KK pages ("kk"), in English on the
# phonics pages ("read") — then the picture, the sentence and the recording; under it the three levels, with a grade
# picker that shows that grade's real grammar sample page. Grammar pages get the picker alone ("grammar").
# slug: (h2 id whose section it ends, mode, headline or None). Data: tools/build_next_level.py → data/next_level.json.
NEXTLEVEL_PAGES = {
    # 4th item "pdf" (11-18): the challenge box goes right under the free PDF box, the three levels stay in the section.
    # In the first two days 1 of 233 visitors started it at the end of the consonant section, 0 of 156 on the worksheet page.
    "kk-phonetic-chart": ("子音-24-個附有聲無聲配對", "kk", None, "pdf"),
    "english-pronunciation": ("三子音-24-個有聲與無聲的配對", "kk", None),
    "english-vowels-consonants": ("子音有哪些21-個字母成對記最快", "kk", None),
    "kk-phonetics-vs-phonics": ("KK音標自學", "kk", None),
    "phonics-rules-chart": ("自然發音學完拼得出來嗎", "read", None),
    "english-alphabet-worksheet": ("字母寫得穩了接下來讀什麼", "read", None, "pdf"),
    "irregular-verbs-list": ("動詞三態放進句子裡試試", "grammar", "三態背熟了，放進句子裡會用嗎？"),
    "english-tenses-chart": ("時態是用會的不是背會的", "grammar", "時態看懂了，下一步是一個一個練熟"),
    "be-verbs-guide": ("be動詞過關了下一關是時態", "grammar", "be 動詞過關了，下一個重點呢？"),
    "in-on-at-prepositions": ("規則懂了句子寫得出來嗎", "grammar", None),
    "english-comparatives-guide": ("四個經典錯誤", "grammar", None),
    "english-plural-nouns": ("規則背好了說話時想得起來嗎", "grammar", None),
    "english-conjunctions-guide": ("三個最常見的錯誤", "grammar", None),
}
NL_TXT = {
    "kk": dict(tag="音標會看了，試試這一關", h="用 KK 音標唸一本真的故事書",
               sub="下面 4 頁來自我們教孩子自己讀英文的分級讀本《This Is Bobo!》。先照音標把句子唸出來，再翻開看圖、聽一次，對一下自己唸得對不對。",
               flip="翻開看答案", grade="G7-1"),
    "read": dict(tag="會拼讀了，試試這一關", h="孩子讀得出這一頁嗎？",
                 sub="下面 4 頁來自我們教孩子自己讀英文的分級讀本《This Is Bobo!》。請孩子先自己把句子唸出來，再翻開看圖、聽一次，對一下唸得對不對。",
                 flip="翻開看圖", grade="G3"),
}
_NL = {}
def _nl_ver(name):
    if name not in _NL:
        _NL[name] = hashlib.md5(open(os.path.join(SITE, "assets", name), "rb").read()).hexdigest()[:8]
    return _NL[name]

def _nl_picker(D, grade):
    g0 = next(g for g in D["grades"] if g["code"] == grade)
    chips = "".join(f'<button type="button" class="nl-chip" data-code="{g["code"]}" data-img="{g["img"]}" '
                    f'aria-pressed="{"true" if g is g0 else "false"}">{g["zh"]}</button>' for g in D["grades"])
    return (f'<div class="nl-g"><div class="nl-chips" role="group" aria-label="選年級">{chips}</div>'
            f'<div class="nl-sample"><a href="/english-grammar-books/#free" data-book="grammar" data-book-item="sample-img" tabindex="-1" aria-hidden="true">'
            f'<img src="{g0["img"]}" alt="{g0["zh"]}英文文法書試讀頁" data-alt="{{g}}英文文法書試讀頁" width="400" height="566" loading="lazy" decoding="async"></a>'
            f'<div class="nl-sample-t"><strong><span class="nl-grade">{g0["zh"]}</span>的免費試讀頁</strong>'
            '<span class="nl-btns"><a class="btn btn-primary" href="/english-grammar-books/#free" data-book="grammar" data-book-item="free">看大圖・免費下載</a>'
            '<a class="btn btn-outline" href="/english-grammar-books/" data-book="grammar" data-book-item="page">看整套文法書</a></span></div></div></div>')

def next_level(html, rel):
    """The read-a-real-page challenge and the grammar grade picker (NEXTLEVEL_PAGES), at the end of a chosen section."""
    html = re.sub(r"\n?" + re.escape(NL_START) + r".*?" + re.escape(NL_END) + r"\n?", "", html, flags=re.S)
    spec = NEXTLEVEL_PAGES.get(os.path.dirname(rel))
    if not spec or not os.path.exists(NL_SRC):
        return html
    hid, mode, hook = spec[:3]
    try_at = spec[3] if len(spec) > 3 else None
    h = html.find(f'<h2 id="{hid}"')
    sec = html.find("</section>", h) if h != -1 else -1
    at = html.rfind("</div>", h, sec) if sec != -1 else -1
    if at == -1:
        return html
    D = json.load(open(NL_SRC, encoding="utf-8"))
    readers_btns = ('<span class="nl-btns"><a class="btn btn-primary" href="/chris-and-cora-readers/#read-book" data-book="readers" data-book-item="{0}free">免費開始第 1 級</a>'
                    '<a class="btn btn-outline" href="/chris-and-cora-readers/" data-book="readers" data-book-item="{0}page">看全部 36 本</a></span>')
    if mode == "grammar":
        body = ('<div class="nl-box nl-solo"><span class="nl-tag">埃森美語原創文法書</span>'
                f'<b class="nl-h">{hook or "孩子幾年級？看那一年的文法書長什麼樣"}</b>'
                '<p class="nl-sub">國小三年級到高三共 16 冊，每個重點一頁：規則、圖解、例句和練習。選孩子的年級，下面就是那一年的免費試讀頁。</p>'
                + _nl_picker(D, "G7-1") + '</div>')
    else:
        T = NL_TXT[mode]
        cards = ""
        for n, c in enumerate(D["cards"], 1):
            en = " ".join(c["text"])
            q = ("".join(f'<span class="nl-kk" lang="en-fonipa">/{k}/</span>' for k in c["kk"]) if mode == "kk"
                 else "".join(f'<span class="nl-en" lang="en">{_escape(t)}</span>' for t in c["text"]))
            cards += (f'<li class="nl-card"><div class="nl-q">{q}</div><div class="nl-a">'
                      f'<img src="{c["img"]}" alt="《This Is Bobo!》插圖：{_escape(en)}" width="508" height="720" loading="lazy" decoding="async">'
                      f'<span class="nl-en" lang="en">{_escape(en)}</span>'
                      f'<button type="button" class="nl-play" data-audio="{c["audio"]}">▶ 聽這一頁</button></div></li>')
        body = (f'<div class="nl-box nl-try"><span class="nl-tag">{T["tag"]}</span><b class="nl-h">{T["h"]}</b><p class="nl-sub">{T["sub"]}</p>'
                f'<ol class="nl-cards">{cards}</ol>'
                f'<div class="nl-ctl"><button type="button" class="btn btn-primary nl-flip">{T["flip"]}</button>'
                '<button type="button" class="btn btn-primary nl-next" data-next="下一頁" data-last="讀完了" hidden>下一頁</button>'
                '<span class="nl-dots" data-t="第 {n} 頁，共 {all} 頁" aria-live="polite"></span></div>'
                '<div class="nl-done"><b>4 頁都讀完了！</b><span>這 4 頁是《This Is Bobo!》的一部分。整本可以免費線上讀，還能邊聽邊讀；同一級的另外 2 本也免費。</span>'
                + readers_btns.format("try-") + '</div></div>' + NL_SPLIT +
                '<div class="nl-box"><span class="nl-tag">接下來的兩關</span><b class="nl-h">學英文的三關：這一頁是第 1 關</b>'
                '<ol class="nl-steps">'
                '<li class="nl-step"><span class="nl-n">1</span><b>唸得出單字</b><span>字母、自然發音、KK 音標。這一頁練的就是這一關。</span></li>'
                '<li class="nl-step"><span class="nl-n">2</span><b>讀得懂整句</b><span>Chris and Cora 分級讀本，教孩子自己讀英文：12 級 36 本，每一級只加幾個新字、一再重複。36 本都免費：第 1–3 級線上讀、第 4 級起加 LINE 索取，可以邊聽邊讀。</span>'
                + readers_btns.format("") + '</li>'
                '<li class="nl-step"><span class="nl-n">3</span><b>寫得出句子</b><span>英文文法書：國小三年級到高三共 16 冊，每個重點一頁規則、圖解、例句和練習。選年級，看那一年的免費試讀頁。</span>'
                + _nl_picker(D, T["grade"]) + '</li></ol></div>')
    link = f'<link rel="stylesheet" href="/assets/nextlevel.css?v={_nl_ver("nextlevel.css")}">'
    js = f'<script src="/assets/nextlevel.js?v={_nl_ver("nextlevel.js")}" defer></script>'
    def aside(inner):
        return f'<aside class="nl" data-nl="{mode}" aria-label="下一關：分級讀本與文法書">{inner}</aside>'
    top = None
    if try_at == "pdf" and NL_SPLIT in body:      # the challenge right under the free PDF box (and its AE:NEXT line)
        hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
        m = re.compile(r'<div class="magnet-box[^>]*>.*?</div>', re.S).search(html, hero.end() if hero else 0)
        if m:
            top = re.compile(r"(?:\s*" + re.escape(NEXT_START) + r".*?" + re.escape(NEXT_END) + r")?", re.S).match(html, m.end()).end()
    if top is not None and top < at:
        a, b = body.split(NL_SPLIT)
        html = html[:at] + f'\n{NL_START}{aside(b)}{NL_END}\n' + html[at:]
        return html[:top] + f'\n{NL_START}{link}{aside(a)}{js}{NL_END}\n' + html[top:]
    block = f'\n{NL_START}{link}{aside(body.replace(NL_SPLIT, ""))}{js}{NL_END}\n'
    return html[:at] + block + html[at:]


WB_START, WB_END = "<!-- AE:WORDBOOK -->", "<!-- /AE:WORDBOOK -->"
WB_SRC = os.path.join(SITE, "data", "word_books.json")
_WB = {}
def word_book(html, rel):
    """Per-word pronunciation pages: one real sentence from the Chris and Cora books with this word in it, that page's
    picture, the level the word starts at and how often the 36 books read it (2026-11-18: 1,078 visitors a week on these
    pages, 2 reached the readers page). Data: tools/build_word_books.py → data/word_books.json. Sits under the word card."""
    html = re.sub(r"\n?" + re.escape(WB_START) + r".*?" + re.escape(WB_END) + r"\n?", "", html, flags=re.S)
    parts = rel.split("/")
    if len(parts) != 3 or parts[0] != "pronunciation" or not os.path.exists(WB_SRC):
        return html
    if "d" not in _WB:
        _WB["d"] = json.load(open(WB_SRC, encoding="utf-8"))["words"]
        _WB["v"] = hashlib.md5(open(os.path.join(SITE, "assets", "wordbook.css"), "rb").read()).hexdigest()[:8]
    d = _WB["d"].get(parts[1])
    card = html.find('<div class="wd-card')
    sec = html.find("</section>", card) if card != -1 else -1
    at = html.rfind("</div>", card, sec) if sec != -1 else -1
    if not d or at == -1:
        return html
    s, out, last = d["sentence"], "", 0
    for a, b in d["marks"]:
        out += _escape(s[last:a]) + "<mark>" + _escape(s[a:b]) + "</mark>"; last = b
    out += _escape(s[last:])
    w, title = _escape(d["word"]), _escape(d["title"])
    block = (f'\n{WB_START}<link rel="stylesheet" href="/assets/wordbook.css?v={_WB["v"]}">'
             f'<aside class="wb" aria-label="{w} 在分級讀本裡">'
             f'<a class="wb-pic" href="/chris-and-cora-readers/" data-book="readers" data-book-item="word-img" tabindex="-1" aria-hidden="true">'
             f'<img src="{d["img"]}" alt="《{title}》插圖" width="300" height="425" loading="lazy" decoding="async"></a>'
             f'<div class="wb-t"><span class="wb-tag">在故事裡讀到 <span lang="en">{w}</span></span>'
             f'<span class="wb-en" lang="en">{out}</span>'
             f'<span class="wb-src">教孩子自己讀英文的 Chris and Cora 分級讀本・第 {d["level"]} 級《<span lang="en">{title}</span>》。'
             f'<span lang="en">{w}</span> 從第 {d["first_level"]} 級開始出現，36 本書裡一共讀到 {d["count"]} 次'
             f'{"（含變化形）" if d["inflected"] else ""}。</span>'
             '<span class="wb-btns"><a class="btn btn-primary" href="/chris-and-cora-readers/#read-book" data-book="readers" data-book-item="word-free">免費開始第 1 級</a>'
             '<a class="btn btn-outline" href="/chris-and-cora-readers/" data-book="readers" data-book-item="word-page">看全部 36 本</a></span>'
             f'</div></aside>{WB_END}\n')
    return html[:at] + block + html[at:]


def assess_card(html, rel):
    """A free level-assessment card with a LINE button, after the main table or the PDF box."""
    html = re.sub(r"\n?" + re.escape(ASSESS_START) + r".*?" + re.escape(ASSESS_END) + r"\n?", "", html, flags=re.S)
    spec = ASSESS_PAGES.get(os.path.dirname(rel))
    if not spec:
        return html
    anchor, hook = spec
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    start = hero.end() if hero else 0
    if anchor == "table":     # after the first table and the scroll wrapper around it
        m = re.compile(r"</table>(\s*</div>)?").search(html, start)
    else:                     # after the PDF box (the AE:NEXT line, added later, goes between the two)
        m = re.compile(r'<div class="magnet-box[^>]*>.*?</div>', re.S).search(html, start)
    if not m:
        return html
    block = (f'\n{ASSESS_START}<aside class="assess-card" aria-label="免費程度評估"><div class="ac-txt">'
             f'<span class="ac-tag">住板橋・雙北？</span><b>{hook}</b>'
             '<span>教室在板橋中正路。加 LINE 約個時間，我會親自聽孩子說和讀，告訴你程度落在哪個階段、下一步先練什麼。免費，不推銷。</span></div>'
             f'<a class="btn btn-primary ac-btn" href="{LINE}" target="_blank" rel="noopener"><span class="btn-line" data-line-icon></span>加 LINE 預約免費程度評估</a>'
             f'</aside>{ASSESS_END}\n')
    return html[:m.end()] + block + html[m.end():]


GRES_START, GRES_END = "<!-- AE:GEPTRESULTS -->", "<!-- /AE:GEPTRESULTS -->"
def gept_results_table(html, rel):
    """Every GEPT results day from the LTTC schedule in GEPT_DATES, as a table on /gept-results-lookup/
    (the page ranks for 放榜日期／幾點公布 and listed none). Not an injected block: it is the page's
    content, so the sitemap date moves when LTTC's dates do. 2026-10-13 plan, B5."""
    if rel != "gept-results-lookup/index.html":
        return html
    html = re.sub(r"\n?" + re.escape(GRES_START) + r".*?" + re.escape(GRES_END) + r"\n?", "\n", html, flags=re.S)
    rows = sorted((r for r in GEPT_DATES if r[2] == "results" and r[0] >= "2026-10-01"), key=lambda r: r[0])
    if not rows:
        return html
    trs = "".join(f'<tr><td class="nb">{r[3] if r[3].startswith("20") else "2026/" + r[3]}</td>'
                  f'<td>{_escape(r[4].replace("成績公布", "").strip())}</td></tr>' for r in rows)
    block = (f'{GRES_START}\n<section class="section bg-soft"><div class="wrap">'
             f'<div class="center stack reveal"><span class="eyebrow eyebrow-green">成績公布日</span>'
             f'<h2 id="成績公布時間表">2026–2027 全民英檢<em>成績公布時間表</em></h2></div>'
             f'<div class="prose reveal" style="margin-top:18px"><div style="overflow-x:auto"><table class="ftable">'
             f'<thead><tr><th class="nb">公布日期</th><th>哪一場的成績</th></tr></thead><tbody>{trs}</tbody></table></div>'
             f'<p style="font-size:13.5px;color:var(--muted)">依 LTTC 公布的 2026、2027 年測驗日程整理，公布日以'
             f' <a href="{GEPT_SRC}" target="_blank" rel="noopener">LTTC 官方測驗日程</a>為準。公布當天幾點可以查，見下方常見問題。</p>'
             f'</div></div></section>\n{GRES_END}')
    # after the "three steps" section (the page's first section carries the TOC, so not before it)
    i = html.find('id="成績單合格證書遺失怎麼辦"')
    if i < 0:
        i = html.find("成績單、合格證書，遺失怎麼辦")
    j = html.rfind("<section", 0, i) if i > 0 else -1
    return html[:j] + block + "\n" + html[j:] if j > 0 else html


READNEXT_START, READNEXT_END = "<!-- AE:READNEXT -->", "<!-- /AE:READNEXT -->"
# Same-intent next reads, right under the page's first table (2026-10-13 plan, N3). The "what next"
# blocks sat at 80–98% page depth, where 1–10% of readers arrive; the big lookup pages sent 1–13% of
# sessions to a second page. Labels are the phrases people search, so they double as anchor text.
# The 5 assessment-card pages (kk, phonics, 1200, names-boys, mid-autumn) join after the card's
# 11-08 readout.
_DATES = {"months": ("月份英文縮寫", "/months-english/"), "days": ("星期一英文", "/days-of-week-english/"),
          "dates": ("英文日期寫法", "/english-dates-guide/"), "ordinal": ("序數英文 1st–31st", "/ordinal-numbers-english/"),
          "numbers": ("英文數字 1–100", "/english-numbers-guide/"), "time": ("時間英文", "/time-english/"),
          "inonat": ("in／on／at 用法", "/in-on-at-prepositions/")}
_FEST = {"solstice": ("冬至英文", "/winter-solstice-english/"), "halloween": ("萬聖節英文", "/halloween-english/"), "christmas": ("聖誕節英文", "/christmas-english/"),
         "newyear": ("新年快樂英文", "/new-year-english/"), "valentine": ("情人節英文", "/valentines-day-english/"),
         "midautumn": ("中秋節英文", "/mid-autumn-festival-english/"), "birthday": ("生日快樂英文", "/happy-birthday-english/"),
         "thanksgiving": ("感恩節英文", "/thanksgiving-english/"),
         "thanks": ("謝謝英文 30 種說法", "/thank-you-english/"), "cheer": ("加油英文", "/cheer-up-english/")}
_VOC = {"fruits": ("水果英文", "/fruits-english-vocabulary/"), "food": ("食物英文", "/food-english/"),
        "animals": ("動物英文", "/animals-english-vocabulary/"), "colors": ("顏色英文", "/colors-english-vocabulary/"),
        "body": ("身體部位英文", "/body-parts-english/"), "countries": ("國家英文", "/countries-english/"),
        "topics": ("主題單字 15 份", "/english-vocabulary-by-topic/")}
_WR = {"symbols": ("符號英文名稱", "/english-symbol-names/"), "punct": ("英文標點符號", "/english-punctuation-guide/"),
       "abbr": ("英文縮寫", "/english-abbreviations-guide/"), "caps": ("英文大寫規則", "/english-capitalization-guide/"),
       "letter": ("英文書信格式", "/english-letter-writing-guide/")}
_SND = {"kk": ("KK 音標表", "/kk-phonetic-chart/"), "phonics": ("自然發音規則表", "/phonics-rules-chart/"),
        "vowels": ("母音子音表", "/english-vowels-consonants/"), "hard": ("台灣孩子最難的英文發音", "/taiwan-kids-hardest-english-sounds/"),
        "worksheet": ("英文字母練習表 PDF", "/english-alphabet-worksheet/")}
_WORDS = {"1200": ("1200 單字表", "/moe-1200-words-guide/"), "2000": ("國中 2000 單字表", "/moe-2000-words-guide/"),
          "verbs": ("動詞三態表", "/irregular-verbs-list/"), "tenses": ("英文時態總表", "/english-tenses-chart/"),
          "be": ("be 動詞用法", "/be-verbs-guide/"), "comp": ("比較級與最高級", "/english-comparatives-guide/"),
          "dl": ("所有 A4 下載", "/download/")}
READNEXT = {
    "months-english": [_DATES["days"], _DATES["dates"], _DATES["ordinal"], _DATES["time"]],
    "days-of-week-english": [_DATES["months"], _DATES["dates"], _DATES["time"], _DATES["ordinal"]],
    "english-dates-guide": [_DATES["months"], _DATES["days"], _DATES["ordinal"], _DATES["inonat"]],
    "ordinal-numbers-english": [_DATES["numbers"], _DATES["dates"], ("月份英文", "/months-english/"), ("星期英文", "/days-of-week-english/")],
    "english-numbers-guide": [_DATES["ordinal"], _DATES["time"], ("月份英文", "/months-english/"), _DATES["dates"]],
    "time-english": [_DATES["numbers"], _DATES["days"], ("月份英文", "/months-english/"), _DATES["inonat"]],
    "english-names-girls": [("男生英文名字", "/english-names-boys/"), ("英文名字總覽", "/english-names/"),
                            ("小孩英文名字怎麼取", "/kids-english-names-guide/"), ("中文名字翻英文", "/chinese-name-to-english/")],
    "happy-birthday-english": [_FEST["thanks"], _FEST["cheer"], _FEST["christmas"], ("月份英文", "/months-english/"), ("英文短句 120 句", "/english-short-quotes/")],
    "english-alphabet-guide": [_SND["kk"], _SND["phonics"], _SND["worksheet"], _SND["vowels"]],
    "fruits-english-vocabulary": [_VOC["food"], _VOC["animals"], _VOC["colors"], _VOC["topics"]],
    "jobs-english": [_VOC["countries"], _VOC["body"], _VOC["animals"], _VOC["topics"]],
    "animals-english-vocabulary": [_VOC["fruits"], _VOC["colors"], _VOC["body"], _VOC["topics"]],
    "halloween-english": [_FEST["thanksgiving"], _FEST["christmas"], _FEST["newyear"], _FEST["birthday"], _FEST["midautumn"]],
    "christmas-english": [_FEST["thanksgiving"], _FEST["solstice"], _FEST["newyear"], _FEST["valentine"], _FEST["birthday"]],
    "new-year-english": [_FEST["solstice"], _FEST["christmas"], _FEST["valentine"], _FEST["birthday"]],
    "valentines-day-english": [_FEST["midautumn"], _FEST["halloween"], _FEST["birthday"], _FEST["thanks"], ("英文短句 120 句", "/english-short-quotes/")],
    "english-symbol-names": [_WR["punct"], _WR["abbr"], _WR["caps"]],
    "english-punctuation-guide": [_WR["symbols"], _WR["caps"], _WR["abbr"], _WR["letter"]],
    "english-abbreviations-guide": [_WR["symbols"], _WR["punct"], _WR["caps"], _DATES["months"]],
    "english-capitalization-guide": [_WR["punct"], _WR["symbols"], _WR["abbr"], _WR["letter"]],
    "ket-score-calculator": [("KET 題庫", "/ket-practice-tests/"), ("PET 分數計算機", "/pet-score-calculator/"),
                             ("劍橋英檢成績查詢", "/cambridge-results-lookup/"), ("劍橋英檢等級對照", "/cambridge-english-levels/")],
    "irregular-verbs-list": [_WORDS["tenses"], _WORDS["be"], _WORDS["2000"], _WORDS["1200"]],
    "english-tenses-chart": [_WORDS["verbs"], _WORDS["be"], _DATES["inonat"], _WORDS["comp"]],
    "kk-phonetics-vs-phonics": [_SND["kk"], _SND["phonics"], _SND["vowels"], _SND["hard"]],
    "moe-2000-words-guide": [_WORDS["1200"], _WORDS["verbs"], _VOC["topics"], _WORDS["dl"]],
    # 11-10 (D3): the 5 assessment-card pages. Card readout 10-14→11-09: 6 LINE taps from the card on
    # ~6,400 views (fab 24) — the card stays, and the pages get the same next-read bar as the rest.
    "kk-phonetic-chart": [_SND["phonics"], _SND["vowels"], ("單字發音查詢", "/pronunciation/"), _SND["hard"]],
    "phonics-rules-chart": [_SND["kk"], _SND["vowels"], _SND["worksheet"], ("高頻字 sight words", "/sight-words-guide/")],
    "moe-1200-words-guide": [_WORDS["2000"], ("1200 字發音", "/pronunciation/"), _VOC["topics"], _WORDS["dl"]],
    "english-names-boys": [("女生英文名字", "/english-names-girls/"), ("英文名字總覽", "/english-names/"),
                           ("小孩英文名字怎麼取", "/kids-english-names-guide/"), ("中文名字翻英文", "/chinese-name-to-english/")],
    "mid-autumn-festival-english": [_FEST["christmas"], _FEST["newyear"], _FEST["valentine"], _FEST["birthday"]],
    # 11-10 audit: 17 pages were reachable only from each other (sports, daily-life, name tools, research
    # articles) — their natural hubs never linked down. /chinese-name-to-english/ alone had 94,812 impressions.
    "sports-english": [("棒球英文", "/baseball-english/"), ("籃球英文", "/basketball-english/"), ("足球英文", "/soccer-english/"),
                       ("游泳英文", "/swimming-english/"), ("網球英文", "/tennis-english/")],
    "food-english": [("點餐英文", "/ordering-food-english/"), ("早餐店英文", "/breakfast-shop-english/"), ("夜市英文", "/night-market-english/"), _VOC["fruits"], ("購物英文", "/shopping-english/"), ("旅遊英文", "/travel-english/")],
    # 11-18 tangent batch 2: the older daily-life pages point at the four new ones
    "ordering-food-english": [("早餐店英文", "/breakfast-shop-english/"), ("夜市英文", "/night-market-english/"), ("便利商店英文", "/convenience-store-english/"), ("火鍋英文", "/hot-pot-english/")],
    "shopping-english": [("便利商店英文", "/convenience-store-english/"), ("夜市英文", "/night-market-english/")],
    "bubble-tea-english": [("早餐店英文", "/breakfast-shop-english/"), ("夜市英文", "/night-market-english/"), ("火鍋英文", "/hot-pot-english/")],
    "english-writing-practice": [("ChatGPT 英文作文批改", "/chatgpt-english-essay-correction/"), ("ChatGPT 練英文口說", "/chatgpt-english-speaking-practice/")],
    # 11-18 tangent batch 3: wishes / encouragement pages point at the short-lines page, the cartoons page at subtitles
    "english-wishes": [("英文短句 120 句", "/english-short-quotes/"), _FEST["birthday"], _FEST["thanks"], _FEST["cheer"]],
    "cheer-up-english": [("英文短句 120 句", "/english-short-quotes/"), _FEST["thanks"], _FEST["birthday"]],
    "learn-english-cartoons": [("雙語字幕怎麼開", "/bilingual-subtitles-learn-english/"), ("兒童英文 YouTube 頻道", "/kids-english-youtube-channels/")],
    "countries-english": [("旅遊英文", "/travel-english/"), ("機場英文", "/airport-english/"), ("購物英文", "/shopping-english/"), ("點餐英文", "/ordering-food-english/")],
    "english-letter-writing-guide": [("請假英文", "/leave-note-english/"), ("英文卡片怎麼寫", "/english-card-writing/"), _WR["punct"], _WR["caps"]],
    "english-names": [("中文名字翻英文", "/chinese-name-to-english/"), ("英文名字產生器", "/english-name-generator/"),
                      ("男生英文名字", "/english-names-boys/"), ("女生英文名字", "/english-names-girls/")],
    # 11-17 audit: 19 pages with 71K impressions/month sat 4–5 clicks from home, linked only by siblings.
    # The five biggest joined POPULAR (home/blog/404); these bars give the rest a hub that links down.
    # audit 11-17: the weakest-linked content pages (2-3 links from inside <main>) get one more hub each
    "good-morning-english": [("晚安英文", "/good-night-english/"), ("加油英文", "/cheer-up-english/"), ("生日快樂英文", "/happy-birthday-english/"), ("天氣英文", "/weather-english/"), ("英文短句 120 句", "/english-short-quotes/")],
    "chinese-zodiac-english": [("星座英文", "/zodiac-signs-english/"), ("新年英文", "/new-year-english/"), ("元宵節英文", "/lantern-festival-english/")],
    "festivals-english": [("感恩節英文", "/thanksgiving-english/"), ("冬至英文", "/winter-solstice-english/"), ("教師節英文", "/teachers-day-english/"), ("母親節英文", "/mothers-day-english/"), ("父親節英文", "/fathers-day-english/")],
    "kids-english-names-guide": [("英文名字產生器", "/english-name-generator/"), ("男生英文名字", "/english-names-boys/"), ("女生英文名字", "/english-names-girls/")],
    "sight-words-guide": [("Sight words 與 heart words", "/sight-words-heart-words-guide/"), ("自然發音規則總表", "/phonics-rules-chart/"), ("英文分級讀本怎麼選", "/graded-readers-guide/")],
    "weather-english": [("颱風英文", "/typhoon-english/"), ("地震英文", "/earthquake-english/"), ("機場英文", "/airport-english/"), ("旅遊英文", "/travel-english/")],
    "school-subjects-english": [("數學英文", "/math-english/"), ("自然科學英文", "/science-english/"), ("社會科英文", "/social-studies-english/"), ("音樂英文", "/music-english/")],
    "english-listening-practice": [("ICRT 英文廣播怎麼聽", "/icrt-english-radio/"), ("看卡通學英文", "/learn-english-cartoons/"), ("英文口說怎麼練", "/english-speaking-practice/"), ("雙語字幕怎麼開", "/bilingual-subtitles-learn-english/")],
    "banqiao-english-cram-school": [("板橋各校英文版本與段考範圍", "/banqiao-school-english/"), ("板橋國中小段考日期", "/exams/banqiao-school-calendar/")],
    "graded-readers-guide": [("讀本真的能學單字嗎", "/graded-readers-vocabulary/"), ("故事要聽幾次", "/english-story-repetition/"),
                             ("讀本要配音檔嗎", "/reading-with-audio/"), ("看卡通學英文有用嗎", "/english-cartoons-vocabulary/"),
                             ("單字背了就忘", "/vocabulary-retention/")],
}

def read_next(html, rel):
    html = re.sub(r"\n?" + re.escape(READNEXT_START) + r".*?" + re.escape(READNEXT_END) + r"\n?", "", html, flags=re.S)
    pills = READNEXT.get(os.path.dirname(rel))
    if not pills:
        return html
    for _, href in pills:
        if not os.path.exists(os.path.join(SITE, href.strip("/"), "index.html")):
            sys.exit(f"READNEXT on {rel}: target {href} does not exist")
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    start = hero.end() if hero else 0
    m = re.compile(r"</table>(\s*</div>)?").search(html, start)      # after the first table and its scroll wrapper
    if not m:
        return html
    links = "".join(f'<a href="{h}">{_escape(t)}</a>' for t, h in pills)
    block = (f'\n{READNEXT_START}<nav class="readnext" aria-label="接著看"><span class="rn-lbl">接著看</span>'
             f'{links}</nav>{READNEXT_END}\n')
    return html[:m.end()] + block + html[m.end():]


DOORS_START, DOORS_END = "<!-- AE:DOORS -->", "<!-- /AE:DOORS -->"
# Two doors under the first table of the busiest resource pages (2026-11-18). GA4, 28 days to 11-17:
# ~32,000 users, but only 373 saw /courses/ and ~260 saw a store page; of ~2,500 users in and around
# Banqiao, 63 saw /courses/. The pages that convert were starved, not broken (/courses/ 5% LINE taps).
# The same fork sat at the BOTTOM of five pages as AE:REGION and got 6 clicks in 28 days, while the
# read-next pills in this spot got 215. Near -> /courses/; far -> the school's own material matching
# the page (same mapping as the after-download card in app.js). No prices here: the store pages own them.
# The 34 pages below are the non-exam, non-store pages in the top 70 by users. Exam pages are left out:
# they already carry the pack strip. Events: door_near_tap / door_far_tap (+ book_tap via data-book).
DOORS = """months-english kk-phonetic-chart english-alphabet-worksheet english-names-boys phonics-rules-chart
junior-high-english-grammar english-cursive moe-1200-words-guide happy-birthday-english english-names-girls
moe-2000-words-guide irregular-verbs-list ordinal-numbers-english english-numbers-guide english-worksheet-maker
english-name-generator english-alphabet-guide chinese-name-to-english halloween-english days-of-week-english
cool-english-guide english-names english-tenses-chart english-vowels-consonants english-card-writing
english-dates-guide feelings-english english-wishes kk-phonetics-vs-phonics time-english graded-readers-guide
english-address food-english english-pronunciation""".split()
_DOOR_GRAMMAR = re.compile(r"grammar|tenses|verbs|plural|punctuation|capitalization|junior-high|sentence")
# On these the first table is the whole lookup list (1,200 words, 26 letters, 100 numbers): its end is
# 6,000-100,000 px down a phone screen, so the doors go above it, right under the table of contents.
DOORS_TOP = {"moe-1200-words-guide", "moe-2000-words-guide", "english-alphabet-worksheet", "phonics-rules-chart",
             "english-numbers-guide", "graded-readers-guide", "food-english", "english-name-generator"}

def doors(html, rel):
    html = re.sub(r"\n?" + re.escape(DOORS_START) + r".*?" + re.escape(DOORS_END) + r"\n?", "", html, flags=re.S)
    slug = os.path.dirname(rel)
    if slug not in DOORS:
        return html
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    m = re.compile(r"</table>(\s*</div>)?").search(html, hero.end() if hero else 0)
    if not m:
        return html
    at = m.end()
    rn = re.compile(r"\s*" + re.escape(READNEXT_START) + r".*?" + re.escape(READNEXT_END), re.S).match(html, at)
    if rn:                      # the read-next pills come first, the doors right under them
        at = rn.end()
    if slug in DOORS_TOP:
        toc = html.find("<!-- /AE:TOC -->", hero.end() if hero else 0, m.start())
        if toc == -1:
            return html
        at = toc + len("<!-- /AE:TOC -->")
    if _DOOR_GRAMMAR.search(slug):
        far = ('/english-grammar-books/', 'grammar', '在家練：英文文法書，每年級可免費試讀')
    else:
        far = ('/chris-and-cora-readers/', 'readers', '在家教孩子讀英文：分級讀本，36 本免費')
    block = (f'\n{DOORS_START}<nav class="doors" aria-label="下一步">'
             '<a class="door door-near" href="/courses/" data-door="near"><small>住板橋附近</small>'
             '<b>看課程，預約免費程度評估</b></a>'
             f'<a class="door door-far" href="{far[0]}" data-door="far" data-book="{far[1]}" data-book-item="doors">'
             f'<small>不在板橋</small><b>{far[2]}</b></a></nav>{DOORS_END}\n')
    return html[:at] + block + html[at:]


READPATH_START, READPATH_END = "<!-- AE:READPATH -->", "<!-- /AE:READPATH -->"
# "Teach your child to read English in 4 steps" under the hero of the alphabet / phonics / sight-word pages
# (Chris 2026-11-28: "build the 4 step strip on the alphabet and phonics pages"). GA4, 28 days to 11-26: these
# seven pages had ~4,070 users and sent the readers page 12 / 14 / 7 sessions from the three biggest (<1%),
# while the readers page itself had 307 users. The pages already rank for the learn-to-read searches (英文字母,
# 自然發音, sight words); the strip turns them into one path that ends in the free Level 1 books.
# Value = which step the page is. Events: read_path_tap (step, page_path); step 4 also fires book_tap item "path".
READPATH = {"english-alphabet-guide": 1, "english-alphabet-worksheet": 1, "english-worksheet-maker": 1,
            "phonics-rules-chart": 2, "kk-phonetics-vs-phonics": 2,
            "sight-words-guide": 3, "sight-words-heart-words-guide": 3}
RP_STEPS = [(1, "認字母", "字母練習表", "/english-alphabet-worksheet/"), (2, "學拼讀", "發音規則表", "/phonics-rules-chart/"),
            (3, "認常見字", "常見字表", "/sight-words-guide/"), (4, "讀第一本書", "3 本免費", "/chris-and-cora-readers/#read-book")]

def read_path(html, rel):
    html = re.sub(r"\n?" + re.escape(READPATH_START) + r".*?" + re.escape(READPATH_END) + r"\n?", "", html, flags=re.S)
    here = READPATH.get(os.path.dirname(rel))
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    if not here or not hero:
        return html
    li = []
    for n, name, sub, href in RP_STEPS:
        body = f'<span class="rp-n">{n}</span><b>{name}</b>'
        if n == here:
            li.append(f'<li class="rp-on" aria-current="step">{body}<small>你在這一步</small></li>')
        elif n == 4:
            li.append(f'<li class="rp-go"><a href="{href}" data-rp="4" data-book="readers" data-book-item="path">{body}<small>{sub}</small></a></li>')
        else:
            cls = ' class="rp-done"' if n < here else ""
            li.append(f'<li{cls}><a href="{href}" data-rp="{n}">{body}<small>{sub}</small></a></li>')
    block = (f'\n{READPATH_START}<nav class="rp" aria-label="教孩子讀英文的 4 步"><div class="rp-in">'
             f'<p class="rp-h"><b>教孩子讀英文的 4 步</b><span>這一頁是第 {here} 步</span></p>'
             f'<ol class="rp-s">{"".join(li)}</ol></div></nav>{READPATH_END}\n')
    return html[:hero.end()] + block + html[hero.end():]


def season_strip(html, rel, today=None):
    """Insert (or refresh, or remove) the seasonal strips after the page's main table."""
    html = re.sub(r"\n?" + re.escape(SEASON_START) + r".*?" + re.escape(SEASON_END) + r"\n?", "", html, flags=re.S)
    slug = os.path.dirname(rel)
    if slug not in SEASON_PAGES:
        return html
    day = (today or tw_today()).isoformat()
    # the window open today (if any) and the next windows, never the page's own festival
    upcoming = [s for s in SEASONS if s[1] >= day and s[2] != slug][:6]   # ~a year ahead
    if not upcoming:
        return html
    hero = re.search(r'<section class="page-hero.*?</section>', html, re.S)
    start = hero.end() if hero else 0
    tbl = html.find("<table", start)
    end = html.find("</section>", tbl if tbl > 0 else html.find("<section", start) + 8)
    if end < 0:
        return html
    hide = ' style="display:none"'      # windows that have not opened yet (3.11: no nested quotes)
    strips = "".join(
        f'<div class="wrap"{"" if s[0] <= day else hide}><a class="season-strip" href="/{s[2]}/" '
        f'data-season="{s[2]}" data-from="{s[0]}" data-to="{s[1]}"><span class="ss-ico" aria-hidden="true">{s[3]}</span>'
        f'<span><b>{s[4]}</b>{s[5]} →</span></a></div>' for s in upcoming)
    block = f'\n{SEASON_START}{strips}{SEASON_JS}{SEASON_END}\n'
    return html[:end] + block + html[end:]


_IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)
def eager_first_image(html):
    """The first picture inside <main>, when it comes before the first <h2>, is in the first screen:
    lazy-loading it delays it (audit 11-17: 186 pages, 63 with the image above the first H2). Drop
    loading="lazy" on that one image only; the rest stay lazy."""
    m = re.search(r"<main\b[^>]*>", html)
    if not m:
        return html
    # never inside a <script> (a quiz template builds <img> tags in JS: it is not the first screen,
    # and editing it made 30 practice pages look rewritten)
    scripts = [(a.start(), a.end()) for a in re.finditer(r"<script\b.*?</script>", html, re.S)]
    h2 = html.find("<h2", m.end())
    im = None
    for cand in _IMG_TAG.finditer(html, m.end()):
        if not any(a <= cand.start() < b for a, b in scripts):
            im = cand
            break
    if not im or (h2 != -1 and im.start() > h2) or 'loading="lazy"' not in im.group(0):
        return html
    tag = im.group(0).replace(' loading="lazy"', "")
    return html[:im.start()] + tag + html[im.end():]


def process_page(path, css_ver="", crit=""):
    rel = os.path.relpath(path, SITE)
    html = open(path, encoding="utf-8").read()
    original = html          # kept so we can skip writing files this build did not change
    html = apply_snippet(html, rel)
    html = kw_sections.apply(html, rel)    # keyword sections (data/kw_sections.json); before the TOC and links
    html = review_count(html)               # one Google review count site-wide (data/google_reviews.json)
    html = autolink.apply(html, rel)        # site-wide in-text links (data/autolinks.json); re-applied every build
    if rel == "chart-license/index.html":
        html = license_rows(html)
    soup = BeautifulSoup(html, "lxml")

    # Attribute order is not guaranteed: anything round-tripped through BeautifulSoup
    # comes back as <link href="..." rel="canonical"/>. Match either order.
    m = (re.search(r'<link[^>]*\brel="canonical"[^>]*\bhref="([^"]+)"', html) or
         re.search(r'<link[^>]*\bhref="([^"]+)"[^>]*\brel="canonical"', html))
    canon = m.group(1) if m else urljoin(ORIGIN, "/" + os.path.dirname(rel) + "/" if os.path.dirname(rel) else ORIGIN + "/")
    # the nav marks the page you are on; the 404 page's canonical is the homepage, but it is not 首頁
    key = "404" if rel == "404.html" else page_key(urlparse(canon).path)

    bc = breadcrumb_ld(soup, canon)
    fq = faq_ld(BeautifulSoup(html, "lxml"))  # fresh soup (faq_ld mutates)

    # The page's declared language must match the hreflang code we emit below. The site
    # shipped lang="zh-Hant" against hreflang="zh-Hant-TW" — valid separately, inconsistent
    # together, and auditors flag the pair as a language mismatch.
    html = re.sub(r'<html lang="zh-Hant">', '<html lang="zh-Hant-TW">', html, count=1)

    # --- rewrite (literal str.replace only — no regex replacement-string escaping) ---
    html = strip_block(html, SEO_START, SEO_END)
    html = strip_block(html, CHROME_START, CHROME_END)
    html = strip_block(html, CRIT_START, CRIT_END)
    html = strip_block(html, GTM_START, GTM_END)
    html = strip_block(html, FONTS_START, FONTS_END)
    if rel == "line/index.html":
        # the ad landing page kept the render-blocking Google Fonts stylesheet (display=swap):
        # same inline faces and preloads as every other page
        html = OLD_FONTS_RE.sub("", html)
        html = re.sub(r"(<meta charset=[^>]*>)\s*", lambda mm: mm.group(1) + "\n" + FONTS_BLOCK, html, count=1)
    html = strip_block(html, FOOT_START, FOOT_END)
    html = strip_block(html, PMETA_START, PMETA_END)
    html = strip_block(html, POP_START, POP_END)
    html = re.sub(re.escape(BYL_START) + r".*?" + re.escape(BYL_END), "", html, flags=re.S)
    html = html.replace(BYLINE_LINK, "Christopher")
    html = re.sub(re.escape(NEXT_START) + r".*?" + re.escape(NEXT_END), "", html, flags=re.S)
    html = ICON_ANY_RE.sub("", html)
    html = h1_unwrap(html)
    html = gept_results_table(html, rel)     # before the TOC, so its heading is listed on the same build
    html = add_toc(anchor_headings(html))
    html = assess_card(html, rel)
    html = books_card(html, rel)
    html = next_level(html, rel)
    html = word_book(html, rel)
    html = pay_safe_block(html, rel)
    html = read_next(html, rel)
    html = doors(html, rel)
    html = read_path(html, rel)
    html = season_strip(html, rel)
    html = gept_dates(html, rel)
    html = eager_first_image(html)
    if "</head>" not in html or not re.search(r"<body[^>]*>", html):
        return rel, "SKIP (no head/body)"

    # --- page facts, taken from the authored page (every injected block is stripped now) ---
    today = tw_today().isoformat()
    modified = page_date(rel, html, today)
    published = min(published_date(rel, today), modified)
    title = soup.title.get_text(strip=True) if soup.title else ""
    h1 = soup.select_one("h1")
    headline = h1_text(h1) if h1 else BRAND_RE.sub("", title)
    md = soup.find("meta", attrs={"name": "description"})
    desc = (md.get("content") or "").strip() if md else ""
    own_og = re.search(r'<meta[^>]*property="og:image"[^>]*>', html)
    if own_og:
        mm = re.search(r'content="([^"]+)"', own_og.group(0))
        image = mm.group(1) if mm else ORIGIN + OG_DEFAULT
        local = image.replace(ORIGIN, "") if image.startswith(ORIGIN) else None
        # a share image that is not there, or one copied from the article the page was built from
        # ...or anything else, when the page has a headline card of its own: build_share_cards.py
        # only makes one for a page whose share picture was the brand card or the bare logo
        # (to give such a page a real photo instead, delete its card from assets/img/share/)
        card = share_card(rel)
        generic = bool(card) and image != urljoin(ORIGIN, card)
        if mm and (generic or (local and not os.path.exists(os.path.join(SITE, local.lstrip("/"))))
                   or any(k in image and not (own and rel.startswith(own)) for k, own in COPIED_IMG.items())):
            better = urljoin(ORIGIN, card if generic else share_image(rel, soup))
            if generic:        # only the share tags: the logo address also sits in the footer and the markup
                html = re.sub(r'(<meta[^>]*(?:og:image|twitter:image)"[^>]*content=")' + re.escape(image) + '"',
                              lambda m: m.group(1) + better + '"', html)
            else:
                html = html.replace(image, better)
            html = re.sub(r'<meta property="og:image:(?:width|height|alt)"[^>]*>\n?', "", html)
            image = better
    else:
        image = urljoin(ORIGIN, share_image(rel, soup))
    article_page = bool(bc) and rel not in NOT_ARTICLE and rel not in SELF_CONTAINED
    byline = BYLINE_RE.search(html) if rel not in SELF_CONTAINED else None
    has_byline = bool(byline)

    seo_title = BRAND_RE.sub("", title).strip()
    html, found = normalize_ld(html, rel, canon, headline, desc, image, published, modified, has_byline,
                               seo_title=seo_title, has_faq=bool(fq))

    # --- build SEO-LD head block ---
    seo = [SEO_START]
    if rel != "404.html":                      # an error page has no language alternates
        seo += [f'<link rel="alternate" hreflang="zh-Hant-TW" href="{canon}">',
                f'<link rel="alternate" hreflang="x-default" href="{canon}">']
    seo.append(ICON_NEW)
    if not own_og:
        seo.append(f'<meta property="og:image" content="{image}">')
    # width/height let Facebook/LINE draw the preview before fetching the picture; 166 pages had none
    dims = image_dims(image)
    if dims and 'property="og:image:width"' not in html and rel != "404.html":
        seo.append(f'<meta property="og:image:width" content="{dims[0]}">')
        seo.append(f'<meta property="og:image:height" content="{dims[1]}">')
    for prop, val in (("og:url", canon), ("og:locale", "zh_TW"), ("og:site_name", "American English 埃森美語"),
                      ("og:image:alt", headline[:110])):
        if rel != "404.html" and not rel.startswith("pack-") and val and f'property="{prop}"' not in html:
            seo.append(f'<meta property="{prop}" content="{html_escape(val)}">')
    if 'name="twitter:card"' not in html:
        seo.append('<meta name="twitter:card" content="summary_large_image">')
    # Large image previews (Discover cards, big mobile thumbnails) need an explicit opt-in; no page
    # had one. Pages that carry their own robots meta (noindex: /line/, the pack page) keep theirs —
    # in either quote style (the flip books write name='robots' and got a second robots meta; audit 11-17).
    if rel != "404.html" and not re.search(r'<meta[^>]+name=["\']robots["\']', html):
        seo.append('<meta name="robots" content="max-image-preview:large, max-snippet:-1, max-video-preview:-1">')
    if 'name="twitter:image"' not in html:
        seo.append(f'<meta name="twitter:image" content="{image}">')
    if bc: seo.append(f'<script type="application/ld+json">{jd(bc)}</script>')
    if fq:
        fq = dict({"@context": fq.get("@context"), "@type": "FAQPage", "@id": canon + "#faq", "url": canon,
                   "inLanguage": "zh-Hant-TW", "isPartOf": {"@id": WEBSITE_ID}},
                  **{k: v for k, v in fq.items() if k not in ("@context", "@type")})
        seo.append(f'<script type="application/ld+json">{jd(fq)}</script>')
    # every page-level node says isPartOf the site; the WebSite node lived on the homepage only,
    # so that reference pointed at nothing on 289 pages
    if not re.search(r'"@type":\s*"WebSite",\s*"@id":\s*"' + re.escape(WEBSITE_ID), html):
        seo.append('<script type="application/ld+json">' + jd({
            "@context": "https://schema.org", "@type": "WebSite", "@id": WEBSITE_ID, "url": ORIGIN + "/",
            "name": "American English 埃森美語", "alternateName": ["埃森美語", "埃森美語 American English"],
            "inLanguage": "zh-Hant-TW", "publisher": {"@id": ORG_ID}}) + "</script>")
    # org node for pages that define none of their own
    # (a real definition carries the address; a typed reference such as an author or creator
    #  {"@type":…,"@id":org,"name":…} must not count, or the page loses its org node)
    if not re.search(r'"@id":"' + re.escape(ORG_ID) + r'"[^<]{0,4000}?"address"', html):
        seo.append(f'<script type="application/ld+json">{jd(dict({"@context": "https://schema.org"}, **org_node(rel)))}</script>')
    # a page-level node for content pages that carry none of their own: an Article where the
    # page has a byline, a plain WebPage (dated, published by the school) where it does not
    # (a page with a byline but only a Quiz or WebPage node of its own gets the Article too:
    #  the nine grammar and vocabulary guides showed an author and had no article node)
    # (…but not on a page that already declares itself a CollectionPage, like /gept/: it ended up with two
    #  page-level nodes, CollectionPage + Article — audit 11-17)
    is_teacher = rel == TEACHER.strip("/") + "/index.html"     # one page node there: the ProfilePage below (audit 11-17)
    if article_page and not is_teacher and ((has_byline and not (found & ARTICLE_TYPES) and "CollectionPage" not in found) or not (found & OWN_TYPES)):
        part = {"hasPart": {"@id": canon + "#faq"}} if fq else {}
        if has_byline:
            node = {"@context": "https://schema.org", "@type": "CollectionPage" if rel in HUB_PAGES else "Article",
                    "@id": canon + "#article", "url": canon,
                    "headline": headline[:110], "description": desc, "inLanguage": "zh-Hant-TW",
                    "mainEntityOfPage": canon, "image": image, "datePublished": published, "dateModified": modified,
                    "author": dict(PERSON_REF), "publisher": {"@id": ORG_ID}, "isPartOf": {"@id": WEBSITE_ID}}
            if seo_title and seo_title != headline[:110]:
                node["alternativeHeadline"] = seo_title
        else:
            node = {"@context": "https://schema.org", "@type": "WebPage", "@id": canon + "#webpage", "url": canon,
                    "name": headline[:110], "description": desc, "inLanguage": "zh-Hant-TW",
                    "primaryImageOfPage": {"@type": "ImageObject", "url": image},
                    "datePublished": published, "dateModified": modified,
                    "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}, "isPartOf": {"@id": WEBSITE_ID}}
        node.update(part)
        own_image(node.get("primaryImageOfPage"))
        seo.append('<script type="application/ld+json">' + jd(node) + "</script>")
    # the home page and the two listings are neither an article nor a FAQ-only page: they had an
    # Organization and a WebSite node but nothing that says what the page itself is
    if rel in PAGE_KIND and not (found & (ARTICLE_TYPES | {"WebPage", "CollectionPage"})):
        node = {"@context": "https://schema.org", "@type": PAGE_KIND[rel], "@id": canon + "#webpage", "url": canon,
                "name": headline[:110], "description": desc, "inLanguage": "zh-Hant-TW",
                "primaryImageOfPage": {"@type": "ImageObject", "url": image},
                "about": {"@id": ORG_ID}, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
                "isPartOf": {"@id": WEBSITE_ID}}
        if fq:
            node["hasPart"] = {"@id": canon + "#faq"}
        own_image(node.get("primaryImageOfPage"))
        seo.append('<script type="application/ld+json">' + jd(node) + "</script>")
    if is_teacher:
        prof = {"@context": "https://schema.org", "@type": "ProfilePage", "@id": canon + "#profile", "url": canon,
                "name": headline[:110], "description": desc, "inLanguage": "zh-Hant-TW", "isPartOf": {"@id": WEBSITE_ID},
                "primaryImageOfPage": {"@type": "ImageObject", "url": image},
                # ProfilePage wants a full ISO 8601 datetime (Search Console flagged the bare date, 2026-10-26)
                "dateCreated": f"{published}T09:00:00+08:00", "dateModified": f"{modified}T09:00:00+08:00",
                "mainEntity": {"@id": PERSON_ID}, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}}
        if fq:
            prof["hasPart"] = {"@id": canon + "#faq"}
        own_image(prof.get("primaryImageOfPage"))
        seo.append('<script type="application/ld+json">' + jd(prof) + "</script>")
    if rel == "contact/index.html":
        seo.append('<script type="application/ld+json">' + jd({
            "@context": "https://schema.org", "@type": "ContactPage", "@id": canon + "#contact", "url": canon,
            "name": "聯絡與交通", "inLanguage": "zh-Hant-TW", "isPartOf": {"@id": WEBSITE_ID},
            "mainEntity": {"@id": ORG_ID}, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
            **({"hasPart": {"@id": canon + "#faq"}} if fq else {})}) + "</script>")
    seo.append(SEO_END)
    seo_block = "\n".join(seo) + "\n"

    # perf: inline critical CSS + async-load the rest; defer GA4 off the critical path
    html = OLD_GTM_RE.sub("", html)
    html = html.replace("</head>", seo_block + gtm_block() + "</head>", 1)

    # The critical block must land EARLY in <head> — ahead of any page-specific <style> —
    # so per-page overrides keep winning the cascade (certified-american-teacher-banqiao
    # tunes .compare there). Anchor it after the viewport meta, else right after <head>.
    if css_ver and rel not in SELF_CONTAINED:
        html = PLAIN_CSS_RE.sub("", html)
        html = OLD_FONTS_RE.sub("", html)             # the page's own font tags, if it had any
        block = crit_block(css_ver, crit) + FONTS_BLOCK
        m = re.search(r'<meta[^>]+name=["\']viewport["\'][^>]*>\s*', html)
        if m:
            html = html[:m.end()] + block + html[m.end():]
        else:
            html = re.sub(r"(<head[^>]*>)\s*", lambda mm: mm.group(1) + "\n" + block, html, count=1)
    # insert chrome right after the <body> tag; consume following whitespace so re-runs stay idempotent
    if rel not in SELF_CONTAINED:
        html = re.sub(r"(<body[^>]*>)\s*", lambda m: m.group(1) + "\n" + chrome_block(key) + "\n", html, count=1)
    html = re.sub(r"app\.js\?v=[0-9a-f]+", f"app.js?v={_APPJS}", html)
    html = ASSET_VER_RE.sub(_asset_ver, html)

    # app.js is not optional: styles.css ships .reveal{opacity:0} and app.js is what adds
    # .in to make it visible. A page authored without the tag renders BLANK — that is
    # exactly what happened to /exams/ and its three children, which shipped invisible.
    # The bump above only rewrites a tag that already exists, so add one when it does not.
    # Anchor on the LAST </body>, not the first: index.html mentions "</body>" inside an
    # HTML comment, and count=1 from the front would inject the tag into that comment.
    if rel not in SELF_CONTAINED and "app.js" not in html:
        cut = html.rfind("</body>")
        if cut != -1:
            html = (html[:cut].rstrip() +
                    f'\n<script src="/assets/app.js?v={_APPJS}"></script>\n' + html[cut:])

    mb = html.find('<div class="magnet-box')
    pdir = os.path.dirname(rel)
    if mb != -1 and rel not in SELF_CONTAINED and pdir not in NEXT_SKIP:
        end = html.find("</div>", mb)
        if end != -1:
            end += len("</div>")
            html = html[:end] + next_line(pdir) + html[end:]
    elif mb == -1 and pdir in NEXT_MID:
        html = next_mid(html, NEXT_MID[pdir])
    elif mb == -1 and pdir in local_pages():
        html = next_mid(html, "local")
    if rel in POPULAR_ON:
        at = html.rfind('<section class="section bg-blue">') if rel != "404.html" else html.rfind("</main>")
        if rel == "blog/index.html":           # right under the page header, not below 140 article cards
            hero = html.find('<section class="page-hero')
            end = html.find("</section>", hero) if hero != -1 else -1
            if end != -1:
                at = end + len("</section>")
        if at != -1:
            html = html[:at] + popular_block() + html[at:]
    if rel not in SELF_CONTAINED:
        html = h1_segments(html, os.path.dirname(rel))
    # byline: the date goes on the author line, and a separate small link leads to the teacher page
    # a date line the page wrote itself ("最後更新：2026…"), not the two words in passing
    # (a PET listening explanation says 「最後更新的數字」 and lost its date strip to that)
    own_date = bool(re.search(r"最後更新\s*[：:]\s*(?:<time|\d{4})", html))
    if has_byline:
        mb2 = BYLINE_RE.search(html)
        if mb2:
            html = html[:mb2.end(1)] + ("" if own_date else byline_date(modified)) + mb2.group(2) + html[mb2.end():]
            at = html.rfind("</main>")
            if at != -1:
                html = html[:at] + BYL_MORE + html[at:]
    html = heading_levels(html)

    # footer and "last updated" line: after </main>, else ahead of the closing scripts
    if rel not in SELF_CONTAINED:
        if f'<a href="{FACEBOOK}"' not in html:   # the 27 hand-written footers get the same Facebook link
            html = re.sub(r'(<footer class="site-footer".*?<a href="' + re.escape(MAPS) + r'"[^>]*>Google 地圖位置</a>)',
                          lambda m: m.group(1) + f'<a href="{FACEBOOK}" target="_blank" rel="noopener">Facebook 粉絲專頁</a>',
                          html, count=1, flags=re.S)
        if article_page and not has_byline and not own_date:      # the strip closes <main>
            at = html.rfind("</main>")
            if at != -1:
                html = html[:at] + pmeta_block(modified) + html[at:]
        tail = "" if '<footer class="site-footer"' in html else footer_block()
        if tail:
            at = html.find('<footer class="site-footer"')
            if at == -1:
                at = html.rfind("</main>")
                if at != -1:                       # exactly one newline between </main> and the block
                    at += len("</main>")
                    html = html[:at] + "\n" + html[at:].lstrip("\n")
                    at += 1
            if at == -1:
                m2 = re.search(r'<script src="/assets/app\.js', html)
                at = m2.start() if m2 else html.rfind("</body>")
                if at != -1 and "<main" in html:        # <main> opened and never closed
                    html = html[:at] + "</main>\n" + html[at:]
                    at += len("</main>\n")
            if at != -1:
                html = html[:at] + tail + html[at:]

    if rel not in SELF_CONTAINED:
        html = ainote(html)
        html = ink_pass(html)
    html = review_count(html)              # again at the end: later steps rebuild the rating markup from a template

    # Only write when this build actually changed the file. Writing unconditionally
    # touched every page's mtime, so rebuild_sitemap() stamped the SAME <lastmod> on
    # all 103 URLs — and Google discounts lastmod that is uniformly the build date.
    # Skipping no-op writes keeps mtime meaning "content last changed".
    if html == original:
        return rel, "unchanged (mtime preserved)"

    open(path, "w", encoding="utf-8").write(html)
    return rel, f"chrome+hreflang{' +breadcrumb' if bc else ''}{' +faq('+str(len(fq['mainEntity']))+')' if fq else ''}"


# ---- per-page lastmod that means "authored content changed" -------------------------------
# File mtime and git commit date both lie on this site: a version bump (app.js?v=) or a
# site-wide chrome change rewrites every page in one commit, and rebuild_sitemap() then
# stamps the build date on all 200 URLs — exactly what happened on 2026-09-06 (commits
# 3ac62cc and 272d15a) and what a third-party audit flagged two days later. Google discounts
# blanket lastmod. So lastmod is now driven by a hash of the page with every injected block
# removed (CRIT, CHROME, GTM, SEO-LD, the app.js tag, the styles.css cache key): the date
# moves only when the AUTHORED html changes. The ledger lives in the repo so every session
# shares one history. CI runs process_page only for the school-calendar page (school-calendars.yml),
# and that job commits data/lastmod.json with the page, so its date is kept, not re-stamped.
LASTMOD_LEDGER = os.path.join(SITE, "data", "lastmod.json")
_INJECTED = [(CRIT_START, CRIT_END), (CHROME_START, CHROME_END), (GTM_START, GTM_END), (SEO_START, SEO_END),
             (FOOT_START, FOOT_END), (PMETA_START, PMETA_END), (POP_START, POP_END), (NEXT_START, NEXT_END),
             (BYL_START, BYL_END), (READNEXT_START, READNEXT_END), (DOORS_START, DOORS_END),
             ("<!-- AE:READPATH -->", "<!-- /AE:READPATH -->"),
             # the pack offer is a sales block repeated on ~100 pages: a price or button
             # change is not a change to the page (it stamped 95 URLs with one date on 09-25)
             ("<!-- AE:PACKOFFER -->", "<!-- /AE:PACKOFFER -->"),
             # "what next" link blocks are navigation the tools add (route_blocks.py, gept_links.py)
             ("<!-- AE:ROUTE -->", "<!-- /AE:ROUTE -->"), ("<!-- AE:GEPTPRX -->", "<!-- /AE:GEPTPRX -->"),
             # the closing box split by where the reader lives (region_cta.py): a sales block too
             ("<!-- AE:REGION -->", "<!-- /AE:REGION -->"),
             # practice questions baked into the HTML by prerender_practice.py are a copy of the
             # page's own data script, which the signature already reads
             ("<!--AE:PRE-->", "<!--/AE:PRE-->"), ("<!-- AE:QUIZ-LD start -->", "<!-- AE:QUIZ-LD end -->"),
             # the audio player snippet build_word_audio.py appends (the buttons' data-w is what counts)
             ("<!-- AE:AUDIO start -->", "<!-- AE:AUDIO end -->"),
             # the school-calendar page's weekly link check (result and time): a heartbeat
             ("<!-- AE:CHECK start -->", "<!-- AE:CHECK end -->"),
             # the in-page table of contents is built from the page's own H2s (add_toc): navigation
             (TOC_START, TOC_END),
             # the date-driven seasonal strip (season_strip): navigation, changes with the calendar
             (SEASON_START, SEASON_END),
             # the GEPT dates box (gept_dates): a calendar that drops rows as they pass
             (GEPTD_START, GEPTD_END),
             # the free level-assessment card (assess_card)
             (ASSESS_START, ASSESS_END),
             # the card for the school's own books (books_card)
             (BOOKS_START, BOOKS_END),
             # the read-a-real-page challenge and the grammar grade picker (next_level)
             (NL_START, NL_END),
             # the word in a real Chris and Cora sentence, on the per-word pages (word_book)
             (WB_START, WB_END),
             # the trust section at the bottom of every selling page (pay_safe_block, 11-15): the same
             # boilerplate everywhere; without this line it stamped 143 pages 2026-11-15 (audit 11-17)
             (PAYSAFE_START, PAYSAFE_END),
             # the founder's AI-guide line in the footer (ainote): the same on every page
             (AINOTE_START, AINOTE_END)]

SIG_ATTRS = ("href", "src", "poster", "data-w", "data-src", "value")
def content_signature(html):
    """What the reader gets from a page, as text: its words, where its links go, which
    pictures and audio it uses and the data its scripts carry — and nothing about how that
    is marked up. Head, site chrome, footer, JSON-LD, <style>, every injected block, the
    author line, button labels, alt text and a picture's file format are left out."""
    html = autolink.strip(html)            # the tool's in-text links are navigation, not authored content
    for a, b in _INJECTED:
        html = re.sub(re.escape(a) + r".*?" + re.escape(b), "", html, flags=re.S)
    m = re.search(r"<body[^>]*>(.*)</body>", html, flags=re.S)
    if m:
        html = m.group(1)
    html = re.sub(r'<script type="application/ld\+json">.*?</script>', "", html, flags=re.S)
    html = re.sub(r'<script src="/assets/app\.js\?v=[0-9a-f]+"></script>', "", html)
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    html = re.sub(r"<wbr\s*/?>", "", html)              # line-break hints are not content
    soup = BeautifulSoup(html, "html.parser")
    for el in soup.select("header.site-header, nav.drawer, footer, style, noscript, .breadcrumb, p.byl-more"):
        el.decompose()
    for el in soup.find_all("p"):          # the author credit is a label, not content
        t = el.get_text(strip=True)
        if t.startswith(("作者：Christopher", "本文由埃森美語創辦人")):
            el.decompose()
    out = []
    for el in soup.descendants:
        name = getattr(el, "name", None)
        if name is None:                   # a text node (script text included: practice data lives there)
            par = el.parent
            if par is not None and par.name in ("a", "button") and "btn" in " ".join(par.get("class") or []):
                continue                   # a button label can be reworded without the page changing
            t = re.sub(r"\s+", " ", str(el)).strip()
            if par is not None and par.name == "script":      # picture paths inside page data: same rule as src
                t = re.sub(r"\.(png|jpe?g|webp|avif|gif)(?=[\"'\\])", "", t, flags=re.I)
            if t:
                out.append(t)
        else:
            for k in SIG_ATTRS:
                v = el.get(k)
                if not v:
                    continue
                if k in ("src", "poster", "data-src"):       # the picture, not its file format
                    v = re.sub(r"\?.*$", "", v)
                    v = re.sub(r"\.(png|jpe?g|webp|avif|gif)$", "", v, flags=re.I)
                out.append(f"[{k}={v}]")
    return re.sub(r"\s+", " ", " ".join(out)).strip()

def authored_hash(html):
    """Hash of content_signature(): <lastmod> and the visible "last updated" date move only
    when the words, pictures, links or practice data of a page change. A new class name, an
    attribute order, PNG to WebP, a reworded button or a title trim do not move them."""
    return hashlib.md5(content_signature(html).encode("utf-8")).hexdigest()

def load_ledger():
    try:
        return json.load(open(LASTMOD_LEDGER, encoding="utf-8"))
    except FileNotFoundError:
        return {}

def save_ledger(ledger):
    os.makedirs(os.path.dirname(LASTMOD_LEDGER), exist_ok=True)
    json.dump(ledger, open(LASTMOD_LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)

_LEDGER = None
def page_date(rel, html, today):
    """Ledger date for a page given its html (used while the page is being built)."""
    global _LEDGER
    if _LEDGER is None:
        _LEDGER = load_ledger()
    key = os.path.dirname(rel) or os.path.splitext(rel)[0]
    h = authored_hash(html)
    ent = _LEDGER.get(key)
    if not ent or ent.get("hash") != h:
        _LEDGER[key] = {"hash": h, "date": today}
        save_ledger(_LEDGER)
    return _LEDGER[key]["date"]

def share_card(rel):
    """The page's own headline card (tools/build_share_cards.py), if one was made."""
    name = (os.path.dirname(rel) or "home").replace("/", "--") + ".jpg"
    return "/assets/img/share/" + name if os.path.exists(os.path.join(SITE, "assets", "img", "share", name)) else None

def share_image(rel, soup, cards=True):
    """Share image for a page that declares none: its chart, else its first content
    picture, else its headline card, else the brand card."""
    rec = [r for r in chart_manifest().values() if r.get("page") == os.path.dirname(rel)]
    if rec:
        return rec[0]["png"]
    main = soup.find("main") or soup
    for im in main.find_all("img"):
        src = im.get("src") or ""
        if src.startswith(("/assets/img/blog/", "/assets/img/charts/")) or \
           (src.startswith("/assets/img/") and str(im.get("width") or "0").isdigit() and int(im.get("width") or 0) >= 600):
            return src
    return (cards and share_card(rel)) or OG_DEFAULT

def ledger_lastmod(ledger, rel, fpath, today, prior=None):
    """lastmod for rel; the ledger entry moves only when the authored content hash changes."""
    if fpath.endswith(".pdf"):   # binary asset: dated by its bytes, so a re-deploy does not move it
        h = hashlib.md5(open(fpath, "rb").read()).hexdigest()
        ent = ledger.get(rel)
        if not ent:
            ledger[rel] = {"hash": h, "date": prior or datetime.date.fromtimestamp(os.path.getmtime(fpath)).isoformat()}
        elif ent.get("hash") != h:
            ledger[rel] = {"hash": h, "date": today}
        return ledger[rel]["date"]
    h = authored_hash(open(fpath, encoding="utf-8").read())
    ent = ledger.get(rel)
    if not ent or ent.get("hash") != h:
        ledger[rel] = {"hash": h, "date": today}
    return ledger[rel]["date"]

def chart_manifest():
    """slug -> chart record, written by tools/build_chart_images.py."""
    mf = os.path.join(SITE, "assets/img/charts/manifest.json")
    if not os.path.exists(mf):
        return {}
    try:
        return json.load(open(mf, encoding="utf-8"))
    except Exception:
        return {}

def license_rows(html):
    """/chart-license/ lists every chart with its address. The list was typed by hand and
    went stale: 29 rows ending in .png after the charts became .webp (every address was a
    404), and 15 newer charts missing. The rows now come from the chart manifest."""
    recs = sorted(chart_manifest().values(), key=lambda r: (r.get("page", ""), r.get("slug", "")))
    recs = [r for r in recs if os.path.exists(os.path.join(SITE, r["png"].lstrip("/")))
            and os.path.exists(os.path.join(SITE, r.get("page", ""), "index.html"))]
    if not recs:
        return html
    rows = "\n".join(
        f'<tr><td><a href="/{r["page"]}/">{html_escape(r.get("title") or r["slug"])}</a></td>'
        f'<td class="lic-dim">{r["w"]}×{r["h"]}</td><td><code>{r["png"]}</code></td></tr>' for r in recs)
    html = re.sub(r'(<thead><tr><th>對照表</th><th>尺寸</th><th>圖片網址</th></tr></thead>\s*<tbody>\n).*?(\n\s*</tbody>)',
                  lambda m: m.group(1) + rows + m.group(2), html, count=1, flags=re.S)
    kk = next((r for r in recs if r["slug"] == "kk-phonetic-chart-full"), None)
    if kk:      # the copy-and-paste sample uses the same file the table lists
        html = re.sub(r'(&lt;img src="https://americanenglish\.com\.tw)/assets/img/charts/kk-phonetic-chart-full\.\w+(")',
                      lambda m: m.group(1) + kk["png"] + m.group(2), html)
        html = re.sub(r'(alt="KK音標表完整對照" width=")\d+(" height=")\d+(")',
                      lambda m: f'{m.group(1)}{kk["w"]}{m.group(2)}{kk["h"]}{m.group(3)}', html)
    return html

SITEMAP_PROBLEMS = 0
def rebuild_sitemap():
    sm = os.path.join(SITE, "sitemap.xml")
    xml = open(sm, encoding="utf-8").read()
    # Image entries: Google will not reliably discover a chart that is only an <img>
    # on the page. Keyed by page so a page can carry more than one chart.
    charts = {}
    for rec in chart_manifest().values():
        charts.setdefault(rec["page"], []).append(rec)
    if charts and "xmlns:image" not in xml:
        xml = xml.replace(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
            '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">')
    def add_lastmod(mobj):
        block = mobj.group(0)
        loc = re.search(r"<loc>([^<]+)</loc>", block).group(1)
        relpath = loc.replace(ORIGIN, "").strip("/")
        # A directory URL maps to its index.html; a file URL (the A4 PDFs) IS the file.
        # Without this the PDF entries lose their <lastmod> on every build, because
        # ".../x.pdf/index.html" never exists.
        if not relpath:
            fpath = os.path.join(SITE, "index.html")
        elif os.path.splitext(relpath)[1]:
            fpath = os.path.join(SITE, relpath)
        else:
            fpath = os.path.join(SITE, relpath + "/index.html")
        block = re.sub(r"<image:image>.*?</image:image>", "", block, flags=re.S)
        # Google reads only <image:loc> (title/caption were dropped in 2022) and ignores
        # <priority>/<changefreq> altogether
        block = re.sub(r"<(priority|changefreq)>[^<]*</\1>", "", block)
        page_html = open(fpath, encoding="utf-8").read() if charts.get(relpath.strip("/")) and os.path.exists(fpath) else ""
        for rec in charts.get(relpath.strip("/"), []):
            # only a chart the page still shows (moe-1200-words-categories stayed listed for a
            # month after its block left the page on 10-21; audit 11-17)
            if os.path.basename(rec["png"]) not in page_html:
                continue
            block = block.replace("</url>",
                "<image:image><image:loc>%s%s</image:loc></image:image></url>" % (ORIGIN, rec["png"]), 1)
        pm = re.search(r"<lastmod>([^<]*)</lastmod>", block)
        block = re.sub(r"<lastmod>[^<]*</lastmod>", "", block)  # drop any existing
        if os.path.exists(fpath):
            d = ledger_lastmod(ledger, relpath or "index", fpath, today, pm.group(1) if pm else None)
            block = block.replace("</loc>", f"</loc><lastmod>{d}</lastmod>", 1)
        return block
    global _LEDGER
    ledger = _LEDGER if _LEDGER is not None else load_ledger(); today = tw_today().isoformat()
    # every A4 download a page links to belongs in the sitemap (10 of 23 were missing)
    linked = set()
    for d, _, fs in os.walk(SITE):
        if "index.html" in fs and ".git" not in d and os.path.relpath(os.path.join(d, "index.html"), SITE) not in SELF_CONTAINED:
            linked.update(re.findall(r'href="(/assets/downloads/[^"#?]+\.pdf)"', open(os.path.join(d, "index.html"), encoding="utf-8").read()))
    for href in sorted(linked):
        if os.path.exists(os.path.join(SITE, href.lstrip("/"))) and f"<loc>{ORIGIN}{href}</loc>" not in xml:
            xml = xml.replace("</urlset>", f"  <url><loc>{ORIGIN}{href}</loc></url>\n</urlset>")
    xml = re.sub(r"<url>.*?</url>", add_lastmod, xml, flags=re.S)
    xml = re.sub(r"\n[ \t]*<url>", "\n  <url>", xml)
    # lint: every listed page must exist, be indexable and be its own canonical
    global SITEMAP_PROBLEMS
    SITEMAP_PROBLEMS = 0
    def warn(msg):                     # count what the lint reports, for --strict
        global SITEMAP_PROBLEMS
        SITEMAP_PROBLEMS += 1; print(msg)
    for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
        relp = loc.replace(ORIGIN, "").strip("/")
        if os.path.splitext(relp)[1]:
            if not os.path.exists(os.path.join(SITE, relp)): warn(f"  ::warning:: sitemap lists a missing file: {loc}")
            continue
        f = os.path.join(SITE, relp, "index.html") if relp else os.path.join(SITE, "index.html")
        if not os.path.exists(f):
            warn(f"  ::warning:: sitemap lists a missing page: {loc}"); continue
        t = open(f, encoding="utf-8").read()
        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', t): warn(f"  ::warning:: sitemap lists a noindex page: {loc}")
        c = re.search(r'rel="canonical"[^>]*href="([^"]+)"|href="([^"]+)"[^>]*rel="canonical"', t)
        if c and (c.group(1) or c.group(2)) != loc: warn(f"  ::warning:: sitemap URL is not its own canonical: {loc}")
    # the other direction: an indexable page that is missing from the sitemap went unnoticed
    listed = set(re.findall(r"<loc>([^<]+)</loc>", xml))
    for d, _, fs in os.walk(SITE):
        if "index.html" not in fs or "/." in d or os.path.basename(d).startswith(("pack-", "assets")):
            continue
        rel_i = os.path.relpath(os.path.join(d, "index.html"), SITE)
        if rel_i in SELF_CONTAINED or rel_i.startswith(("assets/", "tools/", "scripts/", "data/")):
            continue
        t = open(os.path.join(d, "index.html"), encoding="utf-8").read()
        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', t):
            continue
        c = re.search(r'rel="canonical"[^>]*href="([^"]+)"|href="([^"]+)"[^>]*rel="canonical"', t)
        url = (c.group(1) or c.group(2)) if c else ORIGIN + "/" + (os.path.dirname(rel_i) + "/" if os.path.dirname(rel_i) else "")
        if url in listed or not url.startswith(ORIGIN):
            continue
        warn(f"  ::warning:: indexable page missing from the sitemap: {url}")
    open(sm, "w", encoding="utf-8").write(xml)
    write_section_sitemaps(xml)
    save_ledger(ledger); _LEDGER = ledger
    return sum(1 for _ in re.finditer(r"<lastmod>", xml))

# Sections of sitemap.xml written again as their own files, so Search Console can report each
# batch on its own (the 1,166 word pages are 70% of the site; audit 11-17). sitemap.xml stays the
# complete list: every builder, the lint, cache_warm and the IndexNow step read it. Listing a URL
# in two sitemaps is allowed; submit these two in Search Console next to sitemap.xml.
SECTION_SITEMAPS = {
    "sitemap-pronunciation.xml": lambda loc: "/pronunciation/" in loc,
    "sitemap-pdfs.xml": lambda loc: loc.endswith(".pdf"),
}
def write_section_sitemaps(xml):
    head = xml[:xml.index("<url>")].rstrip(" ")
    for name, keep in SECTION_SITEMAPS.items():
        urls = [u for u in re.findall(r"  <url>.*?</url>\n", xml, flags=re.S)
                if keep(re.search(r"<loc>([^<]+)</loc>", u).group(1))]
        open(os.path.join(SITE, name), "w", encoding="utf-8").write(head + "".join(urls) + "</urlset>\n")

LLMS_START = "<!-- AE:LLMS-MORE start: written by tools/seo_build.py (pages the curated lists above do not name yet) -->"
LLMS_END = "<!-- AE:LLMS-MORE end -->"
LLMS_SKIP = re.compile(r"-practice-part\d+/$|/pronunciation/[^/]+/$")   # practice PARTS and word pages are reached through their hubs
# ---- Google review count: ONE number for the whole site (data/google_reviews.json) ----
# It was written by hand in 15 places across 6 files and fell behind the listing (93 vs 94 on 10-20).
# Only these exact phrasings are rewritten — each names Google or is the rating markup — so no other
# number on a page can be touched.
_REV = None
REV_PATTERNS = [
    (r'("reviewCount":")\d+(")', r'\g<1>{n}\g<2>'),
    (r'(Google 5\.0★（)\d+( 則評價）)', r'\g<1>{n}\g<2>'),
    (r'(Google 評價 5\.0 / 5 · )\d+( 則)', r'\g<1>{n}\g<2>'),
    (r'(5\.0 / 5 · )\d+( 則 Google 評價)', r'\g<1>{n}\g<2>'),
    (r'(>)\d+( 則 Google 評價<)', r'\g<1>{n}\g<2>'),
    (r'(Google 地圖上(?:有|還有) )\d+( 則家長評價)', r'\g<1>{n}\g<2>'),
    (r'(Google 地圖上的公開評論——目前 )\d+( 則)', r'\g<1>{n}\g<2>'),
    (r'(Google 地圖上的 5\.0 星、)\d+( 則評價)', r'\g<1>{n}\g<2>'),
    (r'(from )\d+( Google reviews)', r'\g<1>{n}\g<2>'),
]
def review_count(text):
    global _REV
    if _REV is None:
        try:
            _REV = json.load(open(os.path.join(SITE, "data", "google_reviews.json"), encoding="utf-8"))
        except FileNotFoundError:
            _REV = {}
    if not _REV.get("count"):
        return text
    for pat, rep in REV_PATTERNS:
        text = re.sub(pat, rep.format(n=_REV["count"]), text)
    return text

def sync_llms():
    """llms.txt is curated by hand and had fallen behind: 151 of 315 sitemap pages were not in it.
    Every sitemap page the curated sections do not name is listed in one marked block (title and
    description from the page itself), so a new page can never be missing again."""
    lp = os.path.join(SITE, "llms.txt")
    if not os.path.exists(lp):
        return 0
    txt = open(lp, encoding="utf-8").read()
    curated = re.sub(re.escape(LLMS_START) + r".*?" + re.escape(LLMS_END) + r"\n?", "", txt, flags=re.S)
    locs = [u for u in re.findall(r"<loc>([^<]+)</loc>", open(os.path.join(SITE, "sitemap.xml"), encoding="utf-8").read())
            if not os.path.splitext(u.replace(ORIGIN, ""))[1] and not LLMS_SKIP.search(u)]
    rows = []
    for u in locs:
        if u in curated or (u.rstrip("/") + ")") in curated:
            continue
        rp = u.replace(ORIGIN, "").strip("/")
        f = os.path.join(SITE, rp, "index.html") if rp else os.path.join(SITE, "index.html")
        if not os.path.exists(f):
            continue
        h = open(f, encoding="utf-8").read(4096 * 8)
        t = re.search(r"<title>(.*?)</title>", h, re.S)
        d = re.search(r'<meta name="description" content="([^"]*)"', h)
        title = BRAND_RE.sub("", _unescape(t.group(1))).strip() if t else rp
        rows.append(f"- [{title}]({u})" + (f": {_unescape(d.group(1)).strip()}" if d else ""))
    block = (LLMS_START + "\n### 更多頁面 More pages\n" + "\n".join(rows) + "\n" + LLMS_END + "\n") if rows else ""
    anchor = "## Citable facts"
    new = curated.replace(anchor, block + "\n" + anchor, 1) if (block and anchor in curated) else curated + ("\n" + block if block else "")
    new = re.sub(r"\n{3,}(" + re.escape(LLMS_START) + ")", r"\n\n\1", new)
    new = review_count(new)
    if new != txt:
        open(lp, "w", encoding="utf-8").write(new)
    return len(rows)

LOCAL_REF_RE = re.compile(r'(?:src|href|content|poster|data-w|data-src)="((?:https://americanenglish\.com\.tw)?/[^"#?\s]+\.[A-Za-z0-9]{2,5})(?:[?#][^"]*)?"')
R2_SERVED = re.compile(r"^/chris-and-cora-readers/read/(?:\d{1,2}[abc]/\d{1,2}[abc]\.pdf|zip/\d{1,2}a-c\.zip)$")
def lint_files(pages):
    """Every local file a page points at (pictures, share images, PDFs, audio, scripts) must
    exist. Two share images and 29 chart addresses were dead for weeks before a scan caught them."""
    missing = {}
    for p in pages:
        rel = os.path.relpath(p, SITE)
        t = open(p, encoding="utf-8").read()
        loose = set(re.findall(r"""(/assets/[^"'\s,)<>?#\\]+\.[A-Za-z0-9]{2,5})(?=["'\s,)?#\\<]|$)""", t))   # srcset, data-*, inline data
        for ref in set(LOCAL_REF_RE.findall(t)) | loose | set(re.findall(r'"(https://americanenglish\.com\.tw/assets/[^"#?\s]+)"', t)):
            path = ref.replace(ORIGIN, "")
            if path.startswith("//") or os.path.splitext(path)[1].lower() in (".html", ".htm", ".tw", ".com"):
                continue
            if R2_SERVED.match(path):   # free readers' PDFs and zips: served from R2 by the ae-checkout Worker (12-06)
                continue
            if not os.path.exists(os.path.join(SITE, path.lstrip("/"))):
                missing.setdefault(path, []).append(rel)
    print(f"file lint: {len(missing)} local files referenced but not on disk")
    for path, rels in sorted(missing.items())[:40]:
        print(f"  missing {path}   <- {rels[0]}" + (f" (+{len(rels) - 1} more)" if len(rels) > 1 else ""))
    return len(missing)

DATED_TITLES_FILE = os.path.join(SITE, "data", "dated_titles.json")
DATED_RE = re.compile(r"(?<![\d/])\d{1,2}/\d{1,2}(?![\d/])|\b20[2-9]\d\b")


def lint_dated_titles():
    """3k plan D6: a title that carries a date or a year goes stale on a known day (gept-kids
    「11/22 考試、12/31 公布成績」, 「2026」 on the names pages…). data/dated_titles.json gives every
    such title an expiry; a dated title without an entry, or one past its expiry, is a lint problem
    (fails --strict). Entries due within 30 days are listed as a heads-up."""
    try:
        dated = json.load(open(DATED_TITLES_FILE, encoding="utf-8"))
    except FileNotFoundError:
        dated = {}
    snips = json.load(open(SNIPPETS_FILE, encoding="utf-8"))
    today = datetime.date.today()
    missing, expired, soon = [], [], []
    for slug, v in snips.items():
        if not isinstance(v, dict) or not DATED_RE.search(v.get("title", "")):
            continue
        e = dated.get(slug)
        if not e:
            missing.append(slug)
        elif e.get("expires"):
            d = datetime.date.fromisoformat(e["expires"])
            if today > d:
                expired.append((e["expires"], slug, e.get("todo", "")))
            elif (d - today).days <= 30:
                soon.append((e["expires"], slug, e.get("todo", "")))
    print(f"dated titles: {len(missing)} without an expiry · {len(expired)} past expiry · {len(soon)} due within 30 days")
    for slug in missing:
        print(f"  no expiry in data/dated_titles.json   {slug}")
    for d, slug, todo in expired + soon:
        print(f"  {'EXPIRED' if (d, slug, todo) in expired else 'due'} {d}  {slug}  → {todo}")
    return len(missing) + len(expired)


def lint_snippets(pages):
    """Titles and descriptions that a search result will cut off, measured by width."""
    long_t, long_d, short_d = [], [], []
    try:        # titles that already earn their clicks are left as written, even where they run wide
        proven = set(json.load(open(SNIPPETS_FILE, encoding="utf-8")).get("_wide_titles_ok", []))
    except FileNotFoundError:
        proven = set()
    for p in pages:
        rel = os.path.relpath(p, SITE)
        if rel == "data/pay_safe.html":      # a fragment the build pastes into the store pages, not a page (no head)
            continue
        if rel in SELF_CONTAINED or rel == "404.html":
            continue
        sp = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        t = sp.title.get_text(strip=True) if sp.title else ""
        md = sp.find("meta", attrs={"name": "description"})
        d = (md.get("content") or "").strip() if md else ""
        tw, dw = snippet_width(BRAND_RE.sub("", t)), snippet_width(d)
        if tw > TITLE_MAX and (os.path.dirname(rel) or "index") not in proven: long_t.append((tw, rel))
        if dw > DESC_MAX: long_d.append((dw, rel))
        elif dw < DESC_MIN: short_d.append((dw, rel))
    print(f"snippet lint: {len(long_t)} titles > {TITLE_MAX} units ({len(proven)} proven titles left wide on purpose) · "
          f"{len(long_d)} descriptions > {DESC_MAX} · {len(short_d)} descriptions < {DESC_MIN}")
    for label, rows in (("title too wide", long_t), ("description too wide", long_d), ("description too short", short_d)):
        for w, rel in sorted(rows, reverse=True)[:12]:
            print(f"  {label:<22} {w:>4}  {rel}")
    return len(long_t) + len(long_d) + len(short_d)

if __name__ == "__main__":
    pages = sorted([os.path.join(d, f) for d, _, fs in os.walk(SITE) for f in fs if f.endswith(".html")])
    css_ver = css_fingerprint()
    crit = critical_css()
    print(f"Processing {len(pages)} pages...  (styles.css v={css_ver})")
    for p in pages:
        rel, msg = process_page(p, css_ver, crit)
        print(f"  {rel:<52} {msg}")
    n = rebuild_sitemap()
    print(f"sitemap.xml: {n} <lastmod> dates written")
    print(f"llms.txt: {sync_llms()} page(s) in the generated 'More pages' block")
    problems = lint_snippets(pages) + lint_dated_titles() + lint_files(pages) + SITEMAP_PROBLEMS
    try:                               # downloadable PDFs that Apple's viewer draws wrongly
        import check_pdfs
        problems += check_pdfs.check(quiet=True)
    except Exception as e:             # the lint must never stop the page build itself
        print(f"pdf check skipped: {e}")
    print("Done. (app.js cache key = %s)" % _APPJS)
    print(f"      stylesheet link + deferred GA4 re-baked; styles.css cache key = {css_ver}")
    # build_all.sh runs with --strict: a snippet that will be cut off or a file that is not
    # there stops the build instead of scrolling past in the log
    if problems and "--strict" in sys.argv:
        sys.exit(f"{problems} lint problem(s) above: fix them, or run without --strict")
