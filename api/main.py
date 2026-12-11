
"""Authenticated FastAPI service for the Parkinson's voice model."""

import os
import traceback
import uuid
from typing import Literal
import wave
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from supabase import create_client

from agent import respond as agent_respond
from api.prediction import analyze_recording_internal, load_model

MAX_UPLOAD_BYTES = 10 * 1024 * 1024

MODEL = None
SUPABASE = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global MODEL, SUPABASE

    MODEL = load_model()

    supabase_url = os.getenv("SUPABASE_URL")
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not supabase_url or not service_role_key:
        raise RuntimeError("Supabase server environment variables are missing.")

    SUPABASE = create_client(supabase_url, service_role_key)

    yield

    MODEL = None
    SUPABASE = None


app = FastAPI(
    title="Parkinson's Voice Analysis API",
    version="2.0.0",
    lifespan=lifespan,
)

class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    
allowed_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


def authenticate_user(authorization: str | None) -> str:
    """Validate the Supabase access token and return its user ID."""

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")

    token = authorization.removeprefix("Bearer ").strip()

    if not token:
        raise HTTPException(status_code=401, detail="Invalid access token.")

    try:
        result = SUPABASE.auth.get_user(token)
        user = result.user

        if user is None:
            raise HTTPException(status_code=401, detail="Invalid access token.")

        return str(user.id)

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired access token.")


def save_analysis(user_id: str, internal_result: dict) -> str:
    """Save public measurements and the private estimate separately."""

    session_id = str(uuid.uuid4())
    measurements = internal_result["measurements"]

    # Only map fields that have a meaningful equivalent.
    public_record = {
        "id": session_id,
        "user_id": user_id,
        "modality": "voice",
        "measurements": measurements,
        "contributors": internal_result["contributors"],
        "pitch_hz": measurements.get("median_f0"),
        "pitch_variability": measurements.get("f0_iqr"),
        "duration_sec": measurements.get("duration"),
    }

    SUPABASE.table("voice_sessions").insert(public_record).execute()

    try:
        SUPABASE.table("voice_session_private").insert({
            "session_id": session_id,
            "estimated_subtotal": internal_result["estimated_subtotal"],
        }).execute()

    except Exception:
        # Avoid leaving a public session without its private record.
        SUPABASE.table("voice_sessions").delete().eq("id", session_id).eq(
            "user_id", user_id
        ).execute()
        raise

    return session_id



def _fetch_user_sessions(table: str, user_id: str) -> list[dict]:
    """Fetch every session belonging to one authenticated user, in pages."""

    rows = []
    page_size = 1000
    offset = 0

    while True:
        result = (
            SUPABASE.table(table)
            .select("*")
            .eq("user_id", user_id)
            .range(offset, offset + page_size - 1)
            .execute()
        )

        batch = result.data or []
        rows.extend(batch)

        if len(batch) < page_size:
            break

        offset += page_size

    return rows


def _session_date(session: dict) -> str:
    """Return the best available timestamp for chronological sorting."""

    for field in ("recorded_at", "created_at", "completed_at", "timestamp", "date"):
        value = session.get(field)
        if value:
            return str(value)

    return ""


def load_owned_session(user_id: str, session_id: str) -> list[dict]:
    """Verify the selected session, then load the user's complete history."""

    try:
        parsed_id = str(uuid.UUID(session_id))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid session ID.")

    # First verify that the requested session belongs to this user.
    selected_result = (
        SUPABASE.table("voice_sessions")
        .select("*")
        .eq("id", parsed_id)
        .eq("user_id", user_id)
        .execute()
    )

    if not selected_result.data:
        raise HTTPException(status_code=404, detail="Session not found.")

    # Retrieve all historical voice and tapping sessions for this user.
    voice_sessions = _fetch_user_sessions("voice_sessions", user_id)
    tapping_sessions = _fetch_user_sessions("tap_sessions", user_id)

    # Retrieve private estimates for voice sessions only.
    # These remain backend-only and are never returned to the frontend.
    private_estimates = {}

    voice_ids = [row["id"] for row in voice_sessions if row.get("id")]

    for start in range(0, len(voice_ids), 100):
        batch_ids = voice_ids[start:start + 100]

        private_result = (
            SUPABASE.table("voice_session_private")
            .select("session_id, estimated_subtotal")
            .in_("session_id", batch_ids)
            .execute()
        )

        for row in private_result.data or []:
            private_estimates[row["session_id"]] = row["estimated_subtotal"]

    if parsed_id not in private_estimates:
        raise HTTPException(
            status_code=500,
            detail="Private session context is unavailable.",
        )

    for session in voice_sessions:
        session["modality"] = "voice"
        session["estimated_subtotal"] = private_estimates.get(session["id"])

    for session in tapping_sessions:
        session["modality"] = "tapping"

    # Combine and sort the two modalities chronologically.
    all_sessions = voice_sessions + tapping_sessions
    all_sessions.sort(key=_session_date)

    return all_sessions

def load_owned_sessions(user_id: str) -> list[dict]:
    """Load all voice and tapping sessions belonging to this user."""

    voice_sessions = _fetch_user_sessions("voice_sessions", user_id)
    tapping_sessions = _fetch_user_sessions("tap_sessions", user_id)

    # Load private estimates internally for voice sessions only.
    # These must never be returned to the frontend.
    private_estimates = {}

    voice_ids = [
        row["id"]
        for row in voice_sessions
        if row.get("id")
    ]

    for start in range(0, len(voice_ids), 100):
        batch_ids = voice_ids[start:start + 100]

        private_result = (
            SUPABASE.table("voice_session_private")
            .select("session_id, estimated_subtotal")
            .in_("session_id", batch_ids)
            .execute()
        )

        for row in private_result.data or []:
            private_estimates[row["session_id"]] = row["estimated_subtotal"]

    for session in voice_sessions:
        session["modality"] = "voice"
        session["estimated_subtotal"] = private_estimates.get(session["id"])

    for session in tapping_sessions:
        session["modality"] = "tapping"

    all_sessions = voice_sessions + tapping_sessions
    all_sessions.sort(key=_session_date)

    return all_sessions

@app.get("/")
def root():
    return {"status": "running", "service": "voice-analysis-api"}


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model_loaded": MODEL is not None,
        "database_configured": SUPABASE is not None,
    }


@app.post("/api/voice/analyze")
async def analyze_voice(
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
):
    if MODEL is None or SUPABASE is None:
        raise HTTPException(status_code=503, detail="Service is not ready.")

    user_id = await run_in_threadpool(authenticate_user, authorization)

    audio_suffix = Path(file.filename or "").suffix.lower()

    if audio_suffix not in {".wav", ".m4a", ".mp3", ".webm"}:
        raise HTTPException(
            status_code=400,
            detail="Please upload a WAV, M4A, MP3, or WebM recording.",
        )

    audio_bytes = await file.read(MAX_UPLOAD_BYTES + 1)

    if len(audio_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Recording exceeds the 10 MB limit.")

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        internal_result = await run_in_threadpool(
            analyze_recording_internal,
            audio_bytes,
            MODEL,
            audio_suffix=audio_suffix,
        )

        session_id = await run_in_threadpool(
            save_analysis,
            user_id,
            internal_result,
        )

        # Never return the private estimate to the frontend.
        return {
            "status": "success",
            "session_id": session_id,
            "measurements": internal_result["measurements"],
            "contributors": internal_result["contributors"],
            "notice": (
                "Research-prototype acoustic analysis. "
                "This is not a clinical diagnosis."
            ),
        }

    except HTTPException:
        raise
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Audio analysis is unavailable.") from exc
    except (ValueError, OSError, EOFError, wave.Error) as exc:
        raise HTTPException(status_code=422, detail="The recording could not be analyzed.") from exc
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Unable to analyze and save the recording.") from exc

def build_activity_summary(sessions):
    """Calculate recording activity for the current day."""

    today = datetime.now(
        ZoneInfo("America/New_York")
    ).date()

    summary = {
        "today": today.isoformat(),
        "timezone": "America/New_York",
        "recordings_today": {
            "voice": 0,
            "tapping": 0,
        },
        "total_recordings": {
            "voice": 0,
            "tapping": 0,
        },
    }

    for session in sessions:
        modality = session.get("modality")

        if modality not in {"voice", "tapping"}:
            continue

        summary["total_recordings"][modality] += 1

        timestamp = (
            session.get("recorded_at")
            or session.get("created_at")
            or session.get("completed_at")
            or session.get("timestamp")
            or session.get("date")
        )

        if not timestamp:
            continue

        try:
            recorded_at = datetime.fromisoformat(
                str(timestamp).replace("Z", "+00:00")
            )

            if recorded_at.tzinfo is None:
                recorded_at = recorded_at.replace(
                    tzinfo=ZoneInfo("UTC")
                )

            local_date = recorded_at.astimezone(
                ZoneInfo("America/New_York")
            ).date()

            if local_date == today:
                summary["recordings_today"][modality] += 1

        except (ValueError, TypeError):
            continue

    return summary


@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    authorization: str | None = Header(default=None),
):
    if SUPABASE is None:
        raise HTTPException(
            status_code=503,
            detail="Service is not ready.",
        )

    user_id = await run_in_threadpool(
        authenticate_user,
        authorization,
    )

    try:
        # Retrieve only this authenticated user's data.
        sessions = await run_in_threadpool(
            load_owned_sessions,
            user_id,
        )

        activity_summary = build_activity_summary(sessions)

        print("CHAT ACTIVITY SUMMARY:", activity_summary)

        # Preserve the conversation's user/assistant turns.
        conversation = "\n\n".join(
            f"{item.role.capitalize()}: {item.content}"
            for item in request.messages
        )

        result = await run_in_threadpool(
            agent_respond,
            conversation,
            sessions,
            activity_summary,
        )

        return {
            "status": "success",
            "response": result["summary"],
            "sources": result["sources"],
        }

    except HTTPException:
        raise

    except Exception:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail="Unable to generate a chatbot response.",
        )
