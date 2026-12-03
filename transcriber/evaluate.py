"""Measure word and character error rate against reference transcripts.

The manifest is a TSV file with a header row and two columns, `audio` and `text`.
Audio paths are relative to the manifest's folder. `scripts/fetch_fleurs.py` builds
one from the Urdu test split of Google's FLEURS dataset.

    python -m transcriber.evaluate --manifest data/fleurs_ur/manifest.tsv --models small medium large-v3

Prints a Markdown table (WER, CER, real-time factor per model) and writes per-utterance
results to a CSV so you can look at what each model got wrong.
"""

import argparse
import csv
import time
from pathlib import Path

from . import log
from .asr import ASRSettings, load_model, transcribe
from .metrics import ErrorCounts, score
from .text import normalize_for_scoring


def read_manifest(path: Path, limit: int | None = None) -> list[tuple[Path, str]]:
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        missing = {"audio", "text"} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path} is missing column(s): {', '.join(sorted(missing))}")
        for row in reader:
            audio = (path.parent / row["audio"]).resolve()
            if not audio.exists():
                raise SystemExit(f"Audio file listed in manifest not found: {audio}")
            rows.append((audio, row["text"]))
            if limit and len(rows) >= limit:
                break
    if not rows:
        raise SystemExit(f"No rows in {path}")
    return rows


def evaluate_model(model_name: str, rows: list[tuple[Path, str]], base: ASRSettings, writer: csv.writer) -> dict:
    settings = ASRSettings(**{**base.__dict__, "model": model_name})
    model = load_model(settings)
    totals = ErrorCounts()
    audio_seconds = 0.0
    started = time.perf_counter()

    for i, (audio, reference) in enumerate(rows, start=1):
        segments, meta = transcribe(model, str(audio), settings, show_progress=False)
        hypothesis = " ".join(s["text"] for s in segments)
        ref_n, hyp_n = normalize_for_scoring(reference), normalize_for_scoring(hypothesis)
        counts = score(ref_n, hyp_n)
        totals.add(counts)
        audio_seconds += meta["duration"] or 0
        writer.writerow([model_name, audio.name, f"{counts.wer:.4f}", f"{counts.cer:.4f}", ref_n, hyp_n])
        if i % 10 == 0 or i == len(rows):
            log.info(f"  {model_name}: {i}/{len(rows)}  running WER {totals.wer:.1%}")

    elapsed = time.perf_counter() - started
    return {
        "model": model_name,
        "wer": totals.wer,
        "cer": totals.cer,
        "rtf": elapsed / audio_seconds if audio_seconds else float("nan"),
        "utterances": len(rows),
        "audio_minutes": audio_seconds / 60,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--models", nargs="+", default=["small", "medium", "large-v3"])
    parser.add_argument("--limit", type=int, default=None, help="only use the first N utterances")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--lang", default="ur")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--no-vad", action="store_true", help="disable VAD (clips are short and already trimmed)")
    parser.add_argument("--out", type=Path, default=Path("outputs/eval_results.csv"))
    args = parser.parse_args(argv)

    rows = read_manifest(args.manifest, args.limit)
    base = ASRSettings(
        device=args.device,
        compute_type=args.compute_type,
        language=args.lang,
        beam_size=args.beam_size,
        vad_filter=not args.no_vad,
    )
    log.info(f"{len(rows)} utterances, models: {', '.join(args.models)}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["model", "file", "wer", "cer", "reference", "hypothesis"])
        results = [evaluate_model(m, rows, base, writer) for m in args.models]

    minutes = results[0]["audio_minutes"]
    print(f"\n{len(rows)} utterances, {minutes:.1f} min of audio, {args.device}/{args.compute_type}\n")
    print("| Model | WER | CER | Real-time factor |")
    print("|---|---|---|---|")
    for r in results:
        print(f"| {r['model']} | {r['wer']:.1%} | {r['cer']:.1%} | {r['rtf']:.2f} |")
    print(f"\nPer-utterance results: {args.out}")


if __name__ == "__main__":
    main()
