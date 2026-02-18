"""
Sentiment analysis service.
Phase 1: Rule-based (rating).
Phase 4+: NLP-enhanced using AI.
"""


def analyze_sentiment(rating: float, text: str | None = None) -> str:
    """
    Classify review sentiment based on rating.
    Returns: 'positive', 'negative', or 'neutral'.
    """
    if rating >= 4.0:
        return "positive"
    elif rating <= 2.0:
        return "negative"
    else:
        return "neutral"


def get_urgency(rating: float, text: str | None = None) -> str:
    """
    Determine review urgency for prioritization.
    """
    if rating <= 1.0 and text and len(text) > 100:
        return "high"
    elif rating <= 2.0:
        return "medium"
    else:
        return "low"
