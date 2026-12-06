/** Browser client for the Python tracker behind a same-origin proxy. */
const apiPath = "/voice-api";
const maxUploadBytes = 16 * 1024 * 1024;

async function readResult(response) {
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.error || `Voice tracker request failed (${response.status}).`);
  }
  if (data === null) {
    throw new Error("Voice tracker returned an unexpected response. Check the API proxy.");
  }
  return data;
}

export async function analyzeVoice(wav, sessionDate) {
  if (!wav?.size || wav.size > maxUploadBytes) {
    throw new Error("Choose a WAV file no larger than 16 MiB.");
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(sessionDate)) {
    throw new Error("Choose a session date.");
  }
  return readResult(await fetch(`${apiPath}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream", "X-Session-Date": sessionDate },
    body: wav,
  }));
}

export async function loadVoiceHistory() {
  return readResult(await fetch(`${apiPath}/history`, { cache: "no-store" }));
}

export const doctorReportUrl = `${apiPath}/report`;
