"""Write transcripts as plain text, SRT subtitles and right-to-left Word documents."""

import math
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


def split_long_segment(seg: dict, max_chars: int = 84, max_seconds: float = 7.0) -> list[dict]:
    """Split a segment that is too long to read as one caption into several, at word boundaries.

    Whisper sometimes returns a whole 30-second window as one segment, especially on speech with few pauses.
    Times for the pieces are spread in proportion to their length in characters, which is close enough for
    captions; exact word times would need word_timestamps, which roughly doubles decoding time on a CPU.
    """
    words = seg["text"].split()
    duration = max(seg["end"] - seg["start"], 0.0)
    pieces = max(math.ceil(len(seg["text"]) / max_chars), math.ceil(duration / max_seconds), 1)
    pieces = min(pieces, len(words)) or 1
    if pieces == 1:
        return [seg]

    # Balanced split: each word goes to the piece its midpoint falls in. If a piece still ends up over the
    # limits (one long word can tip it over), try again with one more piece.
    while True:
        target = len(seg["text"]) / pieces
        groups: list[list[str]] = [[] for _ in range(pieces)]
        pos = 0
        for word in words:
            groups[min(int((pos + len(word) / 2) / target), pieces - 1)].append(word)
            pos += len(word) + 1
        groups = [g for g in groups if g]
        cues = _timed(seg, groups, duration)
        if pieces >= len(words) or all(len(c["text"]) <= max_chars and c["end"] - c["start"] <= max_seconds for c in cues):
            return cues
        pieces += 1


def _timed(seg: dict, groups: list[list[str]], duration: float) -> list[dict]:
    """Give each group of words a share of the segment's time, in proportion to its length in characters."""
    total = sum(len(" ".join(g)) for g in groups)
    out, start, done = [], seg["start"], 0
    for i, g in enumerate(groups):
        text = " ".join(g)
        done += len(text)
        end = seg["end"] if i == len(groups) - 1 else seg["start"] + duration * done / total
        out.append({**seg, "start": start, "end": end, "text": text})
        start = end
    return out


def to_srt(segments: list[dict], max_chars: int = 84, max_seconds: float = 7.0) -> str:
    """SRT from Whisper's segments. Segments too long to read in one go are split into several captions,
    and each caption is wrapped onto at most two lines."""
    entries = []
    cues = [cue for seg in segments for cue in split_long_segment(seg, max_chars, max_seconds)]
    for i, seg in enumerate(cues, start=1):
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


URDU_FONT = "Jameel Noori Nastaleeq"  # Word falls back to its default if it isn't installed


def _set_urdu_font(style, size_pt: int) -> None:
    """Set the font and size Word uses for Urdu.

    Word draws Arabic-script text with the complex-script ("cs") font and size, not the normal
    ones, so setting style.font.name and style.font.size alone leaves Urdu in the default font.
    """
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    r_pr = style.element.get_or_add_rPr()
    r_pr.get_or_add_rFonts().set(qn("w:cs"), URDU_FONT)
    sz_cs = r_pr.find(qn("w:szCs"))
    if sz_cs is None:
        sz_cs = OxmlElement("w:szCs")
        r_pr.append(sz_cs)
    sz_cs.set(qn("w:val"), str(size_pt * 2))  # measured in half-points


_AFTER_BIDI = (
    "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
    "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
    "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
)  # fmt: skip


def _make_rtl(paragraph) -> None:
    """Mark a paragraph and its runs as right-to-left so Word lays out Urdu correctly.

    No explicit alignment is set: a right-to-left paragraph already starts on the right.
    """
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    p_pr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    # The schema fixes the order of paragraph properties; w:bidi goes before all of these.
    p_pr.insert_element_before(bidi, *_AFTER_BIDI)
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
    style.font.name = URDU_FONT
    style.font.size = Pt(14)
    _set_urdu_font(style, 14)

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
            _make_rtl(body)

    doc.save(str(path))
    return path
