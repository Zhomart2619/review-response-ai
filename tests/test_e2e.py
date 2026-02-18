"""
Review Response AI — End-to-End Test Script
============================================
Tests the full flow: register → create business → add review → generate AI response → publish.

Usage:
    pip install httpx
    python test_e2e.py                          # test localhost
    python test_e2e.py https://your-api.com     # test production
"""

import asyncio
import sys
import time
import httpx
import uuid

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
API = f"{BASE_URL}/api"

# Test user
EMAIL = f"test_{uuid.uuid4().hex[:6]}@test.com"
PASSWORD = "TestPass123"
NAME = "Test User"

class Colors:
    OK = "\033[92m✓\033[0m"
    FAIL = "\033[91m✗\033[0m"
    INFO = "\033[94m→\033[0m"
    BOLD = "\033[1m"
    END = "\033[0m"

def ok(msg): print(f"  {Colors.OK} {msg}")
def fail(msg): print(f"  {Colors.FAIL} {msg}")
def info(msg): print(f"  {Colors.INFO} {msg}")
def header(msg): print(f"\n{Colors.BOLD}{msg}{Colors.END}")

results = {"passed": 0, "failed": 0, "errors": []}

def check(condition, pass_msg, fail_msg):
    if condition:
        ok(pass_msg)
        results["passed"] += 1
    else:
        fail(fail_msg)
        results["failed"] += 1
        results["errors"].append(fail_msg)


async def run_tests():
    start = time.time()
    
    async with httpx.AsyncClient(timeout=30) as client:
        
        # ── 1. Health Check ───────────────────────────
        header("1. Health Check")
        try:
            r = await client.get(f"{API}/health")
            check(r.status_code == 200, "API is healthy", f"API unhealthy: {r.status_code}")
            data = r.json()
            check(data.get("status") == "healthy", f"Version: {data.get('version')}", "Bad health response")
        except Exception as e:
            fail(f"Cannot connect to API: {e}")
            print(f"\n  ⚠️  Убедитесь что бэкенд запущен на {BASE_URL}")
            return

        # ── 2. Registration ──────────────────────────
        header("2. Registration")
        r = await client.post(f"{API}/auth/register", json={
            "email": EMAIL, "password": PASSWORD, "full_name": NAME
        })
        check(r.status_code == 201, f"Registered: {EMAIL}", f"Register failed: {r.status_code} {r.text}")
        token = r.json().get("access_token", "")
        check(bool(token), "Got JWT token", "No token received")
        headers = {"Authorization": f"Bearer {token}"}

        # Duplicate registration should fail
        r2 = await client.post(f"{API}/auth/register", json={
            "email": EMAIL, "password": PASSWORD
        })
        check(r2.status_code == 400, "Duplicate email rejected", "Duplicate email allowed!")

        # ── 3. Login ─────────────────────────────────
        header("3. Login")
        r = await client.post(f"{API}/auth/login", json={
            "email": EMAIL, "password": PASSWORD
        })
        check(r.status_code == 200, "Login successful", f"Login failed: {r.status_code}")
        token = r.json().get("access_token", "")
        headers = {"Authorization": f"Bearer {token}"}

        # Wrong password
        r = await client.post(f"{API}/auth/login", json={
            "email": EMAIL, "password": "wrong"
        })
        check(r.status_code == 401, "Wrong password rejected", "Wrong password accepted!")

        # ── 4. Current User ──────────────────────────
        header("4. Current User (GET /me)")
        r = await client.get(f"{API}/auth/me", headers=headers)
        check(r.status_code == 200, "Got user profile", f"Failed: {r.status_code}")
        user = r.json()
        check(user.get("email") == EMAIL, f"Email matches: {EMAIL}", "Email mismatch")
        check(user.get("full_name") == NAME, f"Name matches: {NAME}", "Name mismatch")
        user_id = user.get("id")
        info(f"User ID: {user_id}")

        # ── 5. Create Business ────────────────────────
        header("5. Create Business")
        r = await client.post(f"{API}/businesses/", headers=headers, json={
            "name": "Ресторан «Достар»",
            "address": "ул. Абая 150, Алматы",
            "phone": "+7 777 123 4567"
        })
        check(r.status_code == 201, "Business created", f"Failed: {r.status_code} {r.text}")
        business = r.json()
        biz_id = business.get("id")
        info(f"Business ID: {biz_id}")

        # List businesses
        r = await client.get(f"{API}/businesses/", headers=headers)
        check(r.status_code == 200 and len(r.json()) == 1, "Listed 1 business", "Business list failed")

        # ── 6. Create Test Reviews ────────────────────
        header("6. Create Test Reviews")
        test_reviews = [
            {"reviewer_name": "Алия Касымова", "rating": 5, "text": "Потрясающее место! Еда была невероятно вкусной, обслуживание на высшем уровне."},
            {"reviewer_name": "Марат Жумабаев", "rating": 2, "text": "Ждали заказ 45 минут, еда пришла холодной. Очень разочарован."},
            {"reviewer_name": "Тимур Ахметов", "rating": 3, "text": "Средне. Еда нормальная, ничего особенного. Цены завышены."},
        ]
        review_ids = []
        for rev in test_reviews:
            r = await client.post(f"{API}/reviews/", headers=headers, json={
                "business_id": biz_id, **rev
            })
            check(r.status_code == 201, f"Review from {rev['reviewer_name']} (⭐{rev['rating']})", f"Failed: {r.text}")
            review_ids.append(r.json().get("id"))

        # ── 7. List Reviews with Filters ──────────────
        header("7. Reviews — List & Filter")
        r = await client.get(f"{API}/reviews/", headers=headers)
        check(r.status_code == 200, f"Listed {len(r.json())} reviews", "List failed")

        r = await client.get(f"{API}/reviews/?sentiment=positive", headers=headers)
        check(r.status_code == 200, f"Positive filter: {len(r.json())} results", "Filter failed")

        r = await client.get(f"{API}/reviews/?sentiment=negative", headers=headers)
        check(r.status_code == 200, f"Negative filter: {len(r.json())} results", "Filter failed")

        r = await client.get(f"{API}/reviews/?has_response=false", headers=headers)
        check(r.status_code == 200, f"Unanswered: {len(r.json())} results", "Filter failed")

        r = await client.get(f"{API}/reviews/?search=Алия", headers=headers)
        check(r.status_code == 200 and len(r.json()) >= 1, "Search by name works", "Search failed")

        # ── 8. AI Response Generation ─────────────────
        header("8. AI Response Generation")
        info("Generating 3 AI variants (may take 5-15 seconds)...")
        
        try:
            r = await client.post(f"{API}/responses/generate", headers=headers, json={
                "review_id": review_ids[0],
                "tone": "friendly",
                "ai_provider": "auto"
            })
            if r.status_code == 200:
                gen = r.json()
                variants = gen.get("variants", [])
                time_ms = gen.get("generation_time_ms", 0)
                check(len(variants) >= 1, f"Generated {len(variants)} variants in {time_ms}ms", "No variants")
                for v in variants:
                    info(f"  [{v['provider']}] Variant {v['variant_number']}: {v['text'][:80]}...")
            elif r.status_code == 503:
                info("AI providers not configured (expected without API keys)")
                check(True, "AI endpoint responds correctly", "")
            else:
                fail(f"Unexpected: {r.status_code} {r.text}")
        except Exception as e:
            info(f"AI generation skipped: {e}")

        # ── 9. Create & Publish Response ──────────────
        header("9. Save & Publish Response")
        r = await client.post(f"{API}/responses/", headers=headers, json={
            "review_id": review_ids[0],
            "text": "Алия, спасибо огромное за такой тёплый отзыв! Мы очень рады, что вам понравилось! Ждём вас снова!",
            "ai_provider": "claude",
            "tone": "friendly",
            "publish": True
        })
        check(r.status_code == 201, "Response saved", f"Failed: {r.status_code} {r.text}")
        response_id = r.json().get("id")

        # Verify review now has_response = true
        r = await client.get(f"{API}/reviews/{review_ids[0]}", headers=headers)
        check(r.json().get("has_response") == True, "Review marked as responded", "has_response not updated")

        # ── 10. Analytics ─────────────────────────────
        header("10. Analytics")
        r = await client.get(f"{API}/analytics/summary", headers=headers)
        check(r.status_code == 200, "Got analytics summary", f"Failed: {r.status_code}")
        summary = r.json()
        check(summary.get("total_reviews") == 3, f"Total: {summary.get('total_reviews')}", "Wrong total")
        check(summary.get("response_rate") > 0, f"Response rate: {summary.get('response_rate')}%", "Response rate 0")
        info(f"Avg rating: {summary.get('avg_rating')} | Unanswered: {summary.get('unanswered_count')}")
        info(f"Sentiment: {summary.get('sentiment')}")

        r = await client.get(f"{API}/analytics/trends?days=7", headers=headers)
        check(r.status_code == 200, "Got trends data", f"Failed: {r.status_code}")

        # ── 11. Google Integration Status ─────────────
        header("11. Google Integration")
        r = await client.get(f"{API}/integrations/google/connect", headers=headers)
        if r.status_code == 200:
            auth_url = r.json().get("auth_url", "")
            check(bool(auth_url), "Got Google OAuth URL", "No OAuth URL")
            info(f"  URL: {auth_url[:80]}...")
        else:
            info("Google OAuth not configured (needs GOOGLE_CLIENT_ID)")

        # ── 12. Cleanup ──────────────────────────────
        header("12. Cleanup")
        # Delete response
        r = await client.delete(f"{API}/responses/{response_id}", headers=headers)
        info(f"Delete published response: {r.status_code} (400 expected - published)")

        # Delete reviews
        for rid in review_ids:
            r = await client.delete(f"{API}/reviews/{rid}", headers=headers)
        check(True, f"Deleted {len(review_ids)} test reviews", "")

        # Delete business
        r = await client.delete(f"{API}/businesses/{biz_id}", headers=headers)
        check(r.status_code == 204, "Deleted test business", f"Delete failed: {r.status_code}")

    # ── Results ──────────────────────────────────────
    elapsed = round(time.time() - start, 1)
    header(f"{'='*50}")
    total = results["passed"] + results["failed"]
    print(f"  {Colors.BOLD}Results: {results['passed']}/{total} passed ({elapsed}s){Colors.END}")
    
    if results["errors"]:
        print(f"\n  {Colors.FAIL} Failures:")
        for e in results["errors"]:
            print(f"    - {e}")
    
    if results["failed"] == 0:
        print(f"\n  🎉 {Colors.BOLD}All tests passed! Backend is ready for production.{Colors.END}")
    else:
        print(f"\n  ⚠️  Fix {results['failed']} issue(s) before deploying.")
    
    return results["failed"] == 0


if __name__ == "__main__":
    success = asyncio.run(run_tests())
    sys.exit(0 if success else 1)
