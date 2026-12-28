"""Moving around: menus, links, addresses and the keyboard."""
import re

import pytest

from conftest import PAGES, ROOT, SECTIONS, settle, show

DEVICES = {"desktop": (1280, 800, False), "ipad": (820, 1180, True), "iphone": (390, 844, True)}
devices = pytest.mark.parametrize("device", DEVICES)


@devices
@pytest.mark.parametrize("section", SECTIONS)
def test_each_menu_item_opens_its_section(open_page, device, section):
    page = open_page("/", *DEVICES[device])
    if section == "about":
        show(page, "students")
    show(page, section)
    heading = page.locator(f"#{section} .section-heading")
    assert heading.inner_text() == SECTIONS[section]
    assert heading.is_visible() and 0 <= heading.bounding_box()["y"] < 130
    assert heading.evaluate("e => e === document.activeElement"), "keyboard and screen reader users move along too"
    menu = ".nav-link" if device == "desktop" else ".msn-btn"
    assert page.locator(f"{menu}[aria-current]").count() == 1, "one item is marked as current"


@devices
@pytest.mark.parametrize("section", SECTIONS)
def test_links_straight_to_a_section(open_page, device, section):
    page = open_page(f"/#{section}", *DEVICES[device])
    settle(page)
    heading = page.locator(f"#{section} .section-heading")
    assert heading.is_visible()
    top = heading.bounding_box()["y"]
    bar = page.locator(".topbar" if device == "desktop" else ".mob-topbar").bounding_box()
    assert bar["y"] + bar["height"] - 1 <= top < 200, "the heading is not hidden under the top bar"


def test_address_follows_the_section(open_page):
    page = open_page("/")
    show(page, "demos")
    assert page.url.endswith("#demos")
    page.evaluate("location.hash = '#sponsors'")
    settle(page)
    assert page.locator("#sponsors").is_visible() and not page.locator("#demos").is_visible()


def test_jantram_name_leads_home_without_losing_the_keyboard(open_page):
    page = open_page("/")
    show(page, "sponsors")
    page.focus("#topbarFavicon")
    page.keyboard.press("Enter")
    settle(page)
    assert page.locator("#about").is_visible()
    assert page.url.endswith("#about")
    assert page.evaluate("document.activeElement.textContent") == "About Us"


@devices
def test_back_to_top(open_page, device):
    page = open_page("/", *DEVICES[device])
    show(page, "publications")
    page.set_viewport_size({"width": DEVICES[device][0], "height": 500})
    spot = "document.getElementById('main-scroll').scrollTop + scrollY"
    page.mouse.move(DEVICES[device][0] / 2, 250)
    page.mouse.wheel(0, 1500)
    page.locator("#backToTop.visible").wait_for()
    page.click("#backToTop")
    page.wait_for_function(f"{spot} < 5")
    page.wait_for_function("!document.getElementById('backToTop').matches('.visible')")


@pytest.mark.parametrize("path", PAGES)
def test_links_inside_the_site_work(open_page, path):
    page = open_page(path)
    links = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
    for href in links:
        if href.startswith(("http", "mailto:")):
            continue
        file, _, anchor = href.partition("#")
        target = ROOT / (file or path).lstrip("/")
        target = target / "index.html" if target.is_dir() else target
        assert target.exists(), href
        if anchor:
            assert f'id="{anchor}"' in target.read_text(encoding="utf-8"), href


@pytest.mark.parametrize("path", PAGES)
def test_outside_links_are_secure_and_labeled(open_page, path):
    page = open_page(path)
    for link in page.evaluate("""[...document.querySelectorAll('a[href]')].map(a => ({ href: a.href, target: a.target, rel: a.rel,
                                 name: (a.getAttribute('aria-label') || a.textContent).trim() }))"""):
        assert link["name"], link
        if link["href"].startswith("mailto:"):
            assert re.fullmatch(r"mailto:[\w.]+@[\w.]+(\?.*)?", link["href"]), link
        if link["target"] == "_blank":
            assert "noopener" in link["rel"], link


def test_research_and_join_pages_are_not_linked_from_the_home_page():
    for page in ("index.html", "agentic-ai-reliability/index.html"):
        links = re.findall(r'href="([^"]*)"', (ROOT / page).read_text(encoding="utf-8"))
        assert not [h for h in links if re.search(r"/(research|join)/", h)], page


def test_sections_show_without_scripts(open_page):
    page = open_page("/", java_script_enabled=False)
    for section, heading in SECTIONS.items():
        assert page.locator(f"#{section} .section-heading").is_visible(), heading
