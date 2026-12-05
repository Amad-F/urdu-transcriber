# Urdu Transcriber

[![CI](https://github.com/Amad-F/urdu-transcriber/actions/workflows/ci.yml/badge.svg)](https://github.com/Amad-F/urdu-transcriber/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Turns long Urdu recordings (lectures, meetings, interviews, often two hours or more) into readable transcripts, subtitles, right-to-left Word documents and an interactive transcript you can play back, on an ordinary laptop CPU. It can also label who is speaking, and it includes a script that measures word error rate, so you can choose a model based on accuracy and speed numbers rather than guesswork.

![Interactive transcript viewer](docs/viewer.png)

<sub>The interactive viewer on 4 minutes 22 seconds of real Urdu speech: 25 clips from the FLEURS test set (CC BY 4.0) joined into one file and transcribed by large-v3 on a Colab T4. The transcript is the model's raw output, mistakes included. Click any paragraph to jump to it in the recording; the paragraph being spoken is highlighted as it plays.</sub>

## Why

At atomcamp we had hours of recorded Urdu sessions and no practical way to search or reuse them. Commercial transcription services handle Urdu poorly and charge per minute, and most open-source tooling assumes English and a GPU. I wanted something that would run overnight on a mid-range laptop and produce text people could actually read, so I built this in August 2025, and we used it to transcribe atomcamp's recorded Urdu sessions. It was developed in a private atomcamp repository and uploaded here later (December 2026) as a clean copy without any internal recordings, which is why the history starts with a single commit.

Getting usable output took more than calling Whisper:

- **Long recordings drift.** With default settings, Whisper feeds its own previous output back in as context, and on a two-hour file it eventually starts repeating itself or inventing text. Turning that off (`condition_on_previous_text: false`) and using voice activity detection to skip silence and music fixed most of it.
- **Urdu text comes out in mixed encodings.** Whisper switches between Arabic and Urdu code points for letters that look identical (ي/ی, ك/ک, ه/ہ). The text looks fine on screen but breaks search and word counts. `transcriber/text.py` normalises these to the standard Urdu forms.
- **Word documents need to be right to left.** A plain `python-docx` export puts Urdu in a left-to-right paragraph, so punctuation ends up on the wrong side. The exporter marks paragraphs and runs as right to left, and sets the complex-script font and size, which is what Word actually uses for Urdu text.
- **A transcript is only useful if you can check it.** Every transcript comes with an HTML viewer that plays the recording alongside the text, so a wrong word can be checked against the audio in one click.
- **Subtitles and reading need different granularity.** SRT files follow Whisper's own segments, and any segment too long to read in one go (Whisper sometimes returns a whole 30-second window as one) is split at word boundaries into captions of at most two lines and seven seconds. The TXT and DOCX files merge segments into paragraphs, starting a new paragraph after a pause or when the speaker changes.

## Pipeline

```mermaid
flowchart LR
    A[Audio / video] --> B[FFmpeg<br/>16 kHz mono WAV]
    B --> C[faster-whisper<br/>large-v3, int8, VAD]
    B -. diarize option .-> D[WhisperX<br/>alignment + pyannote]
    C --> E[Urdu normalisation]
    D --> E
    E --> F[Paragraph merging]
    E --> S[.srt]
    F --> T[.txt]
    F --> W[.docx, RTL]
    F --> H[.html viewer<br/>audio sync + search]
```

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) runs Whisper on CTranslate2 with int8 weights, which makes large-v3 practical on a CPU with a few GB of RAM.

## Setup

You need Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html) on your PATH.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

On Windows, `setup.ps1` does the same and checks for FFmpeg (`powershell -ExecutionPolicy Bypass -File setup.ps1`).

The Whisper model downloads automatically on first use (about 3 GB for large-v3).

## Usage

```bash
python -m transcriber --input data/input/lecture.mp4
```

This writes four files to `outputs/`:

- `lecture.html`: the interactive transcript shown above. It's a single file with no external dependencies: click a paragraph to jump to that point in the audio, search the whole transcript, and follow along as the current paragraph is highlighted (space bar plays and pauses). It plays the converted audio from `outputs/audio/`, so keep the folder together if you move it.
- `lecture.txt`: paragraphs with timestamps
- `lecture.srt`: subtitles from Whisper's segments, with long ones split into caption-sized pieces
- `lecture.docx`: a right-to-left Word document

![Searching the transcript](docs/viewer-search.png)

<sub>Searching the same transcript: matching paragraphs stay visible and the term is highlighted.</sub>

Paragraphs in the text file look like this (from [`docs/example/fleurs_urdu_sample.txt`](docs/example/fleurs_urdu_sample.txt)):

```
[00:00:00 - 00:00:30] تاہم اس نے مزید کہا کہ ان سے اس ذمہ داری کا نہ پوچھا جائے جو ان کی ترقی کے مرحلے ...

[00:00:30 - 00:01:00] کہ یہی ٹیم شکست دینے والی ہے یہاں اب بھی بہت سے مرد و خواتین زندہ ہیں ...
```

### Trying it without your own recording

FLEURS clips are short, so a script joins a few of them into one longer file of real Urdu speech:

```bash
python scripts/fetch_fleurs.py --limit 60
python scripts/make_fleurs_sample.py           # 25 different sentences -> data/input/fleurs_urdu_sample.wav
python -m transcriber --input data/input/fleurs_urdu_sample.wav
```

This is how the screenshots above were made. The text and HTML it produced are in [`docs/example/`](docs/example/) (the HTML opens without audio there, since recordings aren't committed).

Common options:

| Flag | Default | |
|---|---|---|
| `--model` | `large-v3` | `small` or `medium` are much faster, `large-v3-turbo` is a good middle ground |
| `--formats` | `txt srt docx html` | add `json` for raw segments and timing info |
| `--device` / `--compute-type` | `cpu` / `int8` | use `cuda` / `float16` with an NVIDIA GPU |
| `--diarize` | off | add speaker labels (see below) |
| `--max-speakers` | auto | helps diarization when you know the number of speakers |
| `--no-normalize` | off | keep Whisper's raw text |
| `--config` | `config.yml` | everything else (beam size, VAD, paragraph rules) lives here |

### Speaker labels

```bash
pip install -r requirements-diarization.txt
cp .env.example .env              # add HF_TOKEN
python -m transcriber --input interview.mp3 --diarize --max-speakers 2
```

Diarization uses [WhisperX](https://github.com/m-bain/whisperX) for word-level alignment and [pyannote](https://github.com/pyannote/pyannote-audio) to work out who spoke when. The pyannote model is gated, so you need a free Hugging Face token and to accept the terms on the [speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) model page (the default in WhisperX 3.8, which `requirements-diarization.txt` pins). If word alignment isn't available, speakers are assigned per segment instead.

## Measuring accuracy

The repo includes a benchmark against the Urdu test set of Google's [FLEURS](https://huggingface.co/datasets/google/fleurs) dataset (sentences read aloud by native speakers, CC BY 4.0):

```bash
python scripts/fetch_fleurs.py                  # downloads the 299 test clips, writes data/fleurs_ur/manifest.tsv
python -m transcriber.evaluate --manifest data/fleurs_ur/manifest.tsv --models small medium large-v3
```

For each model this prints:

- **WER** (word error rate), counted over the whole corpus rather than averaged per clip
- **CER** (character error rate), which is fairer to Urdu because spacing conventions vary between writers
- **Real-time factor**: processing time divided by audio length, where 0.5 means an hour of audio takes 30 minutes

Before scoring, both the reference and the transcript go through the same normalisation: letter forms unified, optional diacritics and punctuation removed, Urdu digits converted to Western ones. Without this, a model loses points for writing ۔ instead of . or for an optional zabar. Every utterance's reference and hypothesis are saved to `outputs/eval_results.csv` so the errors can be inspected, not just counted.

Any other test set works too: the manifest is a TSV with `audio` and `text` columns.

### Results

The full FLEURS Urdu test set (299 clips), run on a Google Colab T4 GPU with `float16`:

| Model | WER | CER |
|---|---|---|
| small | 36.8% | 14.8% |
| medium | 27.8% | 10.9% |
| large-v3 | 20.5% | 7.7% |

On CPU (Colab, `int8`), `small` scored 34.3% WER and 14.0% CER on the first 50 clips (8.7 minutes of audio), with a real-time factor of 0.91. The same 50 clips on the GPU scored 34.6% and 13.7%, so int8 quantisation costs essentially no accuracy. Every clip's normalised reference and transcript is in [`docs/fleurs_ur_test_results.csv`](docs/fleurs_ur_test_results.csv).

CER is far lower than WER for every model. For large-v3, about half of the substituted words differ from the reference by a single letter, often letters that sound the same in Urdu (س/ص, ک/ق, ا/ع) or accepted alternative spellings (لئے/لیے, انھیں/انہیں). Each of those counts as a whole wrong word in WER but only one character in CER, which is why both are reported.

## Project layout

```
transcriber/
  cli.py          command-line entry point (python -m transcriber)
  audio.py        FFmpeg conversion
  asr.py          faster-whisper loading and transcription with progress
  diarize.py      WhisperX alignment and pyannote speaker labels
  text.py         Urdu normalisation for display and for scoring
  postprocess.py  segment cleaning and paragraph merging
  export.py       TXT, SRT and right-to-left DOCX
  viewer.py       interactive HTML transcript with audio sync and search
  metrics.py      WER / CER (Levenshtein distance)
  evaluate.py     benchmark runner
scripts/
  fetch_fleurs.py        downloads the FLEURS Urdu test split
  make_fleurs_sample.py  joins FLEURS clips into one longer recording
config.yml        default settings
tests/
```

## Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

45 tests, run on Python 3.10, 3.12 and 3.13 (the version Google Colab uses). They don't download Whisper, so CI runs them in seconds:

| File | Tests | Covers |
|---|---|---|
| `test_metrics.py` | 10 | edit distance, WER/CER, corpus-level weighting |
| `test_cli.py` | 5 | flags over config, defaults, the shipped config, file names containing dots, `--version` |
| `test_export.py` | 9 | timestamps, SRT format and line wrapping, long segments split into captions, TXT, right-to-left DOCX with the Urdu font applied |
| `test_postprocess.py` | 5 | paragraph merging on pauses, length and speaker changes |
| `test_text.py` | 5 | Arabic-to-Urdu letter forms, tatweel, scoring normalisation |
| `test_evaluate.py` | 3 | manifest reading and the benchmark loop with a fake model |
| `test_viewer.py` | 3 | the HTML viewer, including transcript text that tries to break out of the page |
| `test_diarize.py` | 2 | config.yml decoding settings are passed on to WhisperX |
| `test_audio.py` | 3 | decoding with FFmpeg, unreadable files, converted audio reused only while the source is unchanged |

## Limitations

- Whisper's Urdu is good on clear speech but struggles with heavy code-switching into English technical terms, which get transliterated inconsistently. Setting `initial_prompt` in `config.yml` to a sentence containing the expected terms helps.
- large-v3 on CPU is slow: expect roughly real time or slower on a laptop. `large-v3-turbo` or `medium` are the practical choices for quick drafts.
- Diarization adds PyTorch and pyannote, which are heavy, and it needs a token, so it's optional.

## License

MIT
