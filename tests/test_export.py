import docx
from docx.oxml.ns import qn

from transcriber.export import _make_rtl, split_long_segment, timestamp, to_srt, to_txt, write_docx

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
    seg = [{"start": 0, "end": 5, "text": " ".join(["لفظ"] * 20), "speaker": None}]
    lines = to_srt(seg).strip().splitlines()[2:]
    assert len(lines) == 2


def test_a_30_second_segment_becomes_several_captions():
    words = [f"لفظ{i}" for i in range(60)]
    seg = {"start": 10.0, "end": 40.0, "text": " ".join(words), "speaker": "SPEAKER_01"}
    cues = split_long_segment(seg)
    assert len(cues) >= 5  # at least one caption per 7 seconds
    assert all(len(c["text"]) <= 84 and c["end"] - c["start"] <= 7.0 + 1e-9 for c in cues)
    assert " ".join(c["text"] for c in cues) == seg["text"]  # nothing lost or reordered
    assert cues[0]["start"] == 10.0 and abs(cues[-1]["end"] - 40.0) < 1e-9
    assert all(a["end"] == b["start"] for a, b in zip(cues, cues[1:]))
    assert all(c["speaker"] == "SPEAKER_01" for c in cues)

    blocks = to_srt([seg]).strip().split("\n\n")
    assert len(blocks) == len(cues)
    assert all(len(b.splitlines()) <= 4 for b in blocks)  # number, times, at most two lines of text


def test_short_segments_are_left_alone():
    assert split_long_segment(PARAS[0]) == [PARAS[0]]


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
