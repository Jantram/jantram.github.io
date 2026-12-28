"""Accessibility: WCAG 2.2 AA, plus the stricter AAA contrast, and checks that automated scanners miss."""
import io
import re

import pytest
from axe_playwright_python.sync_playwright import Axe
from PIL import Image

from conftest import PAGES, ROOT, SECTIONS, show

OPTIONS = {"runOnly": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"],
           "rules": {"color-contrast-enhanced": {"enabled": True}}}
themes = pytest.mark.parametrize("theme", ["light", "dark"])
sizes = pytest.mark.parametrize("size", [(1280, 800, False), (1024, 768, True), (820, 1180, True), (390, 844, True)],
                                ids=["desktop", "ipad sideways", "ipad", "iphone"])


def scan(page, where):
    result = Axe().run(page, options=OPTIONS)
    assert not result.violations_count, f"{where}\n{result.generate_report()}"


@themes
@sizes
def test_home_page_has_no_problems(open_page, size, theme):
    page = open_page("/", *size, color_scheme=theme, reduced_motion="reduce")
    for section in SECTIONS:
        show(page, section)
        scan(page, section)
    show(page, "publications")
    page.click("#scholarLink")
    scan(page, "Scholar pop-up")


@themes
@sizes
@pytest.mark.parametrize("path", PAGES[1:])
def test_other_pages_have_no_problems(open_page, path, size, theme):
    scan(open_page(path, *size, color_scheme=theme), path)


def luminance(color):
    channels = [c / 255 for c in color[:3]]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@themes
@sizes
def test_headings_stand_out_from_their_patterned_band(open_page, size, theme):
    """Scanners cannot judge text on a pattern, so this compares the text color with every pixel behind it."""
    page = open_page("/", *size, color_scheme=theme, reduced_motion="reduce")
    for section in SECTIONS:
        show(page, section)
        for text in page.locator(f"#{section} .section-header").locator(".section-heading, .section-meta").all():
            if not text.is_visible():
                continue
            color = [float(n) for n in re.findall(r"[\d.]+", text.evaluate("e => getComputedStyle(e).color"))][:3]
            text.evaluate("e => { e.style.setProperty('color', 'transparent', 'important'); e.style.setProperty('border-color', 'transparent', 'important'); e.style.outline = 'none'; }")
            page.wait_for_timeout(60)
            behind = Image.open(io.BytesIO(page.screenshot(clip=text.bounding_box()))).convert("RGB")
            ink = luminance(color)
            worst = min((max(ink, back) + 0.05) / (min(ink, back) + 0.05)
                        for back in (luminance(c) for _, c in behind.getcolors(maxcolors=10**7)))
            assert worst >= 4.5, f"{section}: {text.text_content()} is {worst:.1f} to 1"


@sizes
@pytest.mark.parametrize("key", ["Tab", "Shift+Tab"])
@pytest.mark.parametrize("path", PAGES)
def test_keyboard_reaches_everything_and_shows_where_it_is(open_page, path, key, size):
    page = open_page(path, *size, reduced_motion="reduce")
    expected = page.evaluate("""[...document.querySelectorAll('a[href], button')].filter(e => {
      const s = getComputedStyle(e); return e.checkVisibility() && s.visibility !== 'hidden' && s.opacity !== '0'; }).length""")
    seen, hidden = set(), []
    for _ in range(expected + 25):
        page.keyboard.press(key)
        page.wait_for_timeout(40)
        spot = page.evaluate("""() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => {
          const e = document.activeElement; if (e === document.body) return done(null);
          window._ids ||= new Map(); if (!_ids.has(e)) _ids.set(e, _ids.size);
          const s = getComputedStyle(e);
          // WCAG 2.4.11: the focused item must not sit behind fixed bars
          const spots = [...e.getClientRects()].flatMap(b => [.2, .5, .8].flatMap(x => [.3, .5, .7].map(y => [b.left + b.width * x, b.top + b.height * y])));
          const clear = spots.filter(([x, y]) => { const t = document.elementFromPoint(x, y); return t && (e.contains(t) || t.contains(e) && !t.matches('body, html')); });
          done({ id: _ids.get(e), name: (e.getAttribute('aria-label') || e.textContent).trim().slice(0, 40),
                 ring: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2, clear: clear.length / spots.length });
        })))""")
        if spot is None or spot["id"] in seen and len(seen) >= expected:
            break
        seen.add(spot["id"])
        if not spot["ring"]:
            hidden.append(f"no focus ring: {spot['name']}")
        if spot["clear"] < 0.5:
            hidden.append(f"behind something else: {spot['name']} ({spot['clear']:.0%})")
    assert not hidden
    assert len(seen) >= expected, "the keyboard skips something"


@pytest.mark.parametrize("path", PAGES)
def test_skip_link(open_page, path):
    page = open_page(path)
    page.keyboard.press("Tab")
    link = page.locator(":focus")
    assert "skip" in link.inner_text().lower()
    page.wait_for_function("document.activeElement.getBoundingClientRect().top >= 0")
    page.keyboard.press("Enter")
    page.wait_for_function("document.activeElement.tagName === 'MAIN'")


def test_keyboard_stays_inside_the_pop_up(open_page):
    page = open_page("/")
    show(page, "publications")
    page.focus("#scholarLink")
    page.keyboard.press("Enter")
    for key in ["Tab"] * 5 + ["Shift+Tab"] * 5:
        assert page.evaluate("document.activeElement === document.body || !!document.activeElement.closest('#scholarModal')")
        page.keyboard.press(key)


SPACING = "* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important } p { margin-bottom: 2em !important }"
CLIPPED = """() => [...document.querySelectorAll('body *')].filter(e => {
  if (!e.checkVisibility() || e.closest('.sr-only, .sponsor-track, .skip-link, .skip, [aria-hidden=true]')) return false;
  if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return false;
  const b = e.getBoundingClientRect(); if (b.width < 2) return false;
  if (b.right > innerWidth + 1 || b.left < -1) return true;
  for (let p = e; p && p !== document.body; p = p.parentElement) { const s = getComputedStyle(p);
    if (['hidden', 'clip'].includes(s.overflowY) && b.bottom > p.getBoundingClientRect().bottom + 2) return true; }
  return false; }).map(e => e.tagName + '.' + e.className + ' ' + e.textContent.trim().slice(0, 40))"""


@sizes
@pytest.mark.parametrize("change", ["text twice as large", "more space between letters and lines"])
@pytest.mark.parametrize("path", PAGES)
def test_text_can_be_enlarged_and_spread_out(open_page, path, change, size):
    page = open_page(path, *size, reduced_motion="reduce", large_text="large" in change)
    if "space" in change:
        page.add_style_tag(content=SPACING)
    for section in SECTIONS if path == "/" else [None]:
        if section:
            show(page, section)
        assert page.evaluate(CLIPPED) == [], section
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no sideways scrolling"


def test_nothing_moves_for_people_who_ask_for_less_motion(open_page):
    page = open_page("/", reduced_motion="reduce")
    for section in SECTIONS:
        show(page, section)
        running = page.evaluate("""document.getAnimations().filter(a => a.playState === 'running'
          && a.effect.getComputedTiming().endTime > 100).map(a => a.animationName || a.transitionProperty)""")
        assert running == [], section
    assert not page.locator(".marquee-toggle").is_visible()


@pytest.mark.parametrize("path", PAGES)
def test_links_in_text_do_not_rely_on_color(open_page, path):
    plain = open_page(path).evaluate("""[...document.querySelectorAll('main p a, main li a')].filter(a => a.checkVisibility() && !a.closest('sup')).filter(a => {
      const s = getComputedStyle(a);
      return !s.textDecorationLine.includes('underline') && parseFloat(s.borderBottomWidth) < 1 && s.backgroundColor === 'rgba(0, 0, 0, 0)'; }).map(a => a.textContent)""")
    assert not plain


def test_current_section_is_marked_without_color(open_page):
    page = open_page("/", forced_colors="active")
    outline = "e => getComputedStyle(e).outlineStyle"
    assert page.locator(".nav-link.active").evaluate(outline) == "solid"
    page = open_page("/", 390, 844, touch=True, forced_colors="active")
    assert page.locator(".msn-active").evaluate(outline) == "solid"


@pytest.mark.parametrize("path", PAGES)
def test_page_structure(open_page, path):
    page = open_page(path)
    assert page.get_attribute("html", "lang") == "en"
    assert page.locator("h1").count() == 1 and page.locator("main").count() == 1
    levels = page.evaluate("[...document.querySelectorAll('h1,h2,h3,h4')].map(h => +h.tagName[1])")
    assert all(b - a <= 1 for a, b in zip(levels, levels[1:])), "heading levels do not jump"
    html = (ROOT / path.lstrip("/") / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->", "", html)
    for start, text, end in re.findall(r"(?s)<h([1-6])\b[^>]*>(.*?)</h([1-6])>", html):
        assert start == end, f"heading closed with the wrong tag: {text}"
    assert "user-scalable=no" not in html and "maximum-scale" not in html, "people can zoom in"
    for img in re.findall(r"<img[^>]*>", html):
        assert re.search(r'\balt="', img), f"picture without alt text: {img}"
