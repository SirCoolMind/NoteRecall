"""Browser checks for the interface designs (Jadual Siaran, Meja, Minit) chosen in Settings -> General.

The choice is an attribute on <html> (absent for the default) remembered in localStorage. Tests that
pick a design themselves use `plain_page`, which has no init script, so the parametrized
`browser_page` fixture cannot overwrite what they stored. The size test uses `browser_page` and so
runs under every design.
"""

import re

import pytest

from test_e2e import browser_page, live_server  # noqa: F401  (fixtures)
from test_e2e import expect, sync_api

pytestmark = pytest.mark.e2e

KEY = "noterecall.design"
TABS = ["General", "Transcription", "Speakers", "Summary", "Setup", "Updates", "About"]


@pytest.fixture
def plain_page():
    try:
        pw = sync_api.sync_playwright().start()
    except Exception as e:  # pragma: no cover
        pytest.skip(f"Playwright unavailable: {e}")
    try:
        browser = pw.chromium.launch()
    except Exception as e:
        pw.stop()
        pytest.skip(f"Chromium not installed (python -m playwright install chromium): {e}")
    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(10_000)
    expect.set_options(timeout=10_000)
    yield page
    context.close()
    browser.close()
    pw.stop()


def open_settings(page):
    page.get_by_role("button", name="Settings", exact=True).click()
    dialog = page.get_by_role("dialog", name="Settings")
    expect(dialog).to_be_visible()
    return dialog


def radio(dialog, name):
    return dialog.get_by_role("radio", name=re.compile(rf"^{name}"))


def stored(page):
    return page.evaluate(f"localStorage.getItem('{KEY}')")


def design_attr(page):
    return page.evaluate("document.documentElement.getAttribute('data-design')")


def test_default_design_is_jadual(live_server, plain_page):  # noqa: F811
    page = plain_page
    page.goto(live_server + "/")
    assert design_attr(page) is None
    assert stored(page) is None
    dialog = open_settings(page)
    expect(radio(dialog, "Jadual Siaran")).to_be_checked()
    expect(radio(dialog, "Meja")).not_to_be_checked()
    expect(radio(dialog, "Minit")).not_to_be_checked()


def test_switching_applies_at_once_without_reload(live_server, plain_page):  # noqa: F811
    page = plain_page
    page.goto(live_server + "/")
    page.evaluate("window.__mark = 1")
    dialog = open_settings(page)

    for label, attr, store in [("Meja", "meja", "meja"), ("Minit", "minit", "minit"),
                               ("Jadual Siaran", None, None)]:
        radio(dialog, label).check()
        expect(radio(dialog, label)).to_be_checked()
        assert design_attr(page) == attr
        assert stored(page) == store
        assert page.evaluate("window.__mark") == 1, "the page reloaded"


def test_choice_is_remembered_after_reload(live_server, plain_page):  # noqa: F811
    page = plain_page
    page.goto(live_server + "/")
    dialog = open_settings(page)
    radio(dialog, "Minit").check()
    expect(radio(dialog, "Minit")).to_be_checked()

    page.reload()
    assert design_attr(page) == "minit"
    # The URL hash (#settings/...) reopens the dialog on reload.
    dialog = page.get_by_role("dialog", name="Settings")
    expect(dialog).to_be_visible()
    expect(radio(dialog, "Minit")).to_be_checked()
    assert design_attr(page) == "minit"


def test_unknown_stored_value_is_ignored(live_server, plain_page):  # noqa: F811
    page = plain_page
    page.goto(live_server + "/")
    page.evaluate(f"localStorage.setItem('{KEY}', 'nonsense')")
    page.reload()
    assert design_attr(page) is None
    dialog = open_settings(page)
    expect(radio(dialog, "Jadual Siaran")).to_be_checked()


def test_design_survives_theme_and_language_changes(live_server, plain_page):  # noqa: F811
    page = plain_page
    page.goto(live_server + "/")
    dialog = open_settings(page)
    radio(dialog, "Meja").check()
    assert design_attr(page) == "meja"

    dialog.get_by_role("radio", name="Dark").check()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    assert design_attr(page) == "meja"
    dialog.get_by_role("radio", name="Light").check()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    assert design_attr(page) == "meja"

    # Language: the Malay labels appear and the design is untouched.
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Bahasa Melayu").click()
    assert design_attr(page) == "meja"
    page.get_by_role("button", name=re.compile("Tetapan")).click()
    dialog = page.get_by_role("dialog", name=re.compile("Tetapan"))
    expect(dialog.get_by_text("Reka bentuk", exact=True)).to_be_visible()
    expect(dialog.get_by_role("radio", name=re.compile(r"^Meja"))).to_be_checked()
    assert design_attr(page) == "meja"

    page.keyboard.press("Escape")
    page.get_by_role("button", name="English").click()
    assert design_attr(page) == "meja"


@pytest.mark.parametrize("viewport", [(1280, 800), (390, 780)], ids=["desktop", "phone"])
def test_settings_modal_keeps_its_size_on_every_tab(live_server, browser_page, viewport):  # noqa: F811
    page = browser_page
    page.set_viewport_size({"width": viewport[0], "height": viewport[1]})
    page.goto(live_server + "/")
    dialog = open_settings(page)
    modal = page.locator("#settings-modal")

    boxes = {}
    for name in TABS:
        dialog.get_by_role("tab", name=name).click()
        expect(dialog.get_by_role("tab", name=name)).to_have_attribute("aria-selected", "true")
        boxes[name] = modal.bounding_box()

    first = boxes[TABS[0]]
    for name, box in boxes.items():
        for k in ("x", "y", "width", "height"):
            assert abs(box[k] - first[k]) <= 1, (
                f"[{page.design} {viewport}] #settings-modal {k} on '{name}' is {box[k]}, "
                f"on '{TABS[0]}' it is {first[k]}")
