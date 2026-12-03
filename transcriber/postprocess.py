"""Turn Whisper's short segments into readable paragraphs."""

from .text import normalize_urdu


def merge_segments(segments: list[dict], max_gap: float = 3.0, max_chars: int = 400) -> list[dict]:
    """Join consecutive segments into paragraphs.

    A new paragraph starts when there is a pause longer than `max_gap` seconds, when the
    paragraph would grow past `max_chars`, or when the speaker changes.
    """
    paragraphs: list[dict] = []
    for seg in segments:
        text = seg["text"].strip()
        if not text:
            continue
        cur = paragraphs[-1] if paragraphs else None
        if (
            cur is not None
            and seg["start"] - cur["end"] <= max_gap
            and len(cur["text"]) + 1 + len(text) <= max_chars
            and seg.get("speaker") == cur.get("speaker")
        ):
            cur["text"] += " " + text
            cur["end"] = seg["end"]
        else:
            paragraphs.append({"start": seg["start"], "end": seg["end"], "text": text, "speaker": seg.get("speaker")})
    return paragraphs


def clean_segments(segments: list[dict], normalize: bool = True) -> list[dict]:
    out = []
    for seg in segments:
        text = normalize_urdu(seg["text"]) if normalize else seg["text"].strip()
        if text:
            out.append({**seg, "text": text})
    return out
