"""
Reviews router — list, filter, search, CRUD operations.
"""

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from typing import Optional

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.business import Business
from app.models.review import Review
from app.models.response import Response
from app.schemas.review import ReviewCreate, ReviewResponse, ResponseBrief
from app.services.sentiment_service import analyze_sentiment

router = APIRouter()


@router.get("/", response_model=list[ReviewResponse])
async def list_reviews(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    sentiment: Optional[str] = Query(None, regex="^(positive|negative|neutral)$"),
    rating: Optional[int] = Query(None, ge=1, le=5),
    has_response: Optional[bool] = None,
    business_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    sort: str = Query("created_at", regex="^(created_at|rating|review_date)$"),
    order: str = Query("desc", regex="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """List reviews with filtering, searching, sorting, and pagination."""
    # Get user's business IDs
    biz_result = await db.execute(
        select(Business.id).where(Business.user_id == current_user.id)
    )
    biz_ids = [row[0] for row in biz_result.all()]

    if not biz_ids:
        return []

    # Build query
    query = select(Review).where(Review.business_id.in_(biz_ids))

    if business_id:
        if business_id not in biz_ids:
            raise HTTPException(status_code=403, detail="Not your business")
        query = query.where(Review.business_id == business_id)

    if sentiment:
        query = query.where(Review.sentiment == sentiment)

    if rating is not None:
        query = query.where(Review.rating == float(rating))

    if has_response is not None:
        query = query.where(Review.has_response == has_response)

    if search:
        search_term = f"%{search}%"
        query = query.where(
            or_(
                Review.reviewer_name.ilike(search_term),
                Review.text.ilike(search_term),
            )
        )

    # Sort
    sort_column = getattr(Review, sort, Review.created_at)
    if order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    # Pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    reviews = result.scalars().all()

    # Attach latest response to each review
    response_list = []
    for review in reviews:
        resp_result = await db.execute(
            select(Response)
            .where(Response.review_id == review.id)
            .order_by(Response.created_at.desc())
            .limit(1)
        )
        latest_response = resp_result.scalar_one_or_none()

        review_data = ReviewResponse.model_validate(review)
        if latest_response:
            review_data.response = ResponseBrief.model_validate(latest_response)
        response_list.append(review_data)

    return response_list


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single review with its response."""
    # Verify ownership
    result = await db.execute(
        select(Review)
        .join(Business, Review.business_id == Business.id)
        .where(Review.id == review_id, Business.user_id == current_user.id)
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    resp_result = await db.execute(
        select(Response).where(Response.review_id == review.id).order_by(Response.created_at.desc()).limit(1)
    )
    latest_response = resp_result.scalar_one_or_none()

    review_data = ReviewResponse.model_validate(review)
    if latest_response:
        review_data.response = ResponseBrief.model_validate(latest_response)
    return review_data


@router.post("/", response_model=ReviewResponse, status_code=201)
async def create_review(
    data: ReviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually create a review (for testing/demo)."""
    # Verify business ownership
    biz_result = await db.execute(
        select(Business).where(Business.id == data.business_id, Business.user_id == current_user.id)
    )
    if not biz_result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not your business")

    sentiment = analyze_sentiment(data.rating, data.text)

    review = Review(
        business_id=data.business_id,
        platform="manual",
        platform_review_id=f"manual_{uuid.uuid4().hex[:12]}",
        reviewer_name=data.reviewer_name,
        rating=data.rating,
        text=data.text,
        review_date=data.review_date or datetime.now(timezone.utc),
        sentiment=sentiment,
    )
    db.add(review)
    await db.commit()
    await db.refresh(review)
    return ReviewResponse.model_validate(review)


@router.delete("/{review_id}", status_code=204)
async def delete_review(
    review_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a review."""
    result = await db.execute(
        select(Review)
        .join(Business, Review.business_id == Business.id)
        .where(Review.id == review_id, Business.user_id == current_user.id)
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    await db.delete(review)
    await db.commit()
