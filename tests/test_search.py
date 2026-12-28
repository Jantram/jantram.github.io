"""What search engines and link previews read."""
import json
import re

import pytest

from conftest import PAGES, ROOT

SITE = "https://jantram.github.io"


def source(path):
    return (ROOT / path.lstrip("/") / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("path", PAGES)
def test_search_details(path):
    html = source(path)
    assert re.search(r"<title>[^<]{20,70}</title>", html)
    assert 70 <= len(re.search(r'name="description" content="([^"]*)"', html)[1]) <= 170
    assert f'<link rel="canonical" href="{SITE}{path}">' in html
    assert "noindex" not in html
    for block in re.findall(r'(?s)<script type="application/ld\+json">(.*?)</script>', html):
        json.loads(block)


def test_titles_and_descriptions_are_unique():
    for pattern in (r"<title>(.*?)</title>", r'name="description" content="(.*?)"'):
        values = [re.search(pattern, source(p))[1] for p in PAGES]
        assert len(set(values)) == len(values)


def test_sitemap_and_robots():
    urls = re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text())
    assert sorted(urls) == sorted(SITE + p for p in PAGES)
    robots = (ROOT / "robots.txt").read_text()
    assert "Disallow: /" not in robots and f"Sitemap: {SITE}/sitemap.xml" in robots


def test_ownership_tags_stay():
    html = source("/")
    assert "google-site-verification" in html and "msvalidate.01" in html
