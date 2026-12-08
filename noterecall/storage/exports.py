"""All meeting export formats: TXT, Markdown, SubRip (SRT), WebVTT, Word (.docx), and printable HTML.

The Word file is written by hand (a .docx is a zip of a few XML parts), so there is no new
dependency. The summary markdown is read into simple blocks: headings, paragraphs, bullets
and table rows. That is all the summary styles produce.
"""

import io
import re
import zipfile
from html import escape as html_escape
from xml.sax.saxutils import escape as xml_escape

from noterecall.pipeline import timing

EXPORT_LABELS = {
    "en": {"summary": "Summary", "transcript": "Transcript", "min": "min"},
    "ms": {"summary": "Ringkasan", "transcript": "Transkrip", "min": "min"},
}


def safe_filename(title: str) -> str:
    return "".join(c if c.isalnum() or c in " -_" else "_" for c in title)[:60].strip() or "meeting"


def ts(sec: float, sep: str = ".") -> str:
    """00:01:02.345 (WebVTT) or with ',' (SubRip)."""
    sec = max(0.0, float(sec))
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def clock(sec: float) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------- plain text / Markdown / SubRip

def srt(segments: list[dict], label) -> str:
    """SubRip subtitles with comma millisecond separator."""
    lines = []
    for i, s in enumerate(segments, 1):
        lines += [str(i), f"{ts(s['start'], ',')} --> {ts(timing.spoken_end(s), ',')}",
                  f"[{label(s['speaker'])}] {s['text']}", ""]
    return "\n".join(lines)


def markdown(title: str, created: str, duration: float, summary: str,
             segments: list[dict], label) -> str:
    lines = [f"# {title}", f"_{created} · {duration / 60:.0f} min_",
             "", "## Summary", summary, "", "## Transcript", ""]
    for s in segments:
        lines.append(f"**[{clock(s['start'])}] {label(s['speaker'])}:** {s['text']}")
        lines.append("")
    return "\n".join(lines)


def text(title: str, created: str, segments: list[dict], label) -> str:
    lines = [title, created, "=" * 40, ""]
    for s in segments:
        lines.append(f"[{clock(s['start'])}] {label(s['speaker'])}: {s['text']}")
    return "\n".join(lines)


# ---------------------------------------------------------------- WebVTT

def vtt(segments: list[dict], label) -> str:
    """label(speaker) -> name. Each cue carries a <v Name> voice tag, which players show."""
    out = ["WEBVTT", ""]
    for s in segments:
        name = label(s["speaker"]).replace(">", "")
        text = s["text"].replace("-->", "->")
        out += [f"{ts(s['start'])} --> {ts(timing.spoken_end(s))}", f"<v {name}>{text}", ""]
    return "\n".join(out)


# ---------------------------------------------------------------- summary markdown -> blocks

_BOLD = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")


def runs(text: str) -> list[tuple[str, bool]]:
    """'a **b** c' -> [("a ", False), ("b", True), (" c", False)]; other marks are dropped."""
    out, last = [], 0
    for m in _BOLD.finditer(text):
        if m.start() > last:
            out.append((text[last:m.start()], False))
        out.append((m.group(1) or m.group(2), True))
        last = m.end()
    if last < len(text):
        out.append((text[last:], False))
    return [(re.sub(r"(?<!\w)[*_`]+|[*_`]+(?!\w)", "", t), b) for t, b in out if t]


def blocks(md: str) -> list[tuple[str, str]]:
    """[(kind, text)] with kind h1 | h2 | p | li | row. Table separator rows are dropped."""
    out = []
    for raw in (md or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            out.append(("row", " | ".join(cells)))
        elif m := re.match(r"(#{1,6})\s+(.*)", line):
            out.append(("h1" if len(m.group(1)) == 1 else "h2", m.group(2)))
        elif m := re.match(r"[-*+]\s+\[( |x|X)\]\s+(.*)", line):
            out.append(("li", ("☑ " if m.group(1).strip() else "☐ ") + m.group(2)))
        elif m := re.match(r"(?:[-*+]|\d+[.)])\s+(.*)", line):
            out.append(("li", m.group(1)))
        elif line.startswith(">"):
            out.append(("p", line.lstrip("> ")))
        else:
            out.append(("p", line))
    return out


# ---------------------------------------------------------------- Word (.docx)

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""


def _style(sid: str, name: str, size: int, bold: bool = False, color: str = "", before: int = 0,
           after: int = 120, indent: int = 0) -> str:
    rpr = f'<w:sz w:val="{size}"/>' + ("<w:b/>" if bold else "") + (f'<w:color w:val="{color}"/>' if color else "")
    ind = f'<w:ind w:left="{indent}" w:hanging="{indent // 2}"/>' if indent else ""
    return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/>'
            f'<w:qFormat/><w:pPr><w:spacing w:before="{before}" w:after="{after}"/>{ind}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')


_STYLES = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {_W}>'
           '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
           '<w:sz w:val="22"/><w:lang w:val="ms-MY"/></w:rPr></w:rPrDefault>'
           '<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
           '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
           + _style("Title", "Title", 40, True, "12306B", after=60)
           + _style("Subtitle", "Subtitle", 20, False, "4A5670", after=240)
           + _style("Heading1", "heading 1", 30, True, "12306B", before=360)
           + _style("Heading2", "heading 2", 24, True, "12306B", before=240)
           + _style("ListBullet", "List Bullet", 22, indent=360)
           + _style("Line", "Transcript Line", 21, after=80)
           + "</w:styles>")


def _p(text_runs, style: str = "", prefix: str = "") -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    parts = ([(prefix, False)] if prefix else []) + list(text_runs)
    body = "".join(f'<w:r>{"<w:rPr><w:b/></w:rPr>" if b else ""}<w:t xml:space="preserve">{xml_escape(t)}</w:t></w:r>'
                   for t, b in parts)
    return f"<w:p>{ppr}{body}</w:p>"


def docx(title: str, subtitle: str, summary_md: str, lines: list[tuple[str, str, str]],
         labels: dict) -> bytes:
    """lines: [(clock, speaker, text)]. labels: {"summary", "transcript"} headings in the UI language."""
    body = [_p([(title, False)], "Title"), _p([(subtitle, False)], "Subtitle")]
    if (summary_md or "").strip():
        body.append(_p([(labels["summary"], False)], "Heading1"))
        for kind, text in blocks(summary_md):
            if kind == "h1" or kind == "h2":
                body.append(_p(runs(text), "Heading2"))
            elif kind == "li":
                body.append(_p(runs(text), "ListBullet", "•\t"))
            else:
                body.append(_p(runs(text)))
    body.append(_p([(labels["transcript"], False)], "Heading1"))
    for at, who, text in lines:
        body.append(_p([(f"[{at}] ", False), (f"{who}: ", True), (text, False)], "Line"))
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_W}><w:body>'
                + "".join(body)
                + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                  '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/>'
                  "</w:sectPr></w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", _STYLES)
    return buf.getvalue()


# ---------------------------------------------------------------- printable page (Print -> Save as PDF)

def _html_runs(text: str) -> str:
    return "".join(f"<strong>{html_escape(t)}</strong>" if b else html_escape(t) for t, b in runs(text))


def html(title: str, subtitle: str, summary_md: str, lines: list[tuple[str, str, str]],
         labels: dict, lang: str = "en", auto_print: bool = False) -> str:
    """A self-contained page sized for A4. Everything is escaped; no outside assets."""
    parts, open_list, open_table = [], False, False

    def close():
        nonlocal open_list, open_table
        if open_list:
            parts.append("</ul>")
        if open_table:
            parts.append("</table>")
        open_list = open_table = False

    for kind, text in blocks(summary_md):
        if kind == "li":
            if open_table:
                close()
            if not open_list:
                parts.append("<ul>")
                open_list = True
            parts.append(f"<li>{_html_runs(text)}</li>")
        elif kind == "row":
            if open_list:
                close()
            if not open_table:
                parts.append("<table>")
                open_table = True
            parts.append("<tr>" + "".join(f"<td>{_html_runs(c)}</td>" for c in text.split(" | ")) + "</tr>")
        else:
            close()
            tag = "h3" if kind in ("h1", "h2") else "p"
            parts.append(f"<{tag}>{_html_runs(text)}</{tag}>")
    close()
    summary_html = "\n".join(parts)
    transcript_html = "\n".join(
        f'<p class="line"><span class="at">{html_escape(at)}</span> <b>{html_escape(who)}:</b> {html_escape(text)}</p>'
        for at, who, text in lines)
    script = "<script>addEventListener('load', () => setTimeout(() => print(), 200));</script>" if auto_print else ""
    summary_section = (f"<h2>{html_escape(labels['summary'])}</h2>\n{summary_html}" if summary_html else "")
    return f"""<!DOCTYPE html>
<html lang="{html_escape(lang)}">
<head>
<meta charset="utf-8">
<title>{html_escape(title)}</title>
<style>
  @page {{ size: A4; margin: 18mm; }}
  body {{ font: 11pt/1.5 "Segoe UI", system-ui, sans-serif; color: #111a2e; max-width: 46rem; margin: 2rem auto; padding: 0 1rem; }}
  h1 {{ font-size: 20pt; margin: 0 0 .2rem; color: #12306b; }}
  .sub {{ color: #4a5670; margin: 0 0 1.5rem; }}
  h2 {{ font-size: 14pt; color: #12306b; border-bottom: 1px solid #d3d8e2; padding-bottom: .2rem; margin-top: 1.6rem; }}
  h3 {{ font-size: 12pt; margin: 1rem 0 .3rem; }}
  ul {{ padding-left: 1.3rem; }}
  table {{ border-collapse: collapse; width: 100%; margin: .5rem 0; }}
  td {{ border: 1px solid #d3d8e2; padding: .25rem .4rem; vertical-align: top; }}
  tr:first-child td {{ font-weight: 600; background: #f4f5f7; }}
  .line {{ margin: 0 0 .35rem; break-inside: avoid; }}
  .at {{ color: #4a5670; font-variant-numeric: tabular-nums; }}
  @media print {{ body {{ margin: 0; max-width: none; }} }}
</style>
</head>
<body>
<h1>{html_escape(title)}</h1>
<p class="sub">{html_escape(subtitle)}</p>
{summary_section}
<h2>{html_escape(labels['transcript'])}</h2>
{transcript_html}
{script}
</body>
</html>
"""


def render(fmt: str, meta: dict, segments: list[dict], summary: str,
           label, lang: str = "en", auto_print: bool = False) -> tuple[str | bytes, str, dict]:
    """Render any supported export format -> (body, media_type, headers)."""
    title = meta["title"]
    safe = safe_filename(title)
    if fmt in ("docx", "html", "vtt"):
        labels = EXPORT_LABELS.get(lang, EXPORT_LABELS["en"])
        when = meta["created"].replace("T", " ")[:16]
        subtitle = f"{when} · {meta.get('duration', 0) / 60:.0f} {labels['min']}"
        lines = [(clock(s["start"]), label(s["speaker"]), s["text"]) for s in segments]
        if fmt == "vtt":
            return (vtt(segments, label), "text/vtt; charset=utf-8",
                    {"Content-Disposition": f'attachment; filename="{safe}.vtt"'})
        if fmt == "docx":
            return (docx(title, subtitle, summary, lines, labels),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    {"Content-Disposition": f'attachment; filename="{safe}.docx"'})
        page = html(title, subtitle, summary, lines, labels,
                    lang if lang in EXPORT_LABELS else "en", auto_print=auto_print)
        headers = {} if auto_print else {"Content-Disposition": f'attachment; filename="{safe}.html"'}
        return page, "text/html; charset=utf-8", headers

    if fmt == "srt":
        body, ext = srt(segments, label), "srt"
    elif fmt == "md":
        body, ext = markdown(title, meta["created"], meta.get("duration", 0), summary, segments, label), "md"
    else:
        body, ext = text(title, meta["created"], segments, label), "txt"
    return body, "text/plain; charset=utf-8", {"Content-Disposition": f'attachment; filename="{safe}.{ext}"'}
