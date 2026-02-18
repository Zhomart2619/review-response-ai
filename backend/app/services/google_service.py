"""
Google Business Profile Service
- OAuth 2.0 flow
- Review synchronization
- Response publishing
"""

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.core.security import encrypt_tokens, decrypt_tokens

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GBP_API_BASE = "https://mybusinessaccountmanagement.googleapis.com/v1"
GBP_API_REVIEWS = "https://mybusiness.googleapis.com/v4"

SCOPES = [
    "https://www.googleapis.com/auth/business.manage",
    "https://www.googleapis.com/auth/userinfo.email",
]


class GoogleBusinessService:

    # ── OAuth Flow ────────────────────────────────────────

    def get_auth_url(self, state: str) -> str:
        """Build Google OAuth consent URL."""
        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{GOOGLE_AUTH_URL}?{qs}"

    async def exchange_code(self, code: str) -> dict:
        """Exchange authorization code for access + refresh tokens."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            })
            resp.raise_for_status()
            tokens = resp.json()

        return {
            "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token"),
            "expires_in": tokens.get("expires_in", 3600),
            "token_type": tokens.get("token_type", "Bearer"),
            "obtained_at": datetime.now(timezone.utc).isoformat(),
        }

    async def refresh_access_token(self, refresh_token: str) -> dict:
        """Use refresh token to get a new access token."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data={
                "refresh_token": refresh_token,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "grant_type": "refresh_token",
            })
            resp.raise_for_status()
            data = resp.json()

        return {
            "access_token": data["access_token"],
            "expires_in": data.get("expires_in", 3600),
            "obtained_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _get_valid_token(self, encrypted_credentials: str) -> tuple[str, str | None]:
        """
        Decrypt stored credentials, refresh if expired.
        Returns (access_token, updated_encrypted_credentials_or_None).
        """
        creds = decrypt_tokens(encrypted_credentials)
        # Check if token is expired (with 5 min buffer)
        from datetime import datetime as dt
        obtained = dt.fromisoformat(creds["obtained_at"])
        elapsed = (datetime.now(timezone.utc) - obtained).total_seconds()

        if elapsed >= (creds.get("expires_in", 3600) - 300):
            # Refresh
            new = await self.refresh_access_token(creds["refresh_token"])
            creds["access_token"] = new["access_token"]
            creds["expires_in"] = new["expires_in"]
            creds["obtained_at"] = new["obtained_at"]
            return creds["access_token"], encrypt_tokens(creds)

        return creds["access_token"], None

    # ── Business Locations ────────────────────────────────

    async def list_accounts(self, access_token: str) -> list[dict]:
        """List all Google Business accounts."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GBP_API_BASE}/accounts",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json().get("accounts", [])

    async def list_locations(self, access_token: str, account_id: str) -> list[dict]:
        """List business locations for an account."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GBP_API_REVIEWS}/{account_id}/locations",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json().get("locations", [])

    # ── Reviews ───────────────────────────────────────────

    async def fetch_reviews(
        self, access_token: str, account_id: str, location_id: str, page_size: int = 50
    ) -> list[dict]:
        """Fetch reviews for a specific location."""
        all_reviews = []
        next_page_token = None
        url = f"{GBP_API_REVIEWS}/{account_id}/{location_id}/reviews"

        async with httpx.AsyncClient() as client:
            while True:
                params: dict[str, Any] = {"pageSize": page_size}
                if next_page_token:
                    params["pageToken"] = next_page_token

                resp = await client.get(
                    url,
                    headers={"Authorization": f"Bearer {access_token}"},
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()

                reviews = data.get("reviews", [])
                all_reviews.extend(reviews)

                next_page_token = data.get("nextPageToken")
                if not next_page_token:
                    break

        return all_reviews

    def parse_google_review(self, raw: dict) -> dict:
        """Convert Google API review to our internal format."""
        reviewer = raw.get("reviewer", {})
        star_map = {
            "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5,
        }
        rating = star_map.get(raw.get("starRating", ""), 3)

        return {
            "platform_review_id": raw.get("reviewId", raw.get("name", "")),
            "reviewer_name": reviewer.get("displayName", "Anonymous"),
            "reviewer_profile_url": reviewer.get("profilePhotoUrl"),
            "rating": float(rating),
            "text": raw.get("comment", ""),
            "review_date": raw.get("createTime", datetime.now(timezone.utc).isoformat()),
        }

    # ── Publish Response ──────────────────────────────────

    async def publish_response(
        self, access_token: str, account_id: str, location_id: str, review_id: str, text: str
    ) -> dict:
        """Publish a reply to a Google review."""
        url = f"{GBP_API_REVIEWS}/{account_id}/{location_id}/reviews/{review_id}/reply"

        async with httpx.AsyncClient() as client:
            resp = await client.put(
                url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={"comment": text},
            )
            resp.raise_for_status()
            return resp.json()


# Singleton
google_service = GoogleBusinessService()
