
"""Authenticated FastAPI service for the Parkinson's voice model."""

import os
import traceback
import uuid
import wave
from contextlib import asynccontextmanager
from pathlib import Path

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


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str = Field(min_length=1, max_length=128)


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


def load_owned_session(user_id: str, session_id: str) -> dict:
    """Load a session only after confirming that it belongs to the user."""

    try:
        parsed_id = str(uuid.UUID(session_id))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid session ID.")

    result = (
        SUPABASE.table("voice_sessions")
        .select("id, user_id, modality, measurements, contributors")
        .eq("id", parsed_id)
        .eq("user_id", user_id)
        .execute()
    )

    if not result.data:
        raise HTTPException(status_code=404, detail="Session not found.")

    session = result.data[0]

    private_result = (
        SUPABASE.table("voice_session_private")
        .select("estimated_subtotal")
        .eq("session_id", parsed_id)
        .execute()
    )

    if not private_result.data:
        raise HTTPException(status_code=500, detail="Private session context is unavailable.")

    # This value is used internally by the chatbot only.
    session["estimated_subtotal"] = private_result.data[0]["estimated_subtotal"]

    return session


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


@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    authorization: str | None = Header(default=None),
):
    if SUPABASE is None:
        raise HTTPException(status_code=503, detail="Service is not ready.")

    user_id = await run_in_threadpool(authenticate_user, authorization)

    try:
        session = await run_in_threadpool(
            load_owned_session,
            user_id,
            request.session_id,
        )

        result = await run_in_threadpool(
            agent_respond,
            request.message,
            [session],
        )

        # The agent's existing score-protection safeguards remain in place.
        return {
            "status": "success",
            "session_id": request.session_id,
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
