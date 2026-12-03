"""Write transcripts as plain text, SRT subtitles and right-to-left Word documents."""

from pathlib import Path


def timestamp(seconds: float, sep: str = ",") -> str:
    """Seconds -> HH:MM:SS,mmm (SRT style). Use sep="." for a more readable variant."""
    ms = max(0, int(round(seconds * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def _label(item: dict) -> str:
    return f"{item['speaker']}: " if item.get("speaker") else ""


def to_txt(paragraphs: list[dict]) -> str:
    blocks = [f"[{timestamp(p['start'], '.')[:8]} - {timestamp(p['end'], '.')[:8]}] {_label(p)}{p['text']}" for p in paragraphs]
    return "\n\n".join(blocks) + "\n"


def to_srt(segments: list[dict], max_chars: int = 84) -> str:
    """SRT from the original segments. Long segments are wrapped onto two lines so they stay readable on screen."""
    entries = []
    for i, seg in enumerate(segments, start=1):
        text = _label(seg) + seg["text"]
        if len(text) > max_chars // 2:
            words = text.split()
            half = len(text) // 2
            line, rest = [], list(words)
            while rest and len(" ".join(line + rest[:1])) <= half:
                line.append(rest.pop(0))
            if line and rest:
                text = " ".join(line) + "\n" + " ".join(rest)
        entries.append(f"{i}\n{timestamp(seg['start'])} --> {timestamp(seg['end'])}\n{text}\n")
    return "\n".join(entries)


def write_txt(paragraphs: list[dict], path: Path) -> Path:
    path.write_text(to_txt(paragraphs), encoding="utf-8")
    return path


def write_srt(segments: list[dict], path: Path) -> Path:
    path.write_text(to_srt(segments), encoding="utf-8")
    return path


def _make_rtl(paragraph) -> None:
    """Mark a python-docx paragraph and its runs as right-to-left so Word lays out Urdu correctly."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    p_pr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    p_pr.append(bidi)
    for run in paragraph.runs:
        r_pr = run._r.get_or_add_rPr()
        rtl = OxmlElement("w:rtl")
        rtl.set(qn("w:val"), "1")
        r_pr.append(rtl)


def write_docx(paragraphs: list[dict], path: Path, title: str = "Transcript", rtl: bool = True) -> Path:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Jameel Noori Nastaleeq"  # falls back to the system default if not installed
    style.font.size = Pt(14)

    heading = doc.add_heading(title, level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT

    for p in paragraphs:
        meta = doc.add_paragraph()
        stamp = meta.add_run(f"{timestamp(p['start'], '.')[:8]} - {timestamp(p['end'], '.')[:8]}")
        stamp.font.size = Pt(9)
        stamp.font.color.rgb = RGBColor(0x80, 0x80, 0x80)
        if p.get("speaker"):
            who = meta.add_run(f"   {p['speaker']}")
            who.bold = True
            who.font.size = Pt(9)

        body = doc.add_paragraph(p["text"])
        if rtl:
            body.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            _make_rtl(body)

    doc.save(str(path))
    return path
