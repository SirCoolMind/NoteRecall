"""Optional password for NoteRecall (off by default).

For when the app runs where others can reach it (behind nginx, or HOST=0.0.0.0 on a network).
With a password set, every page and API call needs a sign-in cookie; /login is the only way in.

- The password is stored only as a PBKDF2-SHA256 hash with a random salt (config "password_hash").
- The cookie is an HMAC of a random per-install secret (config "session_secret"), so changing or
  removing the password signs every browser out.
- Five wrong passwords from one address lock it out for a while, and every wrong try waits a moment.
- Forgot it? Stop NoteRecall, delete the "password_hash" line from config.json, start it again.
"""

import hashlib
import hmac
import secrets
import threading
import time

COOKIE = "noterecall_session"
COOKIE_DAYS = 30
ITERATIONS = 240_000
MIN_LENGTH = 6
MAX_FAILS, LOCK_SECONDS, FAIL_DELAY = 5, 60, 0.5

# Reachable without signing in: the sign-in page and what it needs.
OPEN_PATHS = {"/login", "/api/login", "/api/logout"}
OPEN_PREFIXES = ("/static/fonts/", "/static/css/tokens.css")


def hash_password(password: str, salt: str | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        return hmac.compare_digest(hash_password(password, salt, int(iterations)).split("$")[3], digest)
    except (ValueError, AttributeError):
        return False


def session_token(secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), b"noterecall-session-v1", hashlib.sha256).hexdigest()


def valid_session(cookie: str | None, secret: str) -> bool:
    return bool(cookie and secret) and hmac.compare_digest(cookie, session_token(secret))


def is_open(path: str) -> bool:
    return path in OPEN_PATHS or path.startswith(OPEN_PREFIXES)


class Throttle:
    """Wrong-password counting per address."""

    def __init__(self):
        self._fails: dict[str, list] = {}   # address -> [count, locked_until]
        self._lock = threading.Lock()

    def locked_for(self, who: str) -> float:
        with self._lock:
            entry = self._fails.get(who)
            return max(0.0, entry[1] - time.time()) if entry else 0.0

    def failed(self, who: str):
        with self._lock:
            entry = self._fails.setdefault(who, [0, 0.0])
            entry[0] += 1
            if entry[0] >= MAX_FAILS:
                entry[:] = [0, time.time() + LOCK_SECONDS]

    def succeeded(self, who: str):
        with self._lock:
            self._fails.pop(who, None)


LOGIN_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NoteRecall · Sign in</title>
<link rel="stylesheet" href="/static/css/tokens.css">
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: var(--masthead, #12306b);
         font: 400 1.0625rem/1.5 "Barlow", "Segoe UI", system-ui, sans-serif; color: var(--ink, #111a2e); }
  main { width: min(24rem, calc(100vw - 2rem)); background: var(--sheet, #fff); border-radius: 8px; padding: 2rem;
         box-shadow: 0 4px 10px rgb(17 26 46 / .22); }
  h1 { margin: 0 0 .25rem; font: 700 1.875rem/1.15 "Barlow Semi Condensed", "Segoe UI", sans-serif; }
  p { margin: 0 0 1.25rem; color: var(--ink-2, #4a5670); }
  label { display: block; font-weight: 600; margin-bottom: .4rem; }
  input { box-sizing: border-box; width: 100%; min-height: 44px; padding: 0 .75rem; font: inherit; color: inherit;
          background: var(--paper, #f4f5f7); border: 1px solid var(--rule-strong, #aeb7c8); border-radius: 6px; }
  button { margin-top: 1rem; width: 100%; min-height: 44px; border: 0; border-radius: 6px; cursor: pointer;
           font: 700 1.0625rem/1 "Barlow Semi Condensed", "Segoe UI", sans-serif;
           background: var(--action, #12306b); color: var(--on-action, #fff); }
  input:focus-visible, button:focus-visible { outline: 3px solid var(--focus, #f2b632); outline-offset: 2px; }
  .err { margin: 1rem 0 0; color: var(--on-air, #c81e24); font-weight: 600; min-height: 1.5em; }
</style>
</head>
<body>
<main>
  <h1>NoteRecall</h1>
  <p id="lead">Enter the password to continue. · Masukkan kata laluan untuk teruskan.</p>
  <form id="f">
    <label for="pw">Password · Kata laluan</label>
    <input id="pw" name="password" type="password" autocomplete="current-password" required autofocus>
    <button type="submit">Sign in · Log masuk</button>
    <p class="err" id="err" role="alert"></p>
  </form>
</main>
<script>
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = document.getElementById("err");
  err.textContent = "";
  const res = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password: document.getElementById("pw").value }) }).catch(() => null);
  if (res && res.ok) { location.replace("/" + location.hash); return; }
  const wait = res && res.status === 429;
  err.textContent = wait ? "Too many tries. Wait a minute. · Terlalu banyak cubaan. Tunggu seminit."
                         : "Wrong password. · Kata laluan salah.";
  document.getElementById("pw").select();
});
</script>
</body>
</html>
"""
