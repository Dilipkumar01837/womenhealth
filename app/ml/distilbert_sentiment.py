"""
DistilBERT-based sentiment analysis for NurtureHer PPD detection.

Uses the distilbert-base-uncased-finetuned-sst-2-english model for
clinical-grade sentiment scoring. Falls back to keyword analysis when
the model is unavailable (e.g., offline environments or 2G connections).

Design:
- Singleton pattern avoids repeated model loads (expensive: ~260 MB).
- Returns both label ("positive" | "negative" | "neutral") and a
  confidence score in [0, 1] for use in the dual-risk ensemble.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SentimentResult:
    """Result returned by the sentiment analyser."""

    label: str          # "positive" | "negative" | "neutral"
    confidence: float   # 0.0 – 1.0
    source: str         # "distilbert" | "keyword"


# ---------------------------------------------------------------------------
# Keyword fallback (preserves original logic from ml/sentiment.py)
# ---------------------------------------------------------------------------

_NEGATIVE_WORDS = {
    "sad", "hopeless", "anxious", "worthless", "cry", "tired", "alone",
    "angry", "panic", "overwhelmed", "depressed", "helpless", "exhausted",
    "desperate", "suicidal", "self-harm", "hurting", "empty", "numb",
}
_POSITIVE_WORDS = {
    "happy", "calm", "supported", "hopeful", "good", "better", "loved",
    "safe", "grateful", "joyful", "peaceful", "energetic", "confident",
    "blessed", "relieved", "strong",
}


def _keyword_sentiment(text: str) -> SentimentResult:
    """Keyword-based fallback that mirrors the original sentiment.py logic."""
    words = {word.strip(".,!?;:").lower() for word in text.split()}
    neg = len(words & _NEGATIVE_WORDS)
    pos = len(words & _POSITIVE_WORDS)
    total = max(neg + pos, 1)
    if neg > pos:
        conf = round(neg / total, 2)
        return SentimentResult("negative", conf, "keyword")
    if pos > neg:
        conf = round(pos / total, 2)
        return SentimentResult("positive", conf, "keyword")
    return SentimentResult("neutral", 0.5, "keyword")


# ---------------------------------------------------------------------------
# DistilBERT singleton
# ---------------------------------------------------------------------------

_pipeline: Optional[object] = None
_pipeline_loaded: bool = False
_pipeline_available: bool = True  # set to False if import fails


def _load_pipeline() -> None:
    """Lazy-load the HuggingFace pipeline exactly once per process."""
    global _pipeline, _pipeline_loaded, _pipeline_available
    if _pipeline_loaded:
        return
    _pipeline_loaded = True
    try:
        from transformers import pipeline  # type: ignore

        _pipeline = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english",
            # Use CPU explicitly; production GPU can be enabled via device=0
            device=-1,
            truncation=True,
            max_length=512,
        )
        logger.info("DistilBERT sentiment pipeline loaded successfully.")
    except Exception as exc:
        _pipeline_available = False
        logger.warning(
            "DistilBERT unavailable (%s). Falling back to keyword analysis.", exc
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def analyze_sentiment(text: str | None) -> SentimentResult:
    """
    Analyse the sentiment of a text string.

    Parameters
    ----------
    text:
        Free-form text (e.g. a journal entry). ``None`` or empty string
        returns a neutral result with 0.5 confidence.

    Returns
    -------
    SentimentResult
        Sentiment label, confidence score, and the analysis source.
    """
    if not text or not text.strip():
        return SentimentResult("neutral", 0.5, "keyword")

    _load_pipeline()

    if not _pipeline_available or _pipeline is None:
        return _keyword_sentiment(text)

    try:
        results = _pipeline(text[:512])  # type: ignore[operator]
        if results and isinstance(results, list):
            top = results[0]
            raw_label: str = top.get("label", "NEUTRAL").upper()
            score: float = round(float(top.get("score", 0.5)), 4)
            label = "negative" if "NEG" in raw_label else "positive" if "POS" in raw_label else "neutral"
            return SentimentResult(label, score, "distilbert")
    except Exception as exc:
        logger.warning("DistilBERT inference failed (%s); falling back to keyword.", exc)

    return _keyword_sentiment(text)


def analyze_sentiment_simple(text: str | None) -> str:
    """
    Convenience wrapper for backward-compatible callers that only need the
    label string. Replaces the old ``ml.sentiment.analyze_sentiment`` signature.
    """
    return analyze_sentiment(text).label
