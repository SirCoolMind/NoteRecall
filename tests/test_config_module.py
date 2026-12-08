"""Direct interface tests for deep config.py (no HTTP server)."""

from noterecall.system import config


def test_update_validates_masks_and_preserves_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")

    view, watch_changed = config.update({
        "engine": "gemini",
        "device": "invalid",
        "default_speakers": "4",
        "gemini_api_key": "AIzaSy-secret-key-1234",
        "watch_folder": "C:/recordings",
    })
    assert watch_changed is True
    assert view["engine"] == "gemini"
    assert view["device"] == "auto"  # invalid value ignored
    assert view["default_speakers"] == 4
    assert "gemini_api_key" not in view
    assert view["has_key"] is True
    assert view["gemini_api_key_masked"] == "…1234"

    # Echoing the masked value back keeps the real stored key
    view2, watch_changed2 = config.update({
        "gemini_api_key": view["gemini_api_key_masked"],
        "watch_folder": "C:/recordings",
    })
    assert watch_changed2 is False
    assert config.load()["gemini_api_key"] == "AIzaSy-secret-key-1234"
    assert config.resolve_secret({"gemini_api_key": "…1234"}, "gemini_api_key") == "AIzaSy-secret-key-1234"
    assert view2["has_key"] is True
