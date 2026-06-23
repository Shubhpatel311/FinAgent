"""
news_sentiment.py — FinBERT News Sentiment Analysis Tool

LangChain @tool that fetches recent news headlines via NewsAPI and runs
FinBERT (yiyanghkust/finbert-tone) sentiment analysis on them.

Uses lazy model loading — FinBERT is only downloaded/loaded on the first
call to get_news_sentiment, keeping app startup instant.

Returns:
    { ticker, headlines_analyzed, dominant_sentiment, sentiment_score,
      sample_headlines, positive, negative, neutral, source }
"""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import tool

from agent.retry import DataUnavailableError
from config import get_settings

logger = logging.getLogger(__name__)

# ── Lazy-loaded model cache ──────────────────────────────────────────────────
_tokenizer = None
_model = None


def _load_finbert():
    """Load FinBERT model and tokenizer on first use (lazy loading)."""
    global _tokenizer, _model
    if _tokenizer is not None and _model is not None:
        return _tokenizer, _model

    logger.info("Loading FinBERT model (first-time download may take a minute)...")
    try:
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        _tokenizer = AutoTokenizer.from_pretrained("yiyanghkust/finbert-tone")
        _model = AutoModelForSequenceClassification.from_pretrained("yiyanghkust/finbert-tone")
        logger.info("FinBERT model loaded successfully.")
    except Exception as e:
        logger.error("Failed to load FinBERT: %s", e)
        raise DataUnavailableError(
            source="FinBERT",
            detail=f"Failed to load FinBERT model: {e}"
        )
    return _tokenizer, _model


def _analyze_sentiment(headlines: list[str]) -> dict[str, Any]:
    """
    Run FinBERT inference on a list of headlines.

    Returns counts and scores for positive, negative, neutral sentiments.
    """
    import torch
    from torch.nn.functional import softmax

    tokenizer, model = _load_finbert()

    if not headlines:
        return {
            "positive": 0, "negative": 0, "neutral": 0,
            "dominant_sentiment": "neutral",
            "sentiment_score": 0.0,
        }

    # Batch inference
    inputs = tokenizer(
        headlines,
        padding=True,
        truncation=True,
        max_length=128,
        return_tensors="pt",
    )

    with torch.no_grad():
        outputs = model(**inputs)
        probs = softmax(outputs.logits, dim=-1)

    # FinBERT labels: positive=0, negative=1, neutral=2
    label_map = {0: "positive", 1: "negative", 2: "neutral"}
    predictions = torch.argmax(probs, dim=-1).tolist()

    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for pred in predictions:
        counts[label_map[pred]] += 1

    total = len(predictions)
    # Sentiment score: +1 for positive, -1 for negative, 0 for neutral
    score = (counts["positive"] - counts["negative"]) / total if total > 0 else 0.0

    if counts["positive"] > counts["negative"] and counts["positive"] > counts["neutral"]:
        dominant = "positive"
    elif counts["negative"] > counts["positive"] and counts["negative"] > counts["neutral"]:
        dominant = "negative"
    else:
        dominant = "neutral"

    return {
        **counts,
        "dominant_sentiment": dominant,
        "sentiment_score": round(score, 4),
    }


def _fetch_news(ticker: str, days: int = 1) -> list[dict[str, str]]:
    """
    Fetch news headlines from NewsAPI for a given ticker.

    Returns a list of dicts with 'title' and 'description' keys.
    """
    settings = get_settings()
    api_key = settings.NEWS_API_KEY

    if not api_key:
        raise DataUnavailableError(
            source="NewsAPI",
            detail="NEWS_API_KEY is not set. Cannot fetch news headlines.",
        )

    from datetime import datetime, timedelta
    from newsapi import NewsApiClient

    newsapi = NewsApiClient(api_key=api_key)

    to_date = datetime.utcnow()
    from_date = to_date - timedelta(days=days)

    try:
        response = newsapi.get_everything(
            q=ticker,
            from_param=from_date.strftime("%Y-%m-%d"),
            to=to_date.strftime("%Y-%m-%d"),
            language="en",
            sort_by="relevancy",
            page_size=20,
        )
    except Exception as e:
        raise DataUnavailableError(
            source="NewsAPI",
            detail=f"Failed to fetch news for '{ticker}': {e}",
        )

    articles = response.get("articles", [])
    return [
        {
            "title": a.get("title", ""),
            "description": a.get("description", ""),
        }
        for a in articles
        if a.get("title")
    ]


@tool
def get_news_sentiment(ticker: str, days: int = 1) -> dict[str, Any]:
    """Analyze recent news sentiment for a stock ticker using FinBERT NLP.

    Fetches headlines from NewsAPI and runs FinBERT (yiyanghkust/finbert-tone)
    sentiment analysis. Returns sentiment distribution and dominant sentiment.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA", "AAPL").
        days: Number of days to look back for news (default: 1).
    """
    try:
        articles = _fetch_news(ticker, days)
        headlines = [a["title"] for a in articles if a.get("title")]

        if not headlines:
            return {
                "ticker": ticker.upper(),
                "headlines_analyzed": 0,
                "dominant_sentiment": "unavailable",
                "sentiment_score": 0.0,
                "sample_headlines": [],
                "positive": 0, "negative": 0, "neutral": 0,
                "source": "NewsAPI (no headlines found)",
            }

        sentiment = _analyze_sentiment(headlines)

        return {
            "ticker": ticker.upper(),
            "headlines_analyzed": len(headlines),
            "dominant_sentiment": sentiment["dominant_sentiment"],
            "sentiment_score": sentiment["sentiment_score"],
            "sample_headlines": headlines[:5],
            "positive": sentiment["positive"],
            "negative": sentiment["negative"],
            "neutral": sentiment["neutral"],
            "source": "NewsAPI + FinBERT",
        }

    except DataUnavailableError:
        raise
    except Exception as e:
        raise DataUnavailableError(
            source="news_sentiment",
            detail=f"Sentiment analysis failed for '{ticker}': {e}",
        )
