"""Speaker labels with WhisperX (forced alignment) and pyannote (diarization).

Optional: needs `pip install -r requirements-diarization.txt` and a Hugging Face token
with access to the pyannote speaker-diarization models (see README).
"""

import inspect

from . import log


def _diarization_pipeline(token: str, device: str):
    """Create WhisperX's DiarizationPipeline across versions (the import path and token argument have moved)."""
    try:
        from whisperx.diarize import DiarizationPipeline
    except ImportError:
        from whisperx import DiarizationPipeline

    params = inspect.signature(DiarizationPipeline.__init__).parameters
    token_arg = "token" if "token" in params else "use_auth_token"
    return DiarizationPipeline(**{token_arg: token, "device": device})


def transcribe_with_speakers(
    audio_path: str,
    model: str,
    device: str,
    compute_type: str,
    language: str,
    hf_token: str,
    min_speakers: int | None = None,
    max_speakers: int | None = None,
    batch_size: int = 8,
) -> tuple[list[dict], dict]:
    import whisperx

    log.info(f"Loading WhisperX {model}")
    asr = whisperx.load_model(model, device, compute_type=compute_type, language=language)
    audio = whisperx.load_audio(audio_path)

    log.info("Transcribing")
    result = asr.transcribe(audio, batch_size=batch_size, language=language)

    aligned = False
    try:
        log.info("Aligning words to the audio")
        align_model, metadata = whisperx.load_align_model(language_code=language, device=device)
        result = whisperx.align(result["segments"], align_model, metadata, audio, device, return_char_alignments=False)
        aligned = True
    except Exception as exc:  # no alignment model for the language, or it failed to download
        log.warn(f"Word alignment skipped ({exc}). Speaker labels will be per segment.")

    log.info("Identifying speakers")
    diarizer = _diarization_pipeline(hf_token, device)
    turns = diarizer(audio, min_speakers=min_speakers, max_speakers=max_speakers)
    result = whisperx.assign_word_speakers(turns, result)

    segments = [
        {
            "start": float(seg["start"]),
            "end": float(seg["end"]),
            "text": (seg.get("text") or "").strip(),
            "speaker": seg.get("speaker"),
        }
        for seg in result["segments"]
    ]
    speakers = sorted({s["speaker"] for s in segments if s["speaker"]})
    log.ok(f"Found {len(speakers)} speaker(s)")
    meta = {"engine": "whisperx", "model": model, "language": language, "aligned": aligned, "speakers": len(speakers)}
    return segments, meta
