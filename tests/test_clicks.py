"""Dead clicks: whatever looks clickable must do something, on every page.

Written after Microsoft Clarity showed visitors clicking cards, labels and a logo that did nothing.
"""
import pytest

from conftest import PAGES, SECTIONS, show

LAPTOP, PHONE = {"width": 1440, "height": 900}, {"width": 390, "height": 844, "touch": True}
MOTIONLESS = {"reduced_motion": "reduce"}

# Shows a hand without being a link or button, and answers every click (tested below)
ANSWERS = "#logoFlipCard"


@pytest.mark.parametrize("motion", [{}, MOTIONLESS], ids=["motion", "less-motion"])
@pytest.mark.parametrize("size", [LAPTOP, PHONE], ids=["laptop", "phone"])
@pytest.mark.parametrize("path", PAGES)
def test_a_hand_cursor_always_means_a_link_or_button(open_page, path, size, motion):
    page = open_page(path, **size, **motion)
    allowed = "a[href], button" + ("" if motion else ", " + ANSWERS)
    dead = page.evaluate("""allowed => [...document.body.querySelectorAll('*')]
      .filter(e => getComputedStyle(e).cursor === 'pointer' && !e.closest(allowed))
      .map(e => e.tagName + '.' + e.className + '#' + e.id)""", allowed)
    assert dead == []


@pytest.mark.parametrize("section", SECTIONS)
def test_only_cards_that_open_something_lift(open_page, section):
    page = open_page(**LAPTOP)
    show(page, section)
    page.add_style_tag(content="*,*::before,*::after{transition:none!important;animation:none!important}")
    for card in page.locator(f"#{section} :is(.news-item,.pub-item,.demo-card,.student-card)").all():
        card.hover(position={"x": 12, "y": 12})
        lifts = card.evaluate("e => getComputedStyle(e).transform") != "none"
        opens = card.evaluate("""e => { const r = e.getBoundingClientRect();
          return !!document.elementFromPoint(r.x + 12, r.y + 12).closest('a[href]') }""")
        assert lifts == opens, card.inner_text()


def test_whole_card_opens_its_link(open_page):
    page = open_page(**LAPTOP)
    hit = """e => { const r = e.getBoundingClientRect(); const at = (x, y) =>
      document.elementFromPoint(r.x + r.width * x, r.y + r.height * y).closest('a')?.href;
      return [at(.05, .5), at(.5, .5), at(.95, .9)] }"""
    for card in page.locator(".news-item:has(a)").all():
        card.scroll_into_view_if_needed()
        assert set(card.evaluate(hit)) == {card.locator("a").get_attribute("href")}
    show(page, "demos")
    for card in page.locator(".demo-card").all():
        links = card.locator(".demo-link")
        assert set(card.evaluate(hit)[:2]) == {links.first.get_attribute("href")}
        for link in links.all():  # every link keeps its own spot
            assert link.evaluate("""e => { const r = e.getBoundingClientRect();
              return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2).closest('a') === e }""")


def test_paper_titles_open_the_paper(open_page):
    page = open_page(**LAPTOP)
    show(page, "publications")
    for paper in page.locator(".pub-item").all():
        assert paper.locator(".pub-title a").get_attribute("href") == \
            paper.locator(".pub-link", has_text="Paper").get_attribute("href")


def test_logo_turns_on_every_click(open_page):
    page = open_page(**LAPTOP)
    for _ in range(2):
        page.click("#logoFlipCard")
        page.wait_for_selector("#logoFlipCard.flipped", timeout=500)
        page.wait_for_selector("#logoFlipCard:not(.flipped):not(.flipping-back)", timeout=8000)
        page.wait_for_timeout(100)


def test_sponsors_have_no_confetti(open_page):
    page = open_page(**LAPTOP)
    show(page, "sponsors")
    page.click("#sponsorsHeader", position={"x": 500, "y": 20})
    page.wait_for_timeout(300)
    assert page.locator("canvas, .confetti-emoji").count() == 0


def test_logo_sounds_are_short(open_page):
    page = open_page(**LAPTOP)
    page.evaluate("""() => { window.ends = [];
      const note = proto => { const stop = proto.stop; proto.stop = function (t) { ends.push(t - this.context.currentTime); return stop.call(this, t); }; };
      note(AudioScheduledSourceNode.prototype); }""")
    page.click("#logoFlipCard")
    page.wait_for_selector("#logoFlipCard.flipping-back", timeout=5000)
    page.wait_for_selector("#logoFlipCard:not(.flipped):not(.flipping-back)", timeout=8000)
    ends = page.evaluate("ends")
    assert len(ends) >= 8 and max(ends) <= 0.7, ends


@pytest.mark.parametrize("section", ["publications", "demos", "students", "sponsors"])
def test_line_under_each_section_leads_home(open_page, section):
    page = open_page(**LAPTOP)
    show(page, section)
    page.click(f"#{section} .section-footer-link")
    assert page.locator("#about").is_visible() and not page.locator(f"#{section}").is_visible()
    assert page.evaluate("document.activeElement.closest('#about') !== null")


def test_name_at_the_top_of_a_phone_leads_to_the_top(open_page):
    page = open_page(**PHONE)
    show(page, "students")
    assert page.evaluate("scrollY") > 400
    page.click(".mob-topbar-title")
    page.wait_for_function("scrollY === 0")


@pytest.mark.parametrize("copying", ["works", "refused", "missing"])
@pytest.mark.parametrize("size", [LAPTOP, PHONE], ids=["laptop", "phone"])
@pytest.mark.parametrize("path", PAGES)
def test_email_links_say_something_without_an_email_app(open_page, path, size, copying):
    page = open_page(path, **size)
    page.evaluate("""how => {
      window.copied = null;
      const clipboard = { writeText: t => how === 'works' ? (window.copied = t, Promise.resolve()) : Promise.reject() };
      Object.defineProperty(navigator, 'clipboard', { value: how === 'missing' ? undefined : clipboard, configurable: true });
      addEventListener('click', e => { if (e.target.closest('a[href^="mailto:"]')) e.preventDefault(); });
    }""", copying)
    for link in page.locator('a[href^="mailto:"]').all():
        if not link.is_visible():
            continue
        link.click()
        note = page.locator(".mail-note", has_text="ritesh@cse.iitkgp.ac.in")
        note.wait_for(timeout=1000)
        assert ("copied" in note.inner_text()) == (copying == "works")
        box = note.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= size["width"]
        bar = page.locator("#mob-section-nav")
        if bar.count() and bar.is_visible():
            assert box["y"] + box["height"] <= bar.bounding_box()["y"]
