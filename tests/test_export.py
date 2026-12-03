import docx

from transcriber.export import timestamp, to_srt, to_txt, write_docx

PARAS = [
    {"start": 0.0, "end": 3.5, "text": "السلام علیکم", "speaker": "SPEAKER_00"},
    {"start": 3661.25, "end": 3665.0, "text": "شکریہ", "speaker": None},
]


def test_timestamp():
    assert timestamp(0) == "00:00:00,000"
    assert timestamp(3661.25) == "01:01:01,250"
    assert timestamp(59.9996) == "00:01:00,000"
    assert timestamp(-1) == "00:00:00,000"


def test_srt_format():
    srt = to_srt(PARAS)
    blocks = srt.strip().split("\n\n")
    assert len(blocks) == 2
    assert blocks[0].splitlines()[:2] == ["1", "00:00:00,000 --> 00:00:03,500"]
    assert "SPEAKER_00: السلام علیکم" in blocks[0]
    assert blocks[1].splitlines()[1] == "01:01:01,250 --> 01:01:05,000"


def test_long_srt_lines_are_wrapped():
    long = [{"start": 0, "end": 5, "text": " ".join(["لفظ"] * 30), "speaker": None}]
    lines = to_srt(long).strip().splitlines()[2:]
    assert len(lines) == 2


def test_txt_contains_times_and_speakers():
    txt = to_txt(PARAS)
    assert "[00:00:00 - 00:00:03] SPEAKER_00: السلام علیکم" in txt
    assert "[01:01:01 - 01:01:05] شکریہ" in txt


def test_docx_is_right_to_left(tmp_path):
    path = write_docx(PARAS, tmp_path / "t.docx", title="Test")
    doc = docx.Document(str(path))
    body = [p for p in doc.paragraphs if p.text == "السلام علیکم"][0]
    assert body._p.pPr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi") is not None
