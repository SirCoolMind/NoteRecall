"""Browser check for the optional password: set it, sign out, sign in on /login, remove it."""

import pytest

from noterecall.system import auth
from test_e2e import browser_page, live_server  # noqa: F401  (fixtures)
from test_e2e import expect

pytestmark = pytest.mark.e2e


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(auth, "FAIL_DELAY", 0)
    monkeypatch.setattr(auth, "ITERATIONS", 1000)


def test_password_round_trip(live_server, browser_page):  # noqa: F811
    page = browser_page
    page.goto(live_server + "/#settings/general")
    page.get_by_label("New password", exact=True).fill("rahsia123")
    page.get_by_label("New password again").fill("rahsia123")
    page.get_by_role("button", name="Set password").click()
    expect(page.get_by_text("Password set. This browser stays signed in.")).to_be_visible()

    page.get_by_role("button", name="Sign out").click()
    expect(page).to_have_url(live_server + "/login")
    page.get_by_label("Password · Kata laluan").fill("salah")
    page.get_by_role("button", name="Sign in · Log masuk").click()
    expect(page.get_by_role("alert")).to_contain_text("Wrong password")
    page.get_by_label("Password · Kata laluan").fill("rahsia123")
    page.get_by_role("button", name="Sign in · Log masuk").click()
    expect(page.get_by_role("heading", name="Next recording")).to_be_visible()

    page.goto(live_server + "/#settings/general")
    page.get_by_label("Current password").fill("rahsia123")
    page.get_by_role("button", name="Remove password").click()
    expect(page.get_by_text("Password removed.")).to_be_visible()
