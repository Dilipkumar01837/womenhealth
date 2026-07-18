"""
Voice Services — Speech-to-Text and Text-to-Speech.

Speech-to-Text:
    Uses faster-whisper (WhisperModel, tiny variant) which runs on CPU
    without a GPU. Supports Kannada (kn), Hindi (hi), and English (en).
    Falls back to a stub transcription if the package is unavailable.

Text-to-Speech:
    Uses gTTS (Google Text-to-Speech) to produce MP3 audio bytes,
    returned as base64-encoded strings.  Falls back to a plaintext
    base64 stub when gTTS is unavailable.

Audio preprocessing:
    Accepts WebM/Opus (common browser recording format) or raw WAV bytes.
    Converts to PCM WAV via pydub when available.
"""

from __future__ import annotations

import base64
import io
import logging
import tempfile
from pathlib import Path
from typing import Optional

from app.services.translation_service import TranslationService

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Language code normalisation
# ---------------------------------------------------------------------------

_WHISPER_LANG_MAP = {
    "en": "en",
    "hi": "hi",
    "kn": "kn",
    "kannada": "kn",
    "hindi": "hi",
    "english": "en",
}


def _whisper_language(lang: str) -> str:
    return _WHISPER_LANG_MAP.get(lang.lower().strip(), "en")


# ---------------------------------------------------------------------------
# Speech-to-Text (faster-whisper)
# ---------------------------------------------------------------------------

_whisper_model: Optional[object] = None
_whisper_loaded: bool = False
_whisper_available: bool = True


def _load_whisper() -> None:
    global _whisper_model, _whisper_loaded, _whisper_available
    if _whisper_loaded:
        return
    _whisper_loaded = True
    try:
        from faster_whisper import WhisperModel  # type: ignore

        _whisper_model = WhisperModel(
            "tiny",
            device="cpu",
            compute_type="int8",   # fast CPU inference
        )
        logger.info("faster-whisper 'tiny' model loaded (CPU/int8).")
    except Exception as exc:
        _whisper_available = False
        logger.warning("faster-whisper unavailable (%s); using stub STT.", exc)


def _audio_to_wav(content: bytes) -> bytes:
    """
    Convert browser audio (WebM/Opus/MP4/etc.) to 16 kHz mono WAV
    using pydub + ffmpeg.  Returns input bytes unchanged on failure.
    """
    try:
        from pydub import AudioSegment  # type: ignore

        audio = AudioSegment.from_file(io.BytesIO(content))
        audio = audio.set_frame_rate(16000).set_channels(1)
        buf = io.BytesIO()
        audio.export(buf, format="wav")
        return buf.getvalue()
    except Exception as exc:
        logger.debug("pydub conversion failed (%s); passing raw bytes.", exc)
        return content


class SpeechToTextService:
    """Transcribes audio bytes to text using faster-whisper."""

    async def transcribe(self, content: bytes, language: str) -> str:
        normalized_lang = TranslationService().normalize_language(language)
        whisper_lang = _whisper_language(normalized_lang)

        logger.info(
            "STT request: bytes=%d language=%s whisper_lang=%s",
            len(content), normalized_lang, whisper_lang,
        )

        _load_whisper()

        if not _whisper_available or _whisper_model is None:
            return f"[Transcription unavailable] Language: {whisper_lang}. Audio size: {len(content)} bytes."

        wav_bytes = _audio_to_wav(content)

        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp.write(wav_bytes)
                tmp_path = tmp.name

            segments, info = _whisper_model.transcribe(  # type: ignore[union-attr]
                tmp_path,
                language=whisper_lang,
                beam_size=1,           # fast inference
                vad_filter=True,       # skip silence
            )
            Path(tmp_path).unlink(missing_ok=True)

            text = " ".join(seg.text.strip() for seg in segments).strip()
            if not text:
                return "[No speech detected in the audio.]"
            logger.info("STT result: %s chars, lang=%s", len(text), info.language)
            return text

        except Exception as exc:
            logger.exception("Whisper transcription failed: %s", exc)
            return f"[Transcription error: {exc}]"


# ---------------------------------------------------------------------------
# Text-to-Speech (gTTS)
# ---------------------------------------------------------------------------

_GTTS_LANG_MAP = {"kn": "kn", "hi": "hi", "en": "en"}


class TextToSpeechService:
    """Synthesises text to MP3 audio bytes encoded as base64."""

    async def synthesize(self, text: str, language: str) -> str:
        normalized_language = TranslationService().normalize_language(language)
        gtts_lang = _GTTS_LANG_MAP.get(normalized_language, "en")
        logger.info("TTS request: lang=%s chars=%d", gtts_lang, len(text))

        try:
            from gtts import gTTS  # type: ignore

            tts = gTTS(text=text, lang=gtts_lang, slow=False)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            audio_bytes = buf.getvalue()
            return base64.b64encode(audio_bytes).decode("ascii")
        except Exception as exc:
            logger.warning("gTTS failed (%s); returning text stub.", exc)
            return base64.b64encode(
                f"[{normalized_language}] {text}".encode("utf-8")
            ).decode("ascii")


# ---------------------------------------------------------------------------
# Combined VoiceService
# ---------------------------------------------------------------------------


class VoiceService:
    def __init__(self) -> None:
        self.stt = SpeechToTextService()
        self.tts = TextToSpeechService()

    async def transcribe(self, content: bytes, language: str) -> str:
        return await self.stt.transcribe(content, language)

    async def synthesize(self, text: str, language: str) -> str:
        return await self.tts.synthesize(text, language)

