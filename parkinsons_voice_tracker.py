"""Serve a single-recording voice tracker on localhost."""

import argparse
from contextlib import closing
from datetime import date
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile
import wave

from parkinsons_demo import DemoHandler, MAX_UPLOAD
from parkinsons_model import FEATURES, audio_features
from parkinsons_model_v2 import explain_single_model, load_single_model
from voice_tracker_report import FEATURE_DISPLAY, render_report
from agent import summarize_sessions

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Voice tracker</title>
<style>
body {background:#eef3ef;color:#192d29;font:1rem/1.6 system-ui;margin:0}
main {max-width:62rem;margin:7vh auto;padding:clamp(1rem,5vw,3rem);box-sizing:border-box;
      background:white;border:1px solid #cfdcd4;border-radius:1.5rem}
h1 {font-size:clamp(1.8rem,5vw,3rem);line-height:1.1}
label {display:block;margin:1rem 0} input {display:block;max-width:100%}
.actions {display:flex;flex-wrap:wrap;gap:.6rem;margin-block:.7rem}
button:disabled {opacity:.55}
button,.report-link {background:#21564c;color:white;padding:.7rem 1.25rem;border:0;border-radius:.5rem;font:inherit}
.history {overflow-x:auto}
.report-link {display:inline-block;text-decoration:none;margin-bottom:.9rem}
table {border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
caption {text-align:left;font-weight:700;margin-bottom:.4rem}
td {white-space:nowrap}
#measurements {display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:.65rem}
#measurements div {background:#eef3ef;border-radius:.5rem;padding:.55rem .8rem}
dt {font-size:.9rem} dd {margin:0;font-weight:600}
section[hidden] {display:none}
th,td {padding:.4rem;text-align:left;border-bottom:1px solid #cfdcd4}
small {display:block;margin-top:1rem}
</style>
<main>
<h1>Voice tracker</h1>
<p>Record or upload a sustained “ah.” Use a similar room and microphone distance each time to make sessions easier to compare.</p>
<form>
<div class="actions">
<button type="button" id="record">Start microphone</button>
<button type="button" id="stop" disabled>Stop recording</button>
</div>
<p id="mic-status" role="status" aria-live="polite"></p>
<label>Or upload a WAV, M4A, or MP3 <input name="audio" type="file" accept=".wav,.m4a,.mp3,audio/wav,audio/mp4,audio/mpeg"></label>
<label>Session date <input name="date" type="date" required></label>
<button type="submit" id="analyze">Analyze recording</button>
</form>
<p id="result" role="status" aria-live="polite"></p>
<section id="session-features" hidden>
<h2>Session measurements</h2>
<dl id="measurements"></dl>
</section>
<section id="explanation" hidden>
<h2>What contributed to the estimate</h2>
<p id="explanation-base"></p>
<ol id="contributors"></ol>
<p id="explanation-limits">Features are ranked by the size of their effect on this model’s estimate. These point values describe the model’s calculation.</p>
</section>
<a class="report-link" href="/report">Create report for doctor</a>
<p id="history-status" role="status"></p>
<div class="history" tabindex="0" aria-label="Saved voice history">
<table hidden>
<caption>Saved voice history</caption>
<thead><tr id="history-head"><th scope="col">Date</th></tr></thead>
<tbody></tbody>
</table>
</div>
<h2>LLM analysis</h2>
<p>Summaries use recent measurements and retrieved mPower documentation. When you click, those measurements and documentation excerpts are sent to the AI provider; audio, dates, and database IDs are not sent.</p>
<button type="button" id="summarize">Summarize recent sessions</button>
<p id="agent-status" role="status" aria-live="polite"></p>
<p id="agent-summary"></p>
<ul id="agent-sources" aria-label="Documentation sources"></ul>
<small>Measurements and estimates are saved locally. Uploaded recordings are discarded after analysis.</small>
<small id="score-note" hidden>Research estimate based on ten self-reported MDS-UPDRS Part II items. Treat it as an exploratory survey subtotal.</small>
</main>
<script>
const form = document.querySelector('form');
const result = document.querySelector('#result');
const hasModel = MODEL_AVAILABLE;
document.querySelector('#score-note').hidden = !hasModel;
const features = FEATURE_DISPLAY_DATA;

function formatFeature(value, feature) {
  const [, , unit, decimals, multiplier] = feature;
  return (value * multiplier).toFixed(decimals) + ' ' + unit;
}

const header = document.querySelector('#history-head');
for (const [, label, unit] of features) {
  const cell = document.createElement('th');
  cell.scope = 'col';
  cell.textContent = label + ' (' + unit + ')';
  header.append(cell);
}
const estimateHeader = document.createElement('th');
estimateHeader.scope = 'col';
estimateHeader.textContent = 'Estimated subtotal';
header.append(estimateHeader);

async function refreshHistory() {
  const status = document.querySelector('#history-status');
  try {
    const response = await fetch('/history');
    if (!response.ok) throw new Error('Could not load the saved sessions.');
    const history = await response.json();
    document.querySelector('tbody').replaceChildren(...history.map(session => {
      const row = document.createElement('tr');
      row.insertCell().textContent = session.session_date;
      for (const feature of features) row.insertCell().textContent = formatFeature(session[feature[0]], feature);
      row.insertCell().textContent = session.estimated_subtotal == null
        ? '—' : session.estimated_subtotal.toFixed(1) + ' / 40';
      return row;
    }));
    document.querySelector('table').hidden = !history.length;
    status.textContent = '';
  } catch (error) {
    status.textContent = error.message;
  }
}
refreshHistory();
document.querySelector('#summarize').addEventListener('click', async (event) => {
  const button = event.currentTarget;
  const status = document.querySelector('#agent-status');
  const summary = document.querySelector('#agent-summary');
  const sources = document.querySelector('#agent-sources');
  button.disabled = true;
  status.textContent = 'Preparing summary…';
  summary.textContent = '';
  sources.replaceChildren();
  try {
    const response = await fetch('/agent/summary', {method: 'POST'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not create a summary.');
    summary.textContent = data.summary;
    for (const source of data.sources || []) {
      const item = document.createElement('li');
      if (source.url?.startsWith('https://')) {
        const link = document.createElement('a');
        link.href = source.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = source.title;
        item.append(link);
      } else {
        item.textContent = source.title;
      }
      sources.append(item);
    }
    status.textContent = 'Summary based on your recent saved sessions.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
const recordButton = document.querySelector('#record');
const stopButton = document.querySelector('#stop');
const analyzeButton = document.querySelector('#analyze');
const micStatus = document.querySelector('#mic-status');
let micWav = null;
let recorder = null;

function pcmWav(audio) {
  const length = audio.length;
  const headerSize = 44;
  const wav = new DataView(new ArrayBuffer(headerSize + length * 2));
  function ascii(offset, value) {
    for (let i = 0; i < value.length; i++) wav.setUint8(offset + i, value.charCodeAt(i));
  }
  ascii(0, 'RIFF');
  wav.setUint32(4, 36 + length * 2, true);
  ascii(8, 'WAVE');
  ascii(12, 'fmt ');
  wav.setUint32(16, 16, true);
  wav.setUint16(20, 1, true);
  wav.setUint16(22, 1, true);
  wav.setUint32(24, audio.sampleRate, true);
  wav.setUint32(28, audio.sampleRate * 2, true);
  wav.setUint16(32, 2, true);
  wav.setUint16(34, 16, true);
  ascii(36, 'data');
  wav.setUint32(40, length * 2, true);
  const channels = Array.from({length: audio.numberOfChannels}, (_, i) => audio.getChannelData(i));
  for (let i = 0; i < length; i++) {
    const value = channels.reduce((sum, channel) => sum + channel[i], 0) / channels.length;
    wav.setInt16(headerSize + i * 2, Math.round(Math.max(-1, Math.min(1, value)) * 32767), true);
  }
  return new Blob([wav.buffer], {type: 'audio/wav'});
}

recordButton.addEventListener('click', async () => {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    micStatus.textContent = 'Microphone recording is unavailable here. You can upload an audio file.';
    return;
  }
  recordButton.disabled = true;
  analyzeButton.disabled = true;
  micStatus.textContent = 'Waiting for microphone access…';
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}
    });
    recorder = new MediaRecorder(stream);
    const chunks = [];
    recorder.addEventListener('dataavailable', event => {
      if (event.data.size) chunks.push(event.data);
    });
    recorder.addEventListener('stop', async () => {
      clearTimeout(limit);
      stream.getTracks().forEach(track => track.stop());
      stopButton.disabled = true;
      micStatus.textContent = 'Preparing recording…';
      let context;
      try {
        context = new AudioContext({sampleRate: 16000});
        const blob = new Blob(chunks, {type: recorder.mimeType});
        micWav = pcmWav(await context.decodeAudioData(await blob.arrayBuffer()));
        form.elements.audio.value = '';
        micStatus.textContent = 'Recording ready. Choose the date and analyze.';
      } catch {
        micStatus.textContent = 'The recording could not be prepared. Try again or upload an audio file.';
      } finally {
        if (context) await context.close().catch(() => {});
        recordButton.disabled = false;
        analyzeButton.disabled = false;
      }
    }, {once: true});
    micWav = null;
    recorder.start();
    const limit = setTimeout(() => {
      if (recorder.state === 'recording') recorder.stop();
    }, 12000);
    stopButton.disabled = false;
    micStatus.textContent = 'Recording. Sustain “ah,” then stop when you’re done.';
  } catch (error) {
    if (stream) stream.getTracks().forEach(track => track.stop());
    recordButton.disabled = false;
    analyzeButton.disabled = false;
    micStatus.textContent = error.name === 'NotAllowedError'
      ? 'Microphone permission was declined. You can upload an audio file instead.'
      : 'Could not start the microphone. Check your input device or upload an audio file.';
  }
});

stopButton.addEventListener('click', () => {
  if (recorder?.state === 'recording') recorder.stop();
});

form.elements.audio.addEventListener('change', () => {
  if (form.elements.audio.files.length) {
    micWav = null;
    micStatus.textContent = 'Audio file selected.';
  }
});
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const date = form.elements.date.value;
  const recording = form.elements.audio.files[0] ?? micWav;
  const button = analyzeButton;
  if (!recording) {
    result.textContent = 'Record with the microphone or choose an audio file.';
    return;
  }
  if (recording.size > MAX_BYTES) {
    result.textContent = 'Choose an audio file no larger than 16 MiB.';
    return;
  }
  button.disabled = true;
  result.textContent = 'Analyzing…';
  try {
    const extension = recording.name?.split('.').pop().toLowerCase();
    const headers = {'Content-Type': 'application/octet-stream', 'X-Session-Date': date};
    if (extension === 'm4a' || extension === 'mp3') headers['X-Audio-Format'] = extension;
    const response = await fetch('/analyze', {method: 'POST', headers, body: recording});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    const measurements = features.map(feature => {
      const [key, label] = feature;
      const entry = document.createElement('div');
      const name = document.createElement('dt');
      const value = document.createElement('dd');
      name.textContent = label;
      value.textContent = formatFeature(data[key], feature);
      entry.append(name, value);
      return entry;
    });
    document.querySelector('#measurements').replaceChildren(...measurements);
    document.querySelector('#session-features').hidden = false;
    result.textContent = 'Session analyzed and saved.';
    const explanation = document.querySelector('#explanation');
    explanation.hidden = data.estimate == null;
    if (data.estimate != null) {
      result.textContent += ' Estimated survey subtotal ' + data.estimate.toFixed(1) + ' / 40.';
      let detail = 'The model starts at ' + data.base.toFixed(2)
        + ' points and adds contributions from all seven features.';
      if (data.raw_estimate < 0 || data.raw_estimate > 40) {
        detail += ' The raw estimate of ' + data.raw_estimate.toFixed(2)
          + ' was limited to the 0–40 score range.';
      }
      document.querySelector('#explanation-base').textContent = detail;
      const items = data.top_contributors.map(({feature, points}) => {
        const descriptor = features.find(([key]) => key === feature);
        const item = document.createElement('li');
        item.textContent = descriptor[1] + ' (' + formatFeature(data[feature], descriptor) + ')'
          + (points >= 0 ? ' raised the estimate by ' : ' lowered the estimate by ')
          + Math.abs(points).toFixed(2) + ' points.';
        return item;
      });
      document.querySelector('#contributors').replaceChildren(...items);
    }
    await refreshHistory();
  } catch (error) {
    result.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
</script>
</html>
"""


class VoiceTrackerHandler(DemoHandler):
    def __init__(self, *args, database, **kwargs):
        self.database = database
        super().__init__(*args, **kwargs)

    def do_GET(self):
        if self.path in {"/history", "/report"}:
            try:
                with closing(sqlite3.connect(self.database)) as db:
                    db.row_factory = sqlite3.Row
                    rows = db.execute("SELECT * FROM voice_session ORDER BY session_date, id")
                    history = [dict(row) for row in rows]
            except sqlite3.Error:
                self.send_error(500, "Could not read the saved sessions.")
                return
            if self.path == "/report":
                self.reply(200, "text/html; charset=utf-8", render_report(history).encode())
            else:
                self.reply(200, "application/json", json.dumps(history).encode())
            return
        if self.path != "/":
            self.send_error(404)
            return
        page = (
            PAGE.replace("MAX_BYTES", str(MAX_UPLOAD))
            .replace("MODEL_AVAILABLE", json.dumps(self.model is not None))
            .replace("FEATURE_DISPLAY_DATA", json.dumps(FEATURE_DISPLAY))
        )
        self.reply(200, "text/html; charset=utf-8", page.encode())

    def do_POST(self):
        if self.path == "/agent/summary":
            try:
                with closing(sqlite3.connect(self.database)) as db:
                    db.row_factory = sqlite3.Row
                    rows = db.execute(
                        "SELECT duration, median_rms, rms_iqr, median_f0, f0_iqr, "
                        "median_periodicity, voiced_fraction, estimated_subtotal "
                        "FROM voice_session "
                        "ORDER BY session_date, id"
                    )
                    summary = summarize_sessions([dict(row) for row in rows])
            except (sqlite3.Error, RuntimeError, ValueError) as exc:
                self.reply(503 if isinstance(exc, RuntimeError) else 400,
                           "application/json", json.dumps({"error": str(exc)}).encode())
                return
            self.reply(200, "application/json",
                       json.dumps(summary).encode())
            return
        if self.path != "/analyze" or self.headers.get_content_type() != "application/octet-stream":
            self.send_error(404)
            return
        try:
            try:
                session_date = date.fromisoformat(self.headers.get("X-Session-Date", "")).isoformat()
            except ValueError as exc:
                raise ValueError("Choose a valid session date.") from exc
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MAX_UPLOAD:
                raise ValueError("Upload one audio file no larger than 16 MiB.")
            self.connection.settimeout(15)
            payload = self.rfile.read(size)
            if len(payload) != size:
                raise ValueError("The upload was incomplete.")
            audio_format = self.headers.get("X-Audio-Format", "wav").lower()
            if audio_format == "wav":
                values = audio_features(BytesIO(payload))
            elif audio_format in {"m4a", "mp3"}:
                # Use a seekable file for M4A recordings with metadata at the end.
                with NamedTemporaryFile(suffix=f".{audio_format}") as audio:
                    audio.write(payload)
                    audio.flush()
                    values = audio_features(audio.name)
            else:
                raise ValueError("Upload a PCM WAV, M4A, or MP3 file.")
            result = dict(zip(FEATURES, map(float, values)))
            if self.model is not None:
                result.update(explain_single_model(self.model, values))
            columns = ", ".join(("session_date", *FEATURES, "estimated_subtotal"))
            parameters = (session_date, *map(float, values), result.get("estimate"))
            with closing(sqlite3.connect(self.database)) as db, db:
                placeholders = ", ".join("?" for _ in parameters)
                db.execute(f"INSERT INTO voice_session ({columns}) VALUES ({placeholders})", parameters)
        except sqlite3.Error:
            self.reply(500, "application/json", b'{"error":"Could not save the session."}')
            return
        except RuntimeError as exc:
            self.reply(503, "application/json", json.dumps({"error": str(exc)}).encode())
            return
        except (OSError, ValueError, EOFError, wave.Error) as exc:
            self.reply(400, "application/json",
                       json.dumps({"error": str(exc) or "Use a valid PCM WAV, M4A, or MP3 file."}).encode())
            return
        self.reply(200, "application/json", json.dumps(result).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", type=Path, help="Optional single-recording research model.")
    parser.add_argument("--database", type=Path, default=Path("private/voice_tracker.sqlite"),
                        help="Local SQLite file for saved measurements.")
    args = parser.parse_args()
    try:
        model = load_single_model(args.model) if args.model else None
        args.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(args.database)) as db:
            db.executescript(Path(__file__).with_name("voice_tracker_schema.sql").read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        parser.error(f"Could not initialize voice tracker: {exc}")
    handler = partial(VoiceTrackerHandler, model=model, database=args.database)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Voice tracker available at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
