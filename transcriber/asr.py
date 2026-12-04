"""Speech recognition with faster-whisper (Whisper running on CTranslate2)."""

import time
from dataclasses import dataclass, field

from . import log
from .audio import load_audio


@dataclass
class ASRSettings:
    model: str = "large-v3"
    device: str = "cpu"
    compute_type: str = "int8"
    language: str = "ur"
    beam_size: int = 5
    best_of: int = 5
    vad_filter: bool = True
    vad_min_silence_ms: int = 700
    condition_on_previous_text: bool = False
    word_timestamps: bool = False
    initial_prompt: str | None = None
    extra: dict = field(default_factory=dict)


def load_model(settings: ASRSettings):
    from faster_whisper import WhisperModel

    log.info(f"Loading Whisper {settings.model} ({settings.device}, {settings.compute_type})")
    return WhisperModel(settings.model, device=settings.device, compute_type=settings.compute_type)


def transcribe(model, audio_path: str, settings: ASRSettings, show_progress: bool = True) -> tuple[list[dict], dict]:
    """Transcribe one file. Returns (segments, info) where each segment is {start, end, text, speaker}."""
    started = time.perf_counter()
    segments_iter, info = model.transcribe(
        load_audio(audio_path),
        language=settings.language,
        beam_size=settings.beam_size,
        best_of=settings.best_of,
        vad_filter=settings.vad_filter,
        vad_parameters={"min_silence_duration_ms": settings.vad_min_silence_ms},
        condition_on_previous_text=settings.condition_on_previous_text,
        word_timestamps=settings.word_timestamps,
        initial_prompt=settings.initial_prompt,
        **settings.extra,
    )

    duration = float(getattr(info, "duration", 0) or 0)
    segments, last_pct = [], -10
    for seg in segments_iter:  # a generator: decoding happens as we iterate
        segments.append({"start": float(seg.start), "end": float(seg.end), "text": seg.text.strip(), "speaker": None})
        if show_progress and duration:
            pct = int(100 * seg.end / duration)
            if pct >= last_pct + 10:
                last_pct = pct - pct % 10
                log.info(f"  {min(pct, 100):3d}% transcribed")

    elapsed = time.perf_counter() - started
    meta = {
        "engine": "faster-whisper",
        "model": settings.model,
        "language": getattr(info, "language", settings.language),
        "duration": duration,
        "seconds_taken": round(elapsed, 1),
        "real_time_factor": round(elapsed / duration, 3) if duration else None,
    }
    return segments, meta
