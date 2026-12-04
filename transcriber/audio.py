"""Audio preparation with FFmpeg."""

import shutil
import subprocess
from pathlib import Path

from . import log


def require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise SystemExit(
            "FFmpeg was not found on PATH. Install it first:\n"
            "  Windows: winget install --id=Gyan.FFmpeg -e\n"
            "  macOS:   brew install ffmpeg\n"
            "  Linux:   sudo apt install ffmpeg"
        )


def load_audio(path: Path | str, sample_rate: int = 16000):
    """Decode any audio or video file to a mono float32 array at 16 kHz.

    faster-whisper can decode files itself through PyAV, but newer PyAV releases dropped an
    argument it passes to av.open() ("unexpected keyword argument 'metadata_errors'"). Decoding
    with FFmpeg here and handing Whisper the samples keeps the pipeline independent of that.
    """
    import numpy as np

    require_ffmpeg()
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(path),
        "-f", "s16le", "-ac", "1", "-ar", str(sample_rate), "-",
    ]  # fmt: skip
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg could not read {path}: {result.stderr.decode(errors='replace').strip()}")
    return np.frombuffer(result.stdout, np.int16).astype(np.float32) / 32768.0


def to_wav_16k_mono(src: Path, out_dir: Path, overwrite: bool = False) -> Path:
    """Convert any audio/video file to 16 kHz mono WAV, the format Whisper was trained on.

    Doing this once up front avoids decoding a long video repeatedly and makes runs reproducible.
    The converted file is reused on later runs unless the source has changed since or `overwrite` is set.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{src.stem}.16k.wav"
    if dst.exists() and not overwrite and dst.stat().st_mtime >= src.stat().st_mtime:
        log.info(f"Reusing converted audio: {dst.name}")
        return dst

    require_ffmpeg()
    log.info(f"Converting {src.name} to 16 kHz mono WAV")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(dst),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    return dst
