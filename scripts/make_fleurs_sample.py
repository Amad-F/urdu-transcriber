"""Join FLEURS clips into one longer recording, for trying the transcriber on real Urdu speech.

FLEURS has the same sentence read by several speakers, so repeated sentences are skipped;
otherwise the transcript would look like Whisper repeating itself.

Usage (after scripts/fetch_fleurs.py):
  python scripts/make_fleurs_sample.py                      # 25 clips -> data/input/fleurs_urdu_sample.wav
  python -m transcriber --input data/input/fleurs_urdu_sample.wav
"""

import argparse
import csv
import subprocess
import tempfile
from pathlib import Path


def pick_clips(manifest: Path, count: int) -> list[Path]:
    seen, clips = set(), []
    with open(manifest, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["text"] in seen:
                continue
            seen.add(row["text"])
            clips.append((manifest.parent / row["audio"]).resolve())
            if len(clips) == count:
                break
    return clips


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=Path("data/fleurs_ur/manifest.tsv"))
    parser.add_argument("--clips", type=int, default=25)
    parser.add_argument("--out", type=Path, default=Path("data/input/fleurs_urdu_sample.wav"))
    args = parser.parse_args()

    clips = pick_clips(args.manifest, args.clips)
    if not clips:
        raise SystemExit(f"No clips found in {args.manifest}. Run scripts/fetch_fleurs.py first.")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.writelines(f"file '{c.as_posix()}'\n" for c in clips)
        listing = f.name
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", listing,
        "-ac", "1", "-ar", "16000", str(args.out),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    Path(listing).unlink()
    print(f"Joined {len(clips)} clips into {args.out}")


if __name__ == "__main__":
    main()
