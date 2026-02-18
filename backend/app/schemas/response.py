"""
AI response generation and response management schemas.
"""

import uuid
from datetime import datetime
from pydantic import BaseModel
from typing import Literal


class GenerateRequest(BaseModel):
    review_id: uuid.UUID
    tone: Literal["formal", "friendly"] = "friendly"
    ai_provider: Literal["claude", "openai", "auto"] = "auto"


class AIVariant(BaseModel):
    text: str
    provider: str
    variant_number: int


class GenerateResponse(BaseModel):
    variants: list[AIVariant]
    generation_time_ms: int


class ResponseCreate(BaseModel):
    review_id: uuid.UUID
    text: str
    ai_provider: str | None = None
    tone: str | None = None
    publish: bool = True


class ResponseUpdate(BaseModel):
    text: str | None = None


class ResponseOut(BaseModel):
    id: uuid.UUID
    review_id: uuid.UUID
    text: str
    ai_provider: str | None
    tone: str | None
    published: bool
    published_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True
