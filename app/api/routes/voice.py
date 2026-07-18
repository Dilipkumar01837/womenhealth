"""
Voice API endpoints for NurtureHer.

Provides:
  POST /voice/transcribe  — converts audio to text (Whisper STT)
  POST /voice/synthesize  — converts text to speech (gTTS, base64 MP3)

Both endpoints support language selection (en / hi / kn) and are
available to authenticated users of all roles.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.models.user import User
from app.services.voice_service import VoiceService

router = APIRouter(prefix="/voice", tags=["Voice (STT/TTS)"])

# ---------------------------------------------------------------------------
# Request/Response schemas (inline, voice-specific)
# ---------------------------------------------------------------------------


class TranscribeResponse(BaseModel):
    text: str
    language: str
    source: str = "whisper"


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="en", min_length=2, max_length=16)


class SynthesizeResponse(BaseModel):
    audio_base64: str           # base64-encoded MP3
    language: str
    format: str = "mp3"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    summary="Speech to text (Whisper)",
    description=(
        "Upload an audio file (WebM, WAV, MP3, OGG, M4A) and receive the "
        "transcribed text. Supports English (`en`), Hindi (`hi`), and "
        "Kannada (`kn`). Audio is processed locally — no external service "
        "required when faster-whisper is installed."
    ),
)
async def transcribe(
    audio: UploadFile = File(..., description="Audio file to transcribe"),
    language: str = Form(default="en", min_length=2, max_length=16),
    user: User = Depends(get_current_user),
) -> TranscribeResponse:
    """Transcribe uploaded audio to text using faster-whisper."""
    content = await audio.read()
    service = VoiceService()
    text = await service.transcribe(content, language)
    return TranscribeResponse(text=text, language=language)


@router.post(
    "/synthesize",
    response_model=SynthesizeResponse,
    summary="Text to speech (gTTS)",
    description=(
        "Convert text to spoken audio. Returns a base64-encoded MP3. "
        "Supported languages: English (`en`), Hindi (`hi`), Kannada (`kn`)."
    ),
)
async def synthesize(
    payload: SynthesizeRequest,
    user: User = Depends(get_current_user),
) -> SynthesizeResponse:
    """Synthesise text to base64-encoded MP3 audio."""
    service = VoiceService()
    audio_b64 = await service.synthesize(payload.text, payload.language)
    return SynthesizeResponse(
        audio_base64=audio_b64,
        language=payload.language,
    )
