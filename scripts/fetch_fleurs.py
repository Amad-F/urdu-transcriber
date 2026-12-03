"""Download the Urdu (ur_pk) test split of Google's FLEURS dataset and write a manifest for evaluation.

FLEURS: read speech from Wikipedia sentences, recorded by native speakers. The Urdu test
split is a few hundred short clips, which makes it a quick, repeatable benchmark.
https://huggingface.co/datasets/google/fleurs (CC BY 4.0)

    python scripts/fetch_fleurs.py                 # whole test split
    python scripts/fetch_fleurs.py --limit 100     # first 100 clips only

Creates data/fleurs_ur/{audio/*.wav, manifest.tsv}.
"""

import argparse
import csv
import shutil
import tarfile
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/{lang}"


def download(url: str, dest: Path) -> Path:
    if dest.exists():
        print(f"Already downloaded: {dest.name}")
        return dest
    print(f"Downloading {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(url) as response, open(tmp, "wb") as out:
            shutil.copyfileobj(response, out)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            f"Download failed ({exc}).\n"
            "If the dataset layout has changed, download the Urdu test split manually from "
            "https://huggingface.co/datasets/google/fleurs and write a manifest.tsv with 'audio' and 'text' columns."
        ) from exc
    tmp.rename(dest)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lang", default="ur_pk")
    parser.add_argument("--split", default="test", choices=["train", "dev", "test"])
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", type=Path, default=Path("data/fleurs_ur"))
    args = parser.parse_args()

    out = args.out
    audio_dir = out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    base = BASE.format(lang=args.lang)

    tsv = download(f"{base}/{args.split}.tsv", out / f"{args.split}.tsv")
    archive = download(f"{base}/audio/{args.split}.tar.gz", out / f"{args.split}.tar.gz")

    # FLEURS TSV columns (no header): id, file name, raw transcription, normalised transcription, ...
    rows = []
    seen = set()
    with open(tsv, encoding="utf-8", newline="") as f:
        for cols in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(cols) < 3 or cols[1] in seen:
                continue
            seen.add(cols[1])
            rows.append((cols[1], cols[2]))
            if args.limit and len(rows) >= args.limit:
                break
    if not rows:
        raise SystemExit(f"Could not read any rows from {tsv}")

    wanted = {name for name, _ in rows}
    extracted = 0
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            name = Path(member.name).name
            if member.isfile() and name in wanted:
                src = tar.extractfile(member)
                if src is not None:
                    (audio_dir / name).write_bytes(src.read())
                    extracted += 1

    manifest = out / "manifest.tsv"
    with open(manifest, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(["audio", "text"])
        for name, text in rows:
            if (audio_dir / name).exists():
                writer.writerow([f"audio/{name}", text])

    print(f"Extracted {extracted} clips. Manifest: {manifest}")


if __name__ == "__main__":
    main()
