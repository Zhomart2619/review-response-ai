"""
User model — account and authentication.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Google OAuth tokens (encrypted JSON)
    google_credentials: Mapped[str | None] = mapped_column(Text)

    # Settings
    default_tone: Mapped[str] = mapped_column(String(20), default="friendly")
    ai_provider: Mapped[str] = mapped_column(String(20), default="auto")
    language: Mapped[str] = mapped_column(String(5), default="ru")
    custom_instructions: Mapped[str | None] = mapped_column(Text)

    # Notification preferences
    notify_new_reviews: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_negative_only: Mapped[bool] = mapped_column(Boolean, default=False)
    notify_daily_digest: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_weekly_report: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    businesses: Mapped[list["Business"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
