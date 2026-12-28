"""The things visitors do on the home page: filter papers, open Scholar, pause the sponsors, and so on."""
import pytest

from conftest import settle, show

SCHOLAR = "https://scholar.google.com/citations?user=6FE__csAAAAJ&hl=en"
devices = pytest.mark.parametrize("device", [(1280, 800, False), (820, 1180, True), (390, 844, True)], ids=["desktop", "ipad", "iphone"])


@devices
def test_filter_papers(open_page, device):
    page = open_page("/", *device)
    show(page, "publications")
    topics = page.locator(".pub-item").evaluate_all("all => all.map(e => e.dataset.topics.split(' '))")
    assert len(topics) >= 5
    for button in page.locator(".pub-btn").all():
        topic = button.get_attribute("data-filter")
        button.click()
        expected = len(topics) if topic == "all" else sum(topic in t for t in topics)
        assert expected > 0, f"no paper under {button.inner_text()}"
        shown = [p for p in page.locator(".pub-item").all() if p.is_visible()]
        assert len(shown) == expected
        assert all(topic == "all" or topic in p.get_attribute("data-topics").split() for p in shown)
        assert page.locator(".pub-btn[aria-pressed=true]").all_inner_texts() == [button.inner_text()]
        noun = "publication" if expected == 1 else "publications"
        assert page.inner_text("#pubStatus") == f"{expected} {noun} shown", "screen readers hear the result"


def test_every_paper_has_its_links(open_page):
    page = open_page("/")
    show(page, "publications")
    for paper in page.locator(".pub-item").all():
        title = paper.locator(".pub-title").inner_text()
        links = paper.locator(".pub-link").all()
        assert links, title
        for link in links:
            assert link.get_attribute("href").startswith("http")
            assert link.get_attribute("aria-label") == f"{link.text_content().strip()}: {title}"


@devices
def test_scholar_pop_up(open_page, device):
    page = open_page("/", *device)
    show(page, "publications")
    pop_up = page.locator("#scholarModal")
    link = page.locator("#scholarLink")

    def close(action):
        link.click()
        assert pop_up.is_visible()
        box = page.locator("#scholarModal .notify-box").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= device[0] and box["y"] >= 0
        action()
        assert not pop_up.is_visible()
        assert link.evaluate("e => e === document.activeElement"), "you return to where you were"
        assert page.locator("[inert]").count() == 0, "the page works again"

    close(lambda: page.click("#scholarCancel"))
    close(lambda: page.keyboard.press("Escape"))
    close(lambda: page.locator("#scholarModal .notify-backdrop").click(position={"x": 5, "y": 5}))


def test_scholar_pop_up_opens_the_right_profile(open_page):
    page = open_page("/")
    page.evaluate("window.open = (...args) => { window._opened = args; }")
    show(page, "publications")
    page.click("#scholarLink")
    page.click("#scholarProceed")
    assert page.evaluate("window._opened") == [SCHOLAR, "_blank", "noopener"]


@devices
def test_sponsors_can_be_paused(open_page, device):
    page = open_page("/", *device)
    show(page, "sponsors")
    place = "document.querySelector('.sponsor-track').getBoundingClientRect().x"
    page.mouse.move(2, 2)

    def moving():
        page.wait_for_timeout(200)
        first = page.evaluate(place)
        page.wait_for_timeout(600)
        return abs(page.evaluate(place) - first) > 2

    assert moving()
    button = page.locator(".marquee-toggle")
    button.click()
    assert button.inner_text().lower() == "resume movement"
    page.mouse.move(2, 2)
    assert not moving()
    button.click()
    assert button.inner_text().lower() == "pause movement"
    page.mouse.move(2, 2)
    assert moving()


def test_software_and_members_are_complete(open_page):
    page = open_page("/")
    show(page, "demos")
    for card in page.locator(".demo-card").all():
        assert card.locator(".demo-name").inner_text() and card.locator(".demo-desc").inner_text()
        assert card.locator("a, button").count(), "each entry has something to open"
    show(page, "students")
    names = page.locator(".student-name").all_inner_texts()
    assert names == sorted(names) and len(names) == len(set(names))
    for card in page.locator(".student-card").all():
        assert card.locator(".student-level").inner_text() and card.locator(".stag").count()


def test_contact_and_work_with_us(open_page):
    page = open_page("/")
    assert page.get_attribute("#contactTopbarLink", "href") == "mailto:ritesh@cse.iitkgp.ac.in"
    page.click(".topbar-link:has-text('Work with us')")
    page.wait_for_url("**/agentic-ai-reliability/")
    page.locator("h1").wait_for()


def test_printing_includes_every_section(open_page):
    page = open_page("/")
    settle(page)
    page.emulate_media(media="print")
    assert all(page.locator(f"#{s}").is_visible() for s in ("about", "publications", "demos", "students", "sponsors"))
    assert not page.locator("#backToTop, #mob-section-nav, .marquee-toggle").filter(visible=True).count()
