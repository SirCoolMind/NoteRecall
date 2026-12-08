"""Extra download formats: WebVTT, Word (.docx) and the printable page."""

import io
import zipfile
from xml.dom import minidom

from noterecall.storage import exports
from test_corrections import seed

SUMMARY = """## Ringkasan / Overview
Bajet **diluluskan**.

## Tindakan / Action Items
- [ ] Hantar laporan — Ravi
- Semak kontrak

| Tindakan | Pegawai |
|---|---|
| Laporan | Ravi |
"""


def test_timestamps():
    assert exports.ts(3723.4567) == "01:02:03.457"
    assert exports.ts(1.9996, ",") == "00:00:02,000"
    assert exports.clock(65) == "01:05" and exports.clock(3723) == "01:02:03"


def test_blocks_read_headings_lists_checkboxes_and_tables():
    got = exports.blocks(SUMMARY)
    assert got[0] == ("h2", "Ringkasan / Overview")
    assert ("li", "☐ Hantar laporan — Ravi") in got and ("li", "Semak kontrak") in got
    assert ("row", "Tindakan | Pegawai") in got and ("row", "Laporan | Ravi") in got
    assert not any(t.startswith("---") for _, t in got)
    assert exports.runs("Bajet **diluluskan**.") == [("Bajet ", False), ("diluluskan", True), (".", False)]


def test_vtt_route(client, data_dir):
    mid = seed(data_dir, names={"0": "Aisyah"})
    r = client.get(f"/api/meetings/{mid}/export?format=vtt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/vtt")
    assert r.text.startswith("WEBVTT\n\n00:00:00.000 --> ")
    assert "<v Aisyah>" in r.text and 'filename="Standup.vtt"' in r.headers["content-disposition"]


def test_docx_route_is_a_valid_word_file(client, data_dir):
    mid = seed(data_dir, names={"0": "Aisyah"})
    (data_dir / mid / "summary.md").write_text(SUMMARY, encoding="utf-8")
    r = client.get(f"/api/meetings/{mid}/export?format=docx&lang=ms")
    assert r.status_code == 200 and r.headers["content-type"].endswith("wordprocessingml.document")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml"} <= set(z.namelist())
    for name in z.namelist():
        minidom.parseString(z.read(name))      # every part is well-formed XML
    doc = z.read("word/document.xml").decode("utf-8")
    assert "Ringkasan" in doc and "Transkrip" in doc and "Aisyah: " in doc and "diluluskan" in doc


def test_html_route_escapes_and_can_print(client, data_dir):
    mid = seed(data_dir, names={"0": "<script>x</script>"})
    (data_dir / mid / "summary.md").write_text(SUMMARY, encoding="utf-8")
    r = client.get(f"/api/meetings/{mid}/export?format=html")
    assert "attachment" in r.headers["content-disposition"]
    assert "<script>x</script>" not in r.text and "&lt;script&gt;" in r.text
    assert "<table>" in r.text and "<strong>diluluskan</strong>" in r.text and "print()" not in r.text
    shown = client.get(f"/api/meetings/{mid}/export?format=html&print=1")
    assert "content-disposition" not in shown.headers and "print()" in shown.text


def test_old_formats_still_work(client, data_dir):
    mid = seed(data_dir)
    for fmt in ("txt", "md", "srt"):
        assert client.get(f"/api/meetings/{mid}/export?format={fmt}").status_code == 200
