import os
import time

from transcriber import audio


def test_converted_file_is_reused_only_when_newer(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(audio, "require_ffmpeg", lambda: None)
    monkeypatch.setattr(audio.subprocess, "run", lambda cmd, check: calls.append(cmd) or open(cmd[-1], "wb").close())

    src = tmp_path / "talk.mp3"
    src.write_bytes(b"audio")
    out = audio.to_wav_16k_mono(src, tmp_path / "audio")
    assert out.name == "talk.16k.wav" and len(calls) == 1

    audio.to_wav_16k_mono(src, tmp_path / "audio")
    assert len(calls) == 1  # reused

    later = time.time() + 10
    os.utime(src, (later, later))  # source edited after conversion
    audio.to_wav_16k_mono(src, tmp_path / "audio")
    assert len(calls) == 2
