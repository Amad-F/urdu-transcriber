import csv
from pathlib import Path

import pytest

from transcriber import asr, evaluate
from transcriber.asr import ASRSettings


class FakeModel:
    """Stands in for WhisperModel: returns a canned transcript per file."""

    def __init__(self, outputs):
        self.outputs = outputs

    def transcribe(self, path, **kwargs):
        class Seg:
            def __init__(self, text):
                self.start, self.end, self.text = 0.0, 2.0, text

        class Info:
            duration = 2.0
            language = "ur"

        return iter([Seg(self.outputs[Path(path).name])]), Info()


def make_manifest(tmp_path, rows):
    (tmp_path / "audio").mkdir()
    with open(tmp_path / "manifest.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["audio", "text"])
        for name, text in rows:
            (tmp_path / "audio" / name).write_bytes(b"")
            w.writerow([f"audio/{name}", text])
    return tmp_path / "manifest.tsv"


def test_read_manifest(tmp_path):
    m = make_manifest(tmp_path, [("a.wav", "ایک"), ("b.wav", "دو")])
    rows = evaluate.read_manifest(m)
    assert [r[1] for r in rows] == ["ایک", "دو"]
    assert evaluate.read_manifest(m, limit=1)[0][0].name == "a.wav"


def test_manifest_with_missing_audio_fails(tmp_path):
    m = make_manifest(tmp_path, [("a.wav", "ایک")])
    (tmp_path / "audio" / "a.wav").unlink()
    with pytest.raises(SystemExit):
        evaluate.read_manifest(m)


def test_evaluate_model_end_to_end(tmp_path, monkeypatch):
    m = make_manifest(tmp_path, [("a.wav", "میں گھر جا رہا ہوں۔"), ("b.wav", "آپ کیسے ہیں؟")])
    fake = FakeModel({"a.wav": "میں گھر جا رہی", "b.wav": "آپ کیسے ہیں"})
    monkeypatch.setattr(evaluate, "load_model", lambda settings: fake)
    monkeypatch.setattr(asr, "load_audio", lambda path: path)  # the clips are empty files; the fake reads the name

    out = tmp_path / "results.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        result = evaluate.evaluate_model("tiny", evaluate.read_manifest(m), ASRSettings(), csv.writer(f))

    # 2 word errors in the first clip, 0 in the second, 8 reference words in total
    assert result["wer"] == pytest.approx(2 / 8)
    assert result["rtf"] > 0
    assert len(out.read_text(encoding="utf-8").splitlines()) == 2
