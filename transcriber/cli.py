"""Command-line entry point.

python -m transcriber --input lecture.mp4
python -m transcriber --input interview.mp3 --diarize --max-speakers 2
"""

import argparse
import json
import os
from pathlib import Path

from . import __version__, log
from .asr import ASRSettings, load_model, transcribe
from .audio import to_wav_16k_mono
from .export import write_docx, write_srt, write_txt
from .postprocess import clean_segments, merge_segments
from .viewer import describe, write_html

DEFAULT_CONFIG = Path("config.yml")


def load_config(path: Path | None) -> dict:
    path = path or DEFAULT_CONFIG
    if not path.exists():
        return {}
    import yaml

    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def output_path(outdir: Path, stem: str, ext: str) -> Path:
    # Built by hand rather than with Path.with_suffix, which would cut "Lecture 1.5" down to "Lecture 1.txt"
    return outdir / f"{stem}.{ext}"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m transcriber", description="Transcribe long Urdu audio or video with Whisper.")
    p.add_argument("--input", "-i", required=True, type=Path, help="audio or video file (anything FFmpeg can read)")
    p.add_argument("--outdir", "-o", type=Path, default=None, help="output folder (default: outputs/)")
    p.add_argument("--config", type=Path, default=None, help="YAML config file (default: ./config.yml if present)")
    p.add_argument("--model", help="tiny, base, small, medium, large-v3, large-v3-turbo")
    p.add_argument("--lang", help="language code (default: ur)")
    p.add_argument("--device", help="cpu or cuda")
    p.add_argument("--compute-type", help="int8 for CPU, float16 for GPU")
    p.add_argument("--formats", nargs="+", choices=["txt", "srt", "docx", "html", "json"], help="which files to write")
    p.add_argument("--diarize", action="store_true", help="add speaker labels (needs WhisperX and HF_TOKEN)")
    p.add_argument("--min-speakers", type=int, default=None)
    p.add_argument("--max-speakers", type=int, default=None)
    p.add_argument("--no-normalize", action="store_true", help="keep Whisper's raw Urdu text")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def resolve(args: argparse.Namespace, cfg: dict) -> tuple[ASRSettings, dict]:
    """Merge CLI flags over config.yml over defaults."""
    asr_cfg, post_cfg, out_cfg = cfg.get("asr", {}), cfg.get("postprocess", {}), cfg.get("output", {})
    defaults = ASRSettings()
    settings = ASRSettings(
        model=args.model or asr_cfg.get("model", defaults.model),
        device=args.device or asr_cfg.get("device", defaults.device),
        compute_type=args.compute_type or asr_cfg.get("compute_type", defaults.compute_type),
        language=args.lang or asr_cfg.get("language", defaults.language),
        beam_size=int(asr_cfg.get("beam_size", defaults.beam_size)),
        best_of=int(asr_cfg.get("best_of", defaults.best_of)),
        vad_filter=bool(asr_cfg.get("vad_filter", defaults.vad_filter)),
        vad_min_silence_ms=int(asr_cfg.get("vad_min_silence_ms", defaults.vad_min_silence_ms)),
        condition_on_previous_text=bool(asr_cfg.get("condition_on_previous_text", defaults.condition_on_previous_text)),
        word_timestamps=bool(asr_cfg.get("word_timestamps", defaults.word_timestamps)),
        initial_prompt=asr_cfg.get("initial_prompt") or None,
    )
    options = {
        "outdir": args.outdir or Path(out_cfg.get("dir", "outputs")),
        "formats": args.formats or out_cfg.get("formats", ["txt", "srt", "docx", "html"]),
        "max_gap": float(post_cfg.get("paragraph_max_gap", 3.0)),
        "max_chars": int(post_cfg.get("paragraph_max_chars", 400)),
        "normalize": not args.no_normalize and bool(post_cfg.get("normalize_urdu", True)),
        "rtl_docx": bool(out_cfg.get("rtl_docx", True)),
    }
    return settings, options


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if not args.input.is_file():
        raise SystemExit(f"Input file not found: {args.input}")

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    settings, opts = resolve(args, load_config(args.config))
    outdir: Path = opts["outdir"]
    outdir.mkdir(parents=True, exist_ok=True)
    wav = to_wav_16k_mono(args.input, outdir / "audio")

    if args.diarize:
        token = os.getenv("HF_TOKEN")
        if not token:
            raise SystemExit("--diarize needs a Hugging Face token. Put HF_TOKEN=... in .env (see README).")
        try:
            from .diarize import transcribe_with_speakers
        except ImportError as exc:
            raise SystemExit("Diarization needs extra packages: pip install -r requirements-diarization.txt") from exc
        segments, meta = transcribe_with_speakers(
            str(wav),
            settings.model,
            settings.device,
            settings.compute_type,
            settings.language,
            token,
            min_speakers=args.min_speakers,
            max_speakers=args.max_speakers,
        )
    else:
        model = load_model(settings)
        log.info("Transcribing (long files take a while on CPU)")
        segments, meta = transcribe(model, str(wav), settings)

    segments = clean_segments(segments, normalize=opts["normalize"])
    paragraphs = merge_segments(segments, opts["max_gap"], opts["max_chars"])
    log.ok(f"{len(segments)} segments merged into {len(paragraphs)} paragraphs")

    stem = args.input.stem
    title = f"{stem} ({meta['model']})"
    written = []
    if "txt" in opts["formats"]:
        written.append(write_txt(paragraphs, output_path(outdir, stem, "txt")))
    if "srt" in opts["formats"]:
        written.append(write_srt(segments, output_path(outdir, stem, "srt")))
    if "docx" in opts["formats"]:
        written.append(write_docx(paragraphs, output_path(outdir, stem, "docx"), title=title, rtl=opts["rtl_docx"]))
    if "html" in opts["formats"]:
        written.append(write_html(paragraphs, output_path(outdir, stem, "html"), wav, title, describe(meta, paragraphs)))
    if "json" in opts["formats"]:
        path = output_path(outdir, stem, "json")
        path.write_text(json.dumps({"meta": meta, "segments": segments}, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(path)

    if meta.get("real_time_factor"):
        log.info(f"Took {meta['seconds_taken']}s for {meta['duration']:.0f}s of audio (RTF {meta['real_time_factor']})")
    for path in written:
        log.ok(f"Wrote {path}")


if __name__ == "__main__":
    main()
