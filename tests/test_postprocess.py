from transcriber.postprocess import clean_segments, merge_segments


def seg(start, end, text, speaker=None):
    return {"start": start, "end": end, "text": text, "speaker": speaker}


def test_close_segments_are_merged():
    out = merge_segments([seg(0, 2, "ایک"), seg(2.5, 4, "دو"), seg(4.2, 6, "تین")])
    assert len(out) == 1
    assert out[0] == {"start": 0, "end": 6, "text": "ایک دو تین", "speaker": None}


def test_long_pause_starts_new_paragraph():
    out = merge_segments([seg(0, 2, "ایک"), seg(10, 12, "دو")], max_gap=3.0)
    assert [p["text"] for p in out] == ["ایک", "دو"]


def test_paragraph_length_cap():
    out = merge_segments([seg(i, i + 1, "لفظ " * 20) for i in range(10)], max_chars=200)
    assert len(out) > 1
    assert all(len(p["text"]) <= 200 for p in out)


def test_speaker_change_starts_new_paragraph():
    out = merge_segments([seg(0, 1, "سلام", "SPEAKER_00"), seg(1.2, 2, "وعلیکم السلام", "SPEAKER_01")])
    assert [p["speaker"] for p in out] == ["SPEAKER_00", "SPEAKER_01"]


def test_empty_segments_are_dropped():
    assert merge_segments([seg(0, 1, "  "), seg(1, 2, "")]) == []
    assert clean_segments([seg(0, 1, "ـ ")]) == []
