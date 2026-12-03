import json
import re

from transcriber.viewer import describe, to_html, write_html

PARAS = [
    {"start": 0.0, "end": 4.2, "text": "السلام علیکم", "speaker": "SPEAKER_00"},
    {"start": 5.0, "end": 9.5, "text": "یہ </script><b>ٹیسٹ</b> __TITLE__ ہے", "speaker": "SPEAKER_01"},
]


def embedded_data(html: str) -> list[dict]:
    raw = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    return json.loads(raw)


def test_transcript_is_embedded_as_json_and_cannot_break_out():
    html = to_html(PARAS, "audio/talk.16k.wav", title="Talk <1>")
    assert "</script><b>" not in html  # escaped, so it can't close the data block
    assert embedded_data(html)[1]["text"] == PARAS[1]["text"]
    assert "<title>Talk &lt;1&gt;</title>" in html
    assert 'src="audio/talk.16k.wav"' in html
    assert "__TITLE__ ہے" in html  # placeholders inside the transcript are left alone


def test_relative_audio_path_with_spaces(tmp_path):
    out = tmp_path / "outputs"
    (out / "audio").mkdir(parents=True)
    wav = out / "audio" / "Lecture 1.5.16k.wav"
    wav.write_bytes(b"")
    path = write_html(PARAS, out / "Lecture 1.5.html", wav, title="t")
    assert 'src="audio/Lecture%201.5.16k.wav"' in path.read_text(encoding="utf-8")


def test_describe():
    text = describe({"model": "large-v3", "speakers": 2}, PARAS)
    assert text == "00:00:09 long · 2 paragraphs · Whisper large-v3 · 2 speakers"
