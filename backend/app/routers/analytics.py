"""
Analytics router — dashboard summary, trends, metrics.
"""

import uuid
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.business import Business
from app.models.review import Review

router = APIRouter()


@router.get("/summary")
async def analytics_summary(
    business_id: Optional[uuid.UUID] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Dashboard summary — total reviews, avg rating, response rate, sentiment distribution."""
    # Get user's business IDs
    biz_query = select(Business.id).where(Business.user_id == current_user.id)
    if business_id:
        biz_query = biz_query.where(Business.id == business_id)
    biz_result = await db.execute(biz_query)
    biz_ids = [row[0] for row in biz_result.all()]

    if not biz_ids:
        return {
            "total_reviews": 0,
            "avg_rating": 0,
            "response_rate": 0,
            "unanswered_count": 0,
            "sentiment": {"positive": 0, "negative": 0, "neutral": 0},
            "new_this_week": 0,
        }

    base = select(Review).where(Review.business_id.in_(biz_ids))

    # Total
    total_result = await db.execute(select(func.count(Review.id)).where(Review.business_id.in_(biz_ids)))
    total = total_result.scalar() or 0

    # Average rating
    avg_result = await db.execute(select(func.avg(Review.rating)).where(Review.business_id.in_(biz_ids)))
    avg_rating = round(float(avg_result.scalar() or 0), 1)

    # Response rate
    responded_result = await db.execute(
        select(func.count(Review.id)).where(Review.business_id.in_(biz_ids), Review.has_response == True)
    )
    responded = responded_result.scalar() or 0
    response_rate = round((responded / total * 100) if total > 0 else 0)
    unanswered = total - responded

    # Sentiment distribution
    sentiment_result = await db.execute(
        select(Review.sentiment, func.count(Review.id))
        .where(Review.business_id.in_(biz_ids))
        .group_by(Review.sentiment)
    )
    sentiment = {"positive": 0, "negative": 0, "neutral": 0}
    for row in sentiment_result.all():
        if row[0] in sentiment:
            sentiment[row[0]] = row[1]

    # New this week
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    new_result = await db.execute(
        select(func.count(Review.id)).where(
            Review.business_id.in_(biz_ids), Review.created_at >= week_ago
        )
    )
    new_this_week = new_result.scalar() or 0

    return {
        "total_reviews": total,
        "avg_rating": avg_rating,
        "response_rate": response_rate,
        "unanswered_count": unanswered,
        "sentiment": sentiment,
        "new_this_week": new_this_week,
    }


@router.get("/trends")
async def analytics_trends(
    business_id: Optional[uuid.UUID] = None,
    days: int = Query(30, ge=7, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reviews over time — daily counts for chart display."""
    biz_query = select(Business.id).where(Business.user_id == current_user.id)
    if business_id:
        biz_query = biz_query.where(Business.id == business_id)
    biz_result = await db.execute(biz_query)
    biz_ids = [row[0] for row in biz_result.all()]

    if not biz_ids:
        return {"daily": []}

    start_date = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(
            func.date(Review.created_at).label("date"),
            func.count(Review.id).label("count"),
            func.avg(Review.rating).label("avg_rating"),
        )
        .where(Review.business_id.in_(biz_ids), Review.created_at >= start_date)
        .group_by(func.date(Review.created_at))
        .order_by(func.date(Review.created_at))
    )

    daily = []
    for row in result.all():
        daily.append({
            "date": str(row.date),
            "count": row.count,
            "avg_rating": round(float(row.avg_rating or 0), 1),
        })

    return {"daily": daily, "period_days": days}
