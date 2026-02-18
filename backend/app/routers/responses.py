"""
Responses router — AI generation, CRUD, publish to Google.
"""

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import decrypt_tokens
from app.models.user import User
from app.models.business import Business
from app.models.review import Review
from app.models.response import Response
from app.schemas.response import (
    GenerateRequest, GenerateResponse,
    ResponseCreate, ResponseUpdate, ResponseOut,
)
from app.services.ai_service import ai_service
from app.services.google_service import google_service

router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
async def generate_ai_responses(
    data: GenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate 3 AI response variants for a review."""
    # Fetch review and verify ownership
    result = await db.execute(
        select(Review, Business)
        .join(Business, Review.business_id == Business.id)
        .where(Review.id == data.review_id, Business.user_id == current_user.id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Review not found")

    review, business = row

    # Determine AI provider preference
    provider = data.ai_provider
    if provider == "auto" and current_user.ai_provider != "auto":
        provider = current_user.ai_provider

    # Generate
    variants, generation_time_ms = await ai_service.generate_responses(
        review_text=review.text or "",
        reviewer_name=review.reviewer_name or "Guest",
        rating=float(review.rating),
        business_name=business.name,
        sentiment=review.sentiment or "neutral",
        tone=data.tone,
        ai_provider=provider,
        custom_instructions=current_user.custom_instructions or "",
    )

    if not variants:
        raise HTTPException(status_code=503, detail="AI service unavailable — please try again")

    return GenerateResponse(variants=variants, generation_time_ms=generation_time_ms)


@router.post("/", response_model=ResponseOut, status_code=201)
async def create_response(
    data: ResponseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save a response and optionally publish to Google."""
    # Verify review ownership
    result = await db.execute(
        select(Review, Business)
        .join(Business, Review.business_id == Business.id)
        .where(Review.id == data.review_id, Business.user_id == current_user.id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Review not found")

    review, business = row

    # Validate response length
    if len(data.text) < 10:
        raise HTTPException(status_code=400, detail="Response must be at least 10 characters")
    if len(data.text) > 4000:
        raise HTTPException(status_code=400, detail="Response must be under 4000 characters")

    # Create response
    response = Response(
        review_id=data.review_id,
        text=data.text,
        ai_provider=data.ai_provider,
        tone=data.tone,
        created_by=current_user.id,
        published=False,
    )
    db.add(response)

    # Publish to Google if requested and connected
    if data.publish and business.google_location_id and current_user.google_credentials:
        try:
            creds = decrypt_tokens(current_user.google_credentials)
            access_token = creds["access_token"]

            await google_service.publish_response(
                access_token=access_token,
                account_id=business.google_account_id,
                location_id=business.google_location_id,
                review_id=review.platform_review_id,
                text=data.text,
            )
            response.published = True
            response.published_at = datetime.now(timezone.utc)
        except Exception as e:
            # Log but don't fail — save locally at minimum
            import logging
            logging.getLogger(__name__).warning(f"Google publish failed: {e}")

    # Mark review as responded
    review.has_response = True

    await db.commit()
    await db.refresh(response)
    return response


@router.get("/{response_id}", response_model=ResponseOut)
async def get_response(
    response_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific response."""
    result = await db.execute(
        select(Response)
        .join(Review, Response.review_id == Review.id)
        .join(Business, Review.business_id == Business.id)
        .where(Response.id == response_id, Business.user_id == current_user.id)
    )
    response = result.scalar_one_or_none()
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")
    return response


@router.put("/{response_id}", response_model=ResponseOut)
async def update_response(
    response_id: uuid.UUID,
    data: ResponseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an unpublished response."""
    result = await db.execute(
        select(Response)
        .join(Review, Response.review_id == Review.id)
        .join(Business, Review.business_id == Business.id)
        .where(Response.id == response_id, Business.user_id == current_user.id)
    )
    response = result.scalar_one_or_none()
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")

    if response.published:
        raise HTTPException(status_code=400, detail="Cannot edit a published response")

    if data.text is not None:
        response.text = data.text

    await db.commit()
    await db.refresh(response)
    return response


@router.delete("/{response_id}", status_code=204)
async def delete_response(
    response_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an unpublished response."""
    result = await db.execute(
        select(Response)
        .join(Review, Response.review_id == Review.id)
        .join(Business, Review.business_id == Business.id)
        .where(Response.id == response_id, Business.user_id == current_user.id)
    )
    response = result.scalar_one_or_none()
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")

    if response.published:
        raise HTTPException(status_code=400, detail="Cannot delete a published response")

    await db.delete(response)
    await db.commit()
