"""Interactive HTML transcript: one HTML file with an audio player for the converted recording.

Click any paragraph to jump to that moment in the recording, see the paragraph being spoken
highlighted as the audio plays, and search the whole transcript. Handy for checking a
transcript against the recording, or for finding the bit of a two-hour lecture you need.
No external files or CDNs, so it works offline and can be emailed as-is (alongside the audio).
"""

import json
from html import escape
from pathlib import Path

from .export import timestamp

TEMPLATE = """<!DOCTYPE html>
<html lang="ur">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --accent: #0f766e; --muted: #64748b; --bg: #f8fafc; --hl: #ccfbf1; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: var(--bg); color: #0f172a; }
  header { position: sticky; top: 0; z-index: 2; background: #fff; border-bottom: 1px solid #e2e8f0; padding: 14px 20px; }
  .row { max-width: 900px; margin: 0 auto; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  h1 { font-size: 17px; margin: 0; flex: 1 1 100%; }
  .meta { color: var(--muted); font-size: 12px; flex: 1 1 100%; }
  audio { flex: 1 1 380px; height: 36px; }
  input[type=search] { flex: 1 1 220px; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 15px; }
  label { font-size: 13px; color: var(--muted); display: flex; gap: 6px; align-items: center; }
  #count { font-size: 12px; color: var(--muted); min-width: 70px; }
  main { max-width: 900px; margin: 0 auto; padding: 16px 20px 80px; }
  .para { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 16px; margin: 10px 0; cursor: pointer; transition: background .15s, border-color .15s; }
  .para:hover { border-color: #94a3b8; }
  .para.active { background: var(--hl); border-color: var(--accent); }
  .para.hidden { display: none; }
  .head { display: flex; gap: 10px; align-items: center; font-size: 12px; color: var(--muted); direction: ltr; }
  .time { font-variant-numeric: tabular-nums; color: var(--accent); font-weight: 600; }
  .speaker { font-weight: 600; padding: 1px 8px; border-radius: 999px; color: #fff; }
  .text { direction: rtl; text-align: right; font-size: 21px; line-height: 2.1; margin-top: 4px;
          font-family: "Jameel Noori Nastaleeq", "Noto Nastaliq Urdu", "Noto Naskh Arabic", "Segoe UI", serif; }
  mark { background: #fde68a; padding: 0 2px; border-radius: 3px; }
  .noaudio { color: #b45309; font-size: 13px; }
</style>
</head>
<body>
<header>
  <div class="row">
    <h1>__TITLE__</h1>
    <div class="meta">__META__</div>
    <audio id="player" controls preload="metadata" src="__AUDIO__"></audio>
    <input id="q" type="search" placeholder="Search the transcript / تلاش کریں" autocomplete="off">
    <span id="count"></span>
    <label><input id="follow" type="checkbox" checked> Follow audio</label>
  </div>
</header>
<main id="list"></main>
<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  const paras = JSON.parse(document.getElementById('data').textContent);
  const list = document.getElementById('list');
  const player = document.getElementById('player');
  const q = document.getElementById('q');
  const count = document.getElementById('count');
  const follow = document.getElementById('follow');
  const colours = ['#0f766e', '#7c3aed', '#c2410c', '#1d4ed8', '#be185d', '#4d7c0f'];
  const speakerColour = {};

  function fmt(s) {
    s = Math.max(0, Math.floor(s));
    const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), sec = s % 60;
    return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(sec).padStart(2, '0');
  }

  const nodes = paras.map(function (p, i) {
    const div = document.createElement('div');
    div.className = 'para';
    div.dataset.index = i;
    const head = document.createElement('div');
    head.className = 'head';
    const time = document.createElement('span');
    time.className = 'time';
    time.textContent = fmt(p.start);
    head.appendChild(time);
    if (p.speaker) {
      if (!(p.speaker in speakerColour)) speakerColour[p.speaker] = colours[Object.keys(speakerColour).length % colours.length];
      const who = document.createElement('span');
      who.className = 'speaker';
      who.style.background = speakerColour[p.speaker];
      who.textContent = p.speaker.replace('SPEAKER_', 'Speaker ');
      head.appendChild(who);
    }
    const text = document.createElement('div');
    text.className = 'text';
    text.textContent = p.text;
    div.appendChild(head);
    div.appendChild(text);
    div.addEventListener('click', function () {
      player.currentTime = p.start;
      player.play().catch(function () {});
    });
    list.appendChild(div);
    return { div: div, text: text, p: p };
  });

  let active = -1;
  player.addEventListener('timeupdate', function () {
    const t = player.currentTime;
    let idx = -1;
    for (let i = 0; i < paras.length; i++) {
      if (paras[i].start <= t + 0.05) idx = i; else break;
    }
    if (idx === active) return;
    if (active >= 0) nodes[active].div.classList.remove('active');
    active = idx;
    if (idx >= 0) {
      nodes[idx].div.classList.add('active');
      if (follow.checked && !q.value) nodes[idx].div.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  });
  player.addEventListener('error', function () {
    const note = document.createElement('div');
    note.className = 'noaudio';
    note.textContent = 'Audio file not found next to this page (__AUDIO__). The transcript still works; keep the outputs folder together to enable playback.';
    player.replaceWith(note);
  });

  function search() {
    const term = q.value.trim().toLowerCase();
    let shown = 0;
    nodes.forEach(function (n) {
      const raw = n.p.text;
      if (!term) {
        n.text.textContent = raw;
        n.div.classList.remove('hidden');
        return;
      }
      const at = raw.toLowerCase().indexOf(term);
      if (at === -1) {
        n.div.classList.add('hidden');
        return;
      }
      shown++;
      n.div.classList.remove('hidden');
      n.text.textContent = '';
      let from = 0, pos = at;
      while (pos !== -1) {
        n.text.appendChild(document.createTextNode(raw.slice(from, pos)));
        const mark = document.createElement('mark');
        mark.textContent = raw.slice(pos, pos + term.length);
        n.text.appendChild(mark);
        from = pos + term.length;
        pos = raw.toLowerCase().indexOf(term, from);
      }
      n.text.appendChild(document.createTextNode(raw.slice(from)));
    });
    count.textContent = term ? shown + ' match' + (shown === 1 ? '' : 'es') : paras.length + ' paragraphs';
  }
  q.addEventListener('input', search);
  search();

  document.addEventListener('keydown', function (e) {
    if (e.target === q || e.code !== 'Space') return;
    e.preventDefault();
    if (player.paused) player.play().catch(function () {}); else player.pause();
  });
})();
</script>
</body>
</html>
"""


def to_html(paragraphs: list[dict], audio_src: str, title: str, meta: str = "") -> str:
    data = [
        {"start": round(p["start"], 2), "end": round(p["end"], 2), "text": p["text"], "speaker": p.get("speaker")}
        for p in paragraphs
    ]
    # "</" inside the JSON could close the <script> tag early, so escape it.
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (
        TEMPLATE.replace("__TITLE__", escape(title))
        .replace("__META__", escape(meta))
        .replace("__AUDIO__", escape(audio_src, quote=True))
    )
    return html.replace("__DATA__", payload)  # last, so transcript text is never treated as a placeholder


def write_html(paragraphs: list[dict], path: Path, audio: Path, title: str, meta: str = "") -> Path:
    """Write the viewer next to the other outputs. The audio is referenced by a path relative to the page."""
    try:
        src = audio.resolve().relative_to(path.parent.resolve()).as_posix()
    except ValueError:
        src = audio.resolve().as_uri()
    from urllib.parse import quote

    if not src.startswith("file:"):
        src = quote(src)  # spaces and other characters in file names
    path.write_text(to_html(paragraphs, src, title, meta), encoding="utf-8")
    return path


def describe(meta: dict, paragraphs: list[dict]) -> str:
    bits = []
    if paragraphs:
        bits.append(f"{timestamp(paragraphs[-1]['end'], '.')[:8]} long")
    bits.append(f"{len(paragraphs)} paragraphs")
    if meta.get("model"):
        bits.append(f"Whisper {meta['model']}")
    if meta.get("speakers"):
        bits.append(f"{meta['speakers']} speakers")
    return " · ".join(bits)
