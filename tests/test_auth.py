"""Optional password: off by default, then every page and API call needs the sign-in cookie."""

import json

import pytest

from noterecall.system import auth
from noterecall.system import config

TEST_PW = "test-" + "pass-001"
TEST_PW_NEW = "test-" + "pass-002"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(auth, "FAIL_DELAY", 0)
    monkeypatch.setattr(auth, "ITERATIONS", 1000)


def test_hashing_round_trip():
    stored = auth.hash_password(TEST_PW)
    assert stored.startswith("pbkdf2_sha256$") and TEST_PW not in stored
    assert auth.check_password(TEST_PW, stored) and not auth.check_password("wrong", stored)
    assert not auth.check_password("x", "garbage")


def test_off_by_default(client):
    assert client.get("/api/meetings").status_code == 200
    assert client.get("/login", follow_redirects=False).status_code == 303
    assert client.get("/api/config").json()["has_password"] is False


def test_set_sign_in_change_and_remove(client):
    r = client.post("/api/config/password", json={"new": TEST_PW})
    assert r.status_code == 200 and r.json()["has_password"] is True
    assert client.get("/api/meetings").status_code == 200, "the browser that set it stays signed in"

    other = type(client)(client.app)        # a second browser: no cookie
    assert other.get("/api/meetings").status_code == 401
    page = other.get("/", follow_redirects=False)
    assert page.status_code == 303 and page.headers["location"] == "/login"
    assert other.get("/login").status_code == 200
    assert other.get("/static/css/tokens.css").status_code == 200
    assert other.get("/static/js/app.js", follow_redirects=False).status_code == 303
    assert other.post("/api/login", json={"password": "nope"}).status_code == 401
    assert other.post("/api/login", json={"password": TEST_PW}).status_code == 200
    assert other.get("/api/meetings").status_code == 200

    # the stored config never reaches the browser, and the hash is not the password
    cfg = client.get("/api/config").json()
    assert cfg["has_password"] is True and "password_hash" not in cfg and "session_secret" not in cfg
    assert TEST_PW not in config.CONFIG_PATH.read_text(encoding="utf-8")

    # changing needs the current password and signs the other browser out
    assert client.post("/api/config/password", json={"current": "bad", "new": TEST_PW_NEW}).status_code == 403
    assert client.post("/api/config/password", json={"current": TEST_PW, "new": "abc"}).status_code == 400
    assert client.post("/api/config/password", json={"current": TEST_PW, "new": TEST_PW_NEW}).status_code == 200
    assert other.get("/api/meetings").status_code == 401
    assert client.get("/api/meetings").status_code == 200

    # removing it opens everything again
    assert client.post("/api/config/password", json={"current": TEST_PW_NEW, "new": ""}).json()["has_password"] is False
    assert other.get("/api/meetings").status_code == 200


def test_config_post_cannot_set_the_hash(client):
    client.post("/api/config", json={"password_hash": "pbkdf2_sha256$1$00$00", "session_secret": "x"})
    stored = json.loads(config.CONFIG_PATH.read_text(encoding="utf-8"))
    assert not stored.get("password_hash") and not stored.get("session_secret")


def test_too_many_wrong_passwords_lock_out(client):
    client.post("/api/config/password", json={"new": TEST_PW})
    other = type(client)(client.app)
    for _ in range(auth.MAX_FAILS):
        assert other.post("/api/login", json={"password": "nope"}).status_code == 401
    assert other.post("/api/login", json={"password": TEST_PW}).status_code == 429
    client.post("/api/config/password", json={"current": TEST_PW, "new": ""})
    auth_throttle_reset(client)


def auth_throttle_reset(client):
    from noterecall import server
    server.throttle = auth.Throttle()


def test_logout_clears_the_cookie(client):
    client.post("/api/config/password", json={"new": TEST_PW})
    client.post("/api/logout")
    assert client.get("/api/meetings").status_code == 401
    client.post("/api/login", json={"password": TEST_PW})
    client.post("/api/config/password", json={"current": TEST_PW, "new": ""})
