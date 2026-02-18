"""
Review model — synced from Google Business Profile.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String, Boolean, DateTime, Text, Numeric, ForeignKey, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("platform", "platform_review_id", name="uq_platform_review"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Platform info
    platform: Mapped[str] = mapped_column(String(50), nullable=False, default="google")
    platform_review_id: Mapped[str] = mapped_column(String(255), nullable=False)

    # Reviewer info
    reviewer_name: Mapped[str | None] = mapped_column(String(255))
    reviewer_profile_url: Mapped[str | None] = mapped_column(Text)

    # Review content
    rating: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    text: Mapped[str | None] = mapped_column(Text)
    review_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Analysis
    sentiment: Mapped[str | None] = mapped_column(String(20), index=True)  # positive, negative, neutral

    # Status
    has_response: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    business: Mapped["Business"] = relationship(back_populates="reviews")
    responses: Mapped[list["Response"]] = relationship(back_populates="review", cascade="all, delete-orphan")
