"""Direct interface tests for setup_env (check states, canonical URLs, payload)."""

from noterecall.system import config
from noterecall.system import installer
from noterecall.system import setup_env


def test_check_state_matches_installer_needed():
    assert setup_env.check_state(True, "local", "local") == "ok"
    assert setup_env.check_state(False, "always", "gemini") == "missing"
    assert setup_env.check_state(False, "speakers", "local") == "missing"
    assert setup_env.check_state(False, "speakers", "qwen3") == "missing"
    assert setup_env.check_state(False, "speakers", "gemini") == "not_needed"
    assert setup_env.check_state(False, "optional", "local") == "optional"


def test_fixes_reuse_installer_canonical_urls():
    f = setup_env.fixes(dict(config.DEFAULTS))
    assert installer.SEG_URL in f["seg_model"]["windows"][0]["cmd"]
    assert installer.SEG_URL in f["seg_model"]["linux"][0]["cmd"]
    assert installer.EMB_URL in f["emb_model"]["windows"][0]["cmd"]
    assert installer.EMB_URL in f["emb_model"]["linux"][0]["cmd"]
