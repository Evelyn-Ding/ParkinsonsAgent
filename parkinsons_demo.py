"""Serve the paired-voice research demo on localhost."""

import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import struct
import wave

import numpy as np

from parkinsons_model import FEATURES, MAX_SCORE, pair_features, predict

MAX_UPLOAD = 16 * 1024 * 1024
PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Parkinson’s voice research demo</title>
<style>
body {background:#eef3ef;color:#192d29;font:1rem/1.6 system-ui;margin:0}
main {max-width:48rem;margin:7vh auto;padding:clamp(1rem,5vw,3rem);box-sizing:border-box;
      background:white;border:1px solid #cfdcd4;border-radius:1.5rem}
h1 {font-size:clamp(1.8rem,5vw,3rem);line-height:1.1}
label {display:block;margin:1rem 0} input {display:block;max-width:100%}
button {background:#21564c;color:white;padding:.7rem 1.25rem;border:0;border-radius:.5rem;font:inherit}
table {border-collapse:collapse;width:100%} th,td {padding:.4rem;text-align:left;border-bottom:1px solid #cfdcd4}
small {display:block;margin-top:1rem}
</style>
<main>
<h1>Parkinson’s voice research demo</h1>
<p>Upload two sustained “ah” recordings from the same session, one before medication and one after.
Use PCM WAV files. Keep the microphone distance and room consistent.</p>
<p id="model-status"></p>
<form>
<label>Before medication <input name="before" required type="file" accept=".wav,audio/wav"></label>
<label>After medication <input name="after" required type="file" accept=".wav,audio/wav"></label>
<label>Session date <input name="date" type="date" required></label>
<button>Analyze recordings</button>
</form>
<p id="result" role="status" aria-live="polite"></p>
<table hidden>
<caption>Session history for this page</caption>
<thead><tr><th scope="col">Date</th><th scope="col">Before pitch (Hz)</th>
<th scope="col">After pitch (Hz)</th><th scope="col">Estimated subtotal</th></tr></thead>
<tbody></tbody>
</table>
<small>For research only. Use clinical assessments to make decisions about diagnosis or medication.</small>
</main>
<script>
const form = document.querySelector('form');
const result = document.querySelector('#result');
const hasModel = MODEL_AVAILABLE;
document.querySelector('#model-status').textContent = hasModel
  ? 'The research model estimates a 0–40 subtotal from ten survey items.'
  : 'Audio comparison mode. Load a trained model to estimate survey subtotals.';
const history = [];
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const date = form.elements.date.value;
  const before = form.elements.before.files[0];
  const after = form.elements.after.files[0];
  const button = form.querySelector('button');
  if (before.size + after.size + 4 > MAX_BYTES) {
    result.textContent = 'The two WAV files must total less than 16 MB.';
    return;
  }
  button.disabled = true;
  result.textContent = 'Analyzing…';
  try {
    const header = new ArrayBuffer(4);
    new DataView(header).setUint32(0, before.size);
    const response = await fetch('/analyze', {
      method: 'POST', headers: {'Content-Type': 'application/octet-stream'},
      body: new Blob([header, before, after])
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    const estimate = data.estimate == null ? 'Unavailable' : data.estimate.toFixed(1) + ' / 40';
    result.textContent = 'Median pitch: ' + data.before_pitch.toFixed(1) + ' Hz before, '
      + data.after_pitch.toFixed(1) + ' Hz after. Estimated survey subtotal: ' + estimate + '.';
    history.push([date, data.before_pitch.toFixed(1), data.after_pitch.toFixed(1), estimate]);
    history.sort((a, b) => a[0].localeCompare(b[0]));
    const body = document.querySelector('tbody');
    body.replaceChildren(...history.map(values => {
      const row = document.createElement('tr');
      for (const value of values) row.insertCell().textContent = value;
      return row;
    }));
    document.querySelector('table').hidden = false;
  } catch (error) {
    result.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
</script>
</html>
"""


class DemoHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, model, **kwargs):
        self.model = model
        super().__init__(*args, **kwargs)

    def reply(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        page = PAGE.replace("MODEL_AVAILABLE", json.dumps(self.model is not None))
        self.reply(200, "text/html; charset=utf-8", page.replace("MAX_BYTES", str(MAX_UPLOAD)).encode())

    def do_POST(self):
        if self.path != "/analyze" or self.headers.get_content_type() != "application/octet-stream":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 4 < size <= MAX_UPLOAD:
                raise ValueError("Upload two WAV files totaling less than 16 MB.")
            self.connection.settimeout(15)
            payload = self.rfile.read(size)
            if len(payload) != size:
                raise ValueError("The upload was incomplete.")
            boundary = 4 + struct.unpack_from(">I", payload)[0]
            if not 4 < boundary < size:
                raise ValueError("Two WAV files are required.")
            features = pair_features(BytesIO(payload[4:boundary]), BytesIO(payload[boundary:]))
            pitch_index = FEATURES.index("median_f0")
            estimate = float(predict(self.model, features)) if self.model is not None else None
            result = {"before_pitch": float(features[pitch_index]),
                      "after_pitch": float(features[pitch_index] + features[len(FEATURES) + pitch_index]),
                      "estimate": estimate}
        except (OSError, ValueError, EOFError, wave.Error) as exc:
            message = str(exc) or "Use valid PCM WAV files."
            self.reply(400, "application/json", json.dumps({"error": message}).encode())
            return
        self.reply(200, "application/json", json.dumps(result).encode())


def load_model(path):
    model = json.loads(path.read_text())
    if model["version"] != 1:
        raise ValueError("Unsupported model version.")
    for field in ("mean", "scale", "coef"):
        array = np.asarray(model[field], dtype=float)
        if array.shape != (2 * len(FEATURES),) or not np.isfinite(array).all():
            raise ValueError(f"Invalid model field {field}.")
    if min(model["scale"]) <= 0 or not 0 <= model["intercept"] <= MAX_SCORE:
        raise ValueError("Invalid model scale or intercept.")
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        model = load_model(args.model) if args.model else None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Could not load model: {exc}")
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(DemoHandler, model=model)) as server:
        print(f"Demo available at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
