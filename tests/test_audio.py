import os
import shutil
import subprocess
import time

import numpy as np
import pytest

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


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_load_audio_returns_16k_mono_samples(tmp_path):
    src = tmp_path / "tone.mp3"
    cmd = ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-ac", "2", str(src)]
    subprocess.run(cmd, check=True)

    samples = audio.load_audio(src)
    assert samples.dtype == np.float32 and samples.ndim == 1
    assert abs(len(samples) - 16000) < 1600  # about one second; mp3 adds a little padding
    assert 0.05 < np.abs(samples).max() <= 1.0  # not silence, and scaled to [-1, 1]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_load_audio_reports_unreadable_files(tmp_path):
    bad = tmp_path / "broken.wav"
    bad.write_bytes(b"not audio")
    with pytest.raises(RuntimeError, match="FFmpeg could not read"):
        audio.load_audio(bad)
