"""
Review request/response schemas.
"""

import uuid
from datetime import datetime
from pydantic import BaseModel
from typing import Literal


class ReviewCreate(BaseModel):
    """For manual review creation (testing)."""
    business_id: uuid.UUID
    reviewer_name: str
    rating: float
    text: str | None = None
    review_date: datetime | None = None


class ReviewResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    platform: str
    reviewer_name: str | None
    rating: float
    text: str | None
    review_date: datetime
    sentiment: str | None
    has_response: bool
    created_at: datetime
    synced_at: datetime | None
    response: "ResponseBrief | None" = None

    class Config:
        from_attributes = True


class ResponseBrief(BaseModel):
    id: uuid.UUID
    text: str
    ai_provider: str | None
    tone: str | None
    published: bool

    class Config:
        from_attributes = True


class ReviewListParams(BaseModel):
    sentiment: Literal["positive", "negative", "neutral"] | None = None
    rating: int | None = None
    has_response: bool | None = None
    business_id: uuid.UUID | None = None
    search: str | None = None
    sort: str = "created_at"
    order: Literal["asc", "desc"] = "desc"
    page: int = 1
    limit: int = 20


# Fix forward reference
ReviewResponse.model_rebuild()
