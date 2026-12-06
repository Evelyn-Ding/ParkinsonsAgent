# Connect the tracker to an existing Lovable project

Use the Lovable project for the interface and the Python project for
feature extraction, ridge inference, local SQLite history, and the doctor
report. The following setup runs both projects on one machine for a demo.

## 1. Get the two codebases

Ask the Lovable project owner to invite you or share its connected GitHub
repository. If it has no Git link, the owner can use **More → Developer →
Git** to connect GitHub and sync the project. Keep that frontend repository
and ParkinsonsAgent as sibling folders. [Lovable GitHub sync](https://docs.lovable.dev/integrations/github)

## 2. Start the Python backend

From the ParkinsonsAgent checkout, run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python parkinsons_voice_tracker.py --port 8001 --model private/ridge_v2/before_model.json
```

Place an authorized copy of the trained model JSON at that private path on
the demo machine. Starting without the model option enables acoustic
measurements alone. Training exports and recordings are unnecessary for
running inference once the JSON is available.

## 3. Connect the Lovable UI in local development

Copy `voiceTrackerClient.mjs` from this folder into the frontend's
`src/lib/` directory. For a Vite frontend, merge the proxy below into the
existing Vite config. Preserve any existing server settings and plugins.

```js
server: {
  proxy: {
    "/voice-api": {
      target: "http://127.0.0.1:8001",
      changeOrigin: true,
      rewrite: (path) => path.replace(/^\/voice-api/, ""),
    },
  },
}
```

Install the frontend dependencies using its lockfile and start its
development server. Open that local URL in the browser. Wire the frontend
to the adapter as follows:

| User action | Adapter call or link | Data |
|---|---|---|
| Analyze a recording | `analyzeVoice(wavBlob, "2026-12-06")` | Sends a PCM WAV and ISO session date. Returns seven acoustic measurements and, with a model, an estimated survey subtotal and signed feature contributions. |
| Show or refresh history | `loadVoiceHistory()` | Returns local SQLite sessions in date order, including the saved acoustic values and optional estimated subtotal. |
| Create report for doctor | `doctorReportUrl` | Opens the formatted report. The report page provides printing and saving as PDF through the browser. |

The microphone path should supply mono PCM WAV bytes. Browser
`MediaRecorder` output may be WebM and needs conversion before posting.
See `parkinsons_voice_tracker.py` for the existing browser capture and
conversion code. Label the estimate as an exploratory ten-item MDS-UPDRS
Part II subtotal. Leave LLM analysis as a placeholder.

## 4. Package for a hosted demo if needed

A published Lovable preview cannot use your machine's loopback endpoint as
a shared backend. A hosted integration needs a separate HTTPS Python
service, authenticated requests, and history and report queries scoped
to the signed-in user. The current server and SQLite history are designed
for a local, single-user demo. For hosted Lovable deployments, use a
server-side connector or proxy so backend credentials remain server-side.
Deploy only authorized model artifacts and keep session data out of Git.
[Lovable API integration guide](https://docs.lovable.dev/integrations/introduction)
