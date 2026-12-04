import docx
from docx.oxml.ns import qn

from transcriber.export import _make_rtl, timestamp, to_srt, to_txt, write_docx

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
    assert body._p.pPr.find(qn("w:bidi")) is not None
    assert all(r._r.rPr.find(qn("w:rtl")) is not None for r in body.runs)


def test_docx_sets_the_complex_script_font_and_size(tmp_path):
    # Word renders Urdu with the "cs" font and size, so those are the ones that matter
    doc = docx.Document(str(write_docx(PARAS, tmp_path / "t.docx")))
    r_pr = doc.styles["Normal"].element.rPr
    assert r_pr.rFonts.get(qn("w:cs")) == "Jameel Noori Nastaleeq"
    assert r_pr.find(qn("w:szCs")).get(qn("w:val")) == "28"


def test_bidi_is_inserted_in_schema_order():
    doc = docx.Document()
    para = doc.add_paragraph("شکریہ")
    para.paragraph_format.space_after = 0  # adds w:spacing, which must come after w:bidi
    _make_rtl(para)
    tags = [child.tag for child in para._p.pPr]
    assert tags.index(qn("w:bidi")) < tags.index(qn("w:spacing"))
