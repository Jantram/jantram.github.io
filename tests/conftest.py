"""Shared setup: serves this folder and opens it in a real browser.

BROWSER=chromium (default) or webkit, the engine behind Safari on iPhone and iPad.
Outside websites are blocked, so tests are repeatable and do not count as visits.
"""
import functools
import http.server
import os
import threading
from collections import namedtuple
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["/", "/agentic-ai-reliability/", "/research/", "/join/"]
SECTIONS = {
    "about": "About Us",
    "publications": "Selected Publications",
    "demos": "Software and Demos",
    "students": "Current Members",
    "sponsors": "Sponsors",
}
WIDE = 861  # from this width up, the home page has a side panel and shows one section at a time

Screen = namedtuple("Screen", "name width height touch")
SCREENS = [
    Screen("small phone", 320, 568, True),
    Screen("android phone", 360, 640, True),
    Screen("iphone", 390, 844, True),
    Screen("large phone", 430, 932, True),
    Screen("small phone sideways", 667, 375, True),
    Screen("iphone sideways", 844, 390, True),
    Screen("ipad split view", 507, 1180, True),
    Screen("ipad mini", 744, 1133, True),
    Screen("ipad 9.7", 768, 1024, True),
    Screen("ipad 10.9", 820, 1180, True),
    Screen("ipad pro 13", 1032, 1376, True),
    Screen("ipad mini sideways", 1133, 744, True),
    Screen("ipad 9.7 sideways", 1024, 768, True),
    Screen("ipad pro 13 sideways", 1376, 1032, True),
    Screen("narrowest side panel", 861, 700, False),
    Screen("small laptop", 1024, 600, False),
    Screen("laptop", 1440, 900, False),
    Screen("large desktop", 1920, 1080, False),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def base_url():
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = getattr(p, os.environ.get("BROWSER", "chromium")).launch()
        yield b
        b.close()


@pytest.fixture(scope="session")
def large_text_browser(browser):
    """A browser set to twice the normal text size. Only Chromium can be started that way."""
    if browser.browser_type.name != "chromium":
        pytest.skip("needs Chromium")
    b = browser.browser_type.launch(args=["--blink-settings=defaultFontSize=32"])
    yield b
    b.close()


@pytest.fixture(scope="session")
def scrollbar_browser(browser):
    """A browser with visible scrollbars, as on Windows. Only Chromium can be started that way."""
    if browser.browser_type.name != "chromium":
        pytest.skip("needs Chromium")
    b = browser.browser_type.launch(ignore_default_args=["--hide-scrollbars"])
    yield b
    b.close()


@pytest.fixture
def open_page(request, browser, base_url):
    """open_page("/join/", width=390, touch=True) returns a loaded page; script errors fail the test."""
    contexts, errors = [], []

    def go(path="/", width=1280, height=800, touch=False, large_text=False, scrollbars=False, **settings):
        chosen = browser
        if large_text:
            chosen = request.getfixturevalue("large_text_browser")
        if scrollbars:
            chosen = request.getfixturevalue("scrollbar_browser")
        context = chosen.new_context(
            base_url=base_url, viewport={"width": width, "height": height}, has_touch=touch, **settings)
        context.route("**/*", lambda route: route.continue_()
                      if route.request.url.startswith((base_url, "data:")) else route.abort())
        contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(path)
        return page

    yield go
    for context in contexts:
        context.close()
    assert not errors, f"script errors: {errors}"


def show(page, section):
    """Goes to a home page section the way a visitor on this screen would."""
    if page.locator(".sidebar").is_visible():
        page.click(f'.nav-link[href="#{section}"]')
    else:
        page.click(f'.msn-btn[data-sec="{section}"]')
    settle(page)


def settle(page):
    """Waits until scrolling and entrance animations have finished."""
    page.evaluate("window._spot = null; window._still = 0")
    page.wait_for_function("""() => {
      const spot = [scrollY, document.getElementById('main-scroll')?.scrollTop || 0].join();
      window._still = spot === window._spot ? window._still + 1 : 0;
      window._spot = spot;
      return window._still >= 4 && !document.getAnimations().some(a => a.animationName === 'secSlideIn');
    }""", polling=100)
