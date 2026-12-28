"""How every page looks on phones, iPads, laptops and desktops, in light and dark themes."""
import pytest

from conftest import PAGES, SCREENS, SECTIONS, WIDE, settle, show

# Runs in the page. Skips the sponsor strip, which is meant to run past the edge, and text only for screen readers.
PROBLEMS = r"""async () => {
  // Pictures further down load as you scroll, so ask for them now
  await Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => {}); }));
  const out = [], W = document.documentElement.clientWidth;
  const seen = e => { const s = getComputedStyle(e), b = e.getBoundingClientRect();
    return s.visibility !== 'hidden' && s.display !== 'none' && b.width > 1 && b.height > 1 && e.checkVisibility(); };
  const skip = e => e.closest('.sr-only, .sponsor-track, .skip-link, .skip, [aria-hidden=true], .flip-back');
  const name = e => (e.id ? '#' + e.id : e.tagName.toLowerCase() + '.' + e.className) + ' "' + e.textContent.trim().slice(0, 30) + '"';
  if (document.documentElement.scrollWidth > innerWidth) out.push('page scrolls sideways');
  for (const e of document.querySelectorAll('body *')) {
    if (!seen(e) || skip(e)) continue;
    const b = e.getBoundingClientRect(), s = getComputedStyle(e);
    const text = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (text && (b.left < -1 || b.right > W + 1)) out.push('runs off the screen: ' + name(e));
    const words = document.createRange(); words.selectNodeContents(e);
    if (text && s.overflowX !== 'visible' && words.getBoundingClientRect().width > b.width + 1) out.push('text is cut off: ' + name(e));
    if (text && parseFloat(s.fontSize) < 11) out.push('text is under 11px: ' + name(e) + ' ' + s.fontSize);
    if (e.matches('a, button') && !(s.display === 'inline' && e.closest('p, li, dd, footer'))) {
      const need = 24;
      if (b.height < need || b.width < need) {
        // Small targets are allowed when nothing else is within a 24px circle around them (WCAG 2.5.8)
        const x = b.left + b.width / 2, y = b.top + b.height / 2;
        const near = [...document.querySelectorAll('a, button')].some(o => { if (o === e || !seen(o)) return false;
          const r = o.getBoundingClientRect(), dx = Math.max(r.left - x, 0, x - r.right), dy = Math.max(r.top - y, 0, y - r.bottom);
          return Math.hypot(dx, dy) < need / 2; });
        if (near) out.push('hard to tap: ' + name(e) + ' ' + Math.round(b.width) + 'x' + Math.round(b.height));
      }
    }
  }
  // Words must not break in the middle
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; n = walk.nextNode();) {
    if (!n.parentElement.checkVisibility() || skip(n.parentElement) || n.parentElement.closest('script, style')) continue;
    for (const m of n.data.matchAll(/[\p{L}\p{N}]+/gu)) {
      const word = document.createRange(); word.setStart(n, m.index); word.setEnd(n, m.index + m[0].length);
      const tops = new Set([...word.getClientRects()].map(b => Math.round(b.top)));
      if (tops.size > 1) out.push('word is split over two lines: ' + m[0]);
    }
  }
  for (const i of document.images) if (seen(i) && !skip(i)) {
    if (!i.complete || !i.naturalWidth) out.push('picture did not load: ' + i.src);
  }
  return [...new Set(out)];
}"""

OVERLAP = """selector => {
  const all = [...document.querySelectorAll(selector)].filter(e => e.checkVisibility()).map(e => [e.textContent.trim(), e.getBoundingClientRect()]);
  return all.flatMap(([a, x], i) => all.slice(i + 1).filter(([, y]) =>
    Math.min(x.right, y.right) - Math.max(x.left, y.left) > 1 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 1).map(([b]) => a + ' / ' + b));
}"""

screens = pytest.mark.parametrize("screen", SCREENS, ids=lambda s: s.name)
themes = pytest.mark.parametrize("theme", ["light", "dark"])


def on(open_page, screen, path="/", **settings):
    return open_page(path, screen.width, screen.height, screen.touch, **settings)


@themes
@screens
def test_home_page_fits(open_page, screen, theme):
    page = on(open_page, screen, color_scheme=theme)
    for section in SECTIONS:
        show(page, section)
        assert page.evaluate(PROBLEMS) == [], section


@pytest.mark.parametrize("screen", [s for s in SCREENS if not s.touch], ids=lambda s: s.name)
@pytest.mark.parametrize("path", PAGES)
def test_room_for_scrollbars(open_page, screen, path):
    """On Windows, scrollbars take up space inside the page and the side panel."""
    page = open_page(path, screen.width, screen.height, scrollbars=True)
    for section in SECTIONS if path == "/" else [None]:
        if section:
            show(page, section)
        assert page.evaluate(PROBLEMS) == [], section


@themes
@screens
@pytest.mark.parametrize("path", PAGES[1:])
def test_other_pages_fit(open_page, screen, theme, path):
    page = on(open_page, screen, path, color_scheme=theme)
    assert page.evaluate(PROBLEMS) == []


@screens
def test_side_panel_or_bottom_bar(open_page, screen):
    page = on(open_page, screen)
    wide = screen.width >= WIDE
    assert page.locator(".sidebar").is_visible() == wide
    assert page.locator(".topbar").is_visible() == wide
    assert page.locator("#mob-section-nav").is_visible() != wide
    assert page.locator(".mob-topbar").is_visible() != wide
    shown = [s for s in SECTIONS if page.locator(f"#{s}").is_visible()]
    assert shown == (["about"] if wide else list(SECTIONS))


@screens
def test_menus_do_not_overlap(open_page, screen):
    page = on(open_page, screen)
    for menu in (".nav-link", ".msn-btn", ".topbar-links a, .topbar-favicon", ".mob-topbar a"):
        assert page.evaluate(OVERLAP, menu) == []
    bar = page.locator("#mob-section-nav")
    if bar.is_visible():
        assert bar.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), "every section fits in the bottom bar"
        box = bar.bounding_box()
        assert box["x"] >= 0 and box["y"] + box["height"] <= screen.height


@screens
def test_scholar_link_lines_up_with_topic_tabs(open_page, screen):
    page = on(open_page, screen)
    show(page, "publications")
    assert page.evaluate(OVERLAP, ".pub-btn, #scholarLink") == []
    first, last, link, paper = (page.locator(s).bounding_box() for s in
                                (".pub-btn >> nth=0", ".pub-btn >> nth=-1", "#scholarLink", ".pub-item >> nth=0"))
    middle = lambda b: b["y"] + b["height"] / 2
    if link["y"] < last["y"] + last["height"]:
        assert abs(middle(link) - middle(last)) <= 1.5, "on the same row, centers match"
        assert abs(link["x"] + link["width"] - paper["x"] - paper["width"]) <= 1.5, "ends where the papers end"
    else:
        assert abs(link["x"] - first["x"]) <= 1.5, "on its own row, starts where the tabs start"
    assert paper["y"] - link["y"] - link["height"] >= 12, "does not touch the first paper"


@screens
def test_news_date_and_label_stay_together(open_page, screen):
    page = on(open_page, screen)
    for item in page.locator(".news-left").all():
        date, badge = item.locator(".news-date").bounding_box(), item.locator(".badge").bounding_box()
        assert abs(date["y"] + date["height"] / 2 - badge["y"] - badge["height"] / 2) <= 6, item.inner_text()


@pytest.mark.parametrize("upright, sideways", [((744, 1133), (1133, 744)), ((768, 1024), (1024, 768)), ((820, 1180), (1180, 820))])
def test_turning_an_ipad_keeps_your_place(open_page, upright, sideways):
    page = open_page("/", *upright, touch=True)
    for first, second in ((upright, sideways), (sideways, upright)):
        page.set_viewport_size(dict(zip(("width", "height"), first)))
        settle(page)
        show(page, "students")
        page.set_viewport_size(dict(zip(("width", "height"), second)))
        settle(page)
        heading = page.locator("#students .section-heading")
        shown = [s for s in SECTIONS if page.locator(f"#{s}").is_visible()]
        assert heading.is_visible(), f"{first} to {second} shows {shown}, scrolled to {page.evaluate('scrollY')}"
        assert 0 <= heading.bounding_box()["y"] < 200, "the section you were reading is still at the top"
        current = ".nav-link.active" if second[0] >= WIDE else ".msn-active"
        assert "Members" in page.locator(current).inner_text()
        assert page.evaluate(PROBLEMS) == []
        bar = ".topbar" if second[0] >= WIDE else ".mob-topbar"
        assert page.locator(bar).get_by_text("Jantram").is_visible()


def test_back_to_top_does_not_cover_the_bottom_bar(open_page):
    page = open_page("/", 390, 844, touch=True)
    page.evaluate("scrollTo(0, 2000)")
    page.locator("#backToTop.visible").wait_for()
    settle(page)
    assert page.evaluate(OVERLAP, "#backToTop, #mob-section-nav") == []
