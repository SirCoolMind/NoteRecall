"""Your vocabulary: parsing the list, the hint Whisper gets, the Gemini prompt line, and saving it."""

from noterecall.pipeline import vocabulary


def test_terms_split_tidy_and_dedupe():
    text = "Encik Hafizul\n  JKR ,jkr; MyKad\n\n" + "x" * 61 + "\nPutra   jaya"
    assert vocabulary.terms(text) == ["Encik Hafizul", "JKR", "MyKad", "Putra jaya"]
    assert vocabulary.terms("") == [] and vocabulary.terms(None) == []


def test_terms_are_capped():
    many = "\n".join(f"term{i}" for i in range(500))
    assert len(vocabulary.terms(many)) == vocabulary.MAX_TERMS


def test_hint_cuts_at_a_whole_term():
    text = "\n".join("abcdefghij" for _ in range(1)) + "\n" + "\n".join(f"word{i:04d}xxxxx" for i in range(100))
    h = vocabulary.hint(text)
    assert len(h) <= vocabulary.MAX_HINT_CHARS
    assert all(len(t) in (10, 13) for t in h.split(", "))


def test_gemini_line():
    assert vocabulary.gemini_line("") == ""
    assert vocabulary.gemini_line("JKR\nMyKad").endswith("spell them exactly like this: JKR, MyKad")


def test_vocabulary_is_saved(client):
    r = client.post("/api/config", json={"vocabulary": "JKR\nMyKad"}).json()
    assert r["vocabulary"] == "JKR\nMyKad"
