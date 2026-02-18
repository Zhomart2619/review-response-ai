"""
Business request/response schemas.
"""

import uuid
from datetime import datetime
from pydantic import BaseModel


class BusinessCreate(BaseModel):
    name: str
    google_location_id: str | None = None
    description: str | None = None
    address: str | None = None
    phone: str | None = None


class BusinessUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    address: str | None = None
    phone: str | None = None


class BusinessResponse(BaseModel):
    id: uuid.UUID
    name: str
    google_location_id: str | None
    description: str | None
    address: str | None
    phone: str | None
    created_at: datetime

    class Config:
        from_attributes = True
