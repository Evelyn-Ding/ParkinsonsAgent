"""FastAPI service for the Parkinson's voice research prototype."""

import os
import traceback
import uuid
import wave
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import respond as agent_respond
from api.prediction import analyze_recording_internal, load_model

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

MODEL = None
# Temporary backend-only session storage for local testing.
# Never return these records directly to the frontend.
SESSION_CONTEXT = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    global MODEL
    MODEL = load_model()
    yield
    MODEL = None


app = FastAPI(
    title="Parkinson's Voice Analysis API",
    version="1.0.0",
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


@app.get("/")
def root():
    return {"status": "running", "service": "voice-analysis-api"}


@app.get("/health")
def health():
    return {"status": "healthy", "model_loaded": MODEL is not None}


@app.post("/api/voice/analyze")
async def analyze_voice(file: UploadFile = File(...)):
    if MODEL is None:
        raise HTTPException(status_code=503, detail="Model is not loaded.")

    audio_suffix = Path(file.filename or "").suffix.lower()
    if audio_suffix not in {".wav", ".m4a", ".mp3"}:
        raise HTTPException(
            status_code=400,
            detail="Please upload a PCM WAV, M4A, or MP3 recording.",
        )

    audio_bytes = await file.read(MAX_UPLOAD_BYTES + 1)

    if len(audio_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Recording exceeds the 10 MB upload limit.",
        )

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        internal_result = await run_in_threadpool(
            analyze_recording_internal, audio_bytes, MODEL, audio_suffix=audio_suffix
        )

        # Create a unique session ID.
        session_id = str(uuid.uuid4())

        # Store the complete result privately for backend chatbot use.
        SESSION_CONTEXT[session_id] = {
            "modality": "voice",
            "measurements": internal_result["measurements"],
            "contributors": internal_result["contributors"],
            "estimated_subtotal": internal_result["estimated_subtotal"],
        }

        # Return only approved information to the frontend.
        return {
            "status": "success",
            "session_id": session_id,
            "measurements": internal_result["measurements"],
            "contributors": internal_result["contributors"],
            "notice": "Research-prototype acoustic analysis. This is not a clinical diagnosis."
        }

    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    except (ValueError, OSError, EOFError, wave.Error) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"{type(exc).__name__}: {str(exc)}"
        ) from exc
        

@app.post("/api/chat")
async def chat(request: ChatRequest):

    session = SESSION_CONTEXT.get(request.session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found. Please upload a recording first."
        )

    try:
        result = await run_in_threadpool(
            agent_respond,
            request.message,
            [session],
        )

        return {
            "status": "success",
            "session_id": request.session_id,
            "response": result["summary"],
            "sources": result["sources"],
        }

    except Exception:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail="Unable to generate a chatbot response."
        )
