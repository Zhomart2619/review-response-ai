"""
Integrations router — Google OAuth flow, review sync, disconnect.
"""

import uuid
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import encrypt_tokens, decrypt_tokens
from app.models.user import User
from app.models.business import Business
from app.models.review import Review
from app.services.google_service import google_service
from app.services.sentiment_service import analyze_sentiment

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Google OAuth ──────────────────────────────────────────

@router.get("/google/connect")
async def google_connect(current_user: User = Depends(get_current_user)):
    """Initiate Google OAuth — returns the authorization URL."""
    state = str(current_user.id)
    auth_url = google_service.get_auth_url(state=state)
    return {"auth_url": auth_url}


@router.get("/google/callback")
async def google_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """
    OAuth callback — exchange code for tokens, store encrypted.
    In production, `state` should be a signed token validated via CSRF protection.
    """
    user_id = uuid.UUID(state)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid state")

    # Exchange code for tokens
    try:
        tokens = await google_service.exchange_code(code)
    except Exception as e:
        logger.error(f"Google token exchange failed: {e}")
        raise HTTPException(status_code=400, detail="Failed to connect Google account")

    # Encrypt and store
    user.google_credentials = encrypt_tokens(tokens)
    await db.commit()

    # Redirect to frontend success page
    return RedirectResponse(url="http://localhost:3000/settings?google=connected")


@router.get("/google/locations")
async def google_locations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List Google Business locations for the connected account."""
    if not current_user.google_credentials:
        raise HTTPException(status_code=400, detail="Google account not connected")

    creds = decrypt_tokens(current_user.google_credentials)
    access_token = creds["access_token"]

    try:
        accounts = await google_service.list_accounts(access_token)
        all_locations = []
        for account in accounts:
            account_name = account.get("name", "")
            locations = await google_service.list_locations(access_token, account_name)
            for loc in locations:
                all_locations.append({
                    "account_id": account_name,
                    "location_id": loc.get("name", ""),
                    "name": loc.get("locationName", loc.get("title", "Unknown")),
                    "address": loc.get("address", {}).get("addressLines", [""])[0] if loc.get("address") else "",
                })
        return {"locations": all_locations}
    except Exception as e:
        logger.error(f"Failed to fetch Google locations: {e}")
        raise HTTPException(status_code=502, detail="Failed to fetch Google Business locations")


@router.post("/google/sync")
async def google_sync(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Sync reviews from Google Business Profile for a specific business."""
    if not current_user.google_credentials:
        raise HTTPException(status_code=400, detail="Google account not connected")

    # Verify business ownership
    result = await db.execute(
        select(Business).where(Business.id == business_id, Business.user_id == current_user.id)
    )
    business = result.scalar_one_or_none()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    if not business.google_location_id or not business.google_account_id:
        raise HTTPException(status_code=400, detail="Business not linked to a Google location")

    creds = decrypt_tokens(current_user.google_credentials)
    access_token = creds["access_token"]

    try:
        raw_reviews = await google_service.fetch_reviews(
            access_token=access_token,
            account_id=business.google_account_id,
            location_id=business.google_location_id,
        )
    except Exception as e:
        logger.error(f"Review sync failed: {e}")
        raise HTTPException(status_code=502, detail="Failed to sync reviews from Google")

    imported = 0
    skipped = 0

    for raw in raw_reviews:
        parsed = google_service.parse_google_review(raw)

        # Check if review already exists
        existing = await db.execute(
            select(Review).where(
                Review.platform == "google",
                Review.platform_review_id == parsed["platform_review_id"],
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        sentiment = analyze_sentiment(parsed["rating"], parsed["text"])

        review = Review(
            business_id=business.id,
            platform="google",
            platform_review_id=parsed["platform_review_id"],
            reviewer_name=parsed["reviewer_name"],
            reviewer_profile_url=parsed.get("reviewer_profile_url"),
            rating=parsed["rating"],
            text=parsed["text"],
            review_date=parsed["review_date"],
            sentiment=sentiment,
            synced_at=datetime.now(timezone.utc),
        )
        db.add(review)
        imported += 1

    await db.commit()

    return {
        "status": "success",
        "imported": imported,
        "skipped": skipped,
        "total_fetched": len(raw_reviews),
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/google/sync-status")
async def google_sync_status(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Check the last sync status for a business."""
    result = await db.execute(
        select(Review.synced_at)
        .join(Business, Review.business_id == Business.id)
        .where(Business.id == business_id, Business.user_id == current_user.id)
        .order_by(Review.synced_at.desc())
        .limit(1)
    )
    last_sync = result.scalar_one_or_none()

    return {
        "last_synced_at": last_sync.isoformat() if last_sync else None,
        "google_connected": current_user.google_credentials is not None,
    }


@router.delete("/google/disconnect")
async def google_disconnect(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Revoke Google connection — removes stored tokens."""
    if not current_user.google_credentials:
        raise HTTPException(status_code=400, detail="Google account not connected")

    current_user.google_credentials = None
    await db.commit()

    return {"status": "disconnected"}
