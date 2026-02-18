"""
Review Response AI — FastAPI Backend
Main application entry point
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine, Base
from app.routers import auth, businesses, reviews, responses, integrations, analytics


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown: dispose engine
    await engine.dispose()


app = FastAPI(
    title="Review Response AI",
    description="AI-powered review response platform for restaurants in Kazakhstan",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(businesses.router, prefix="/api/businesses", tags=["Businesses"])
app.include_router(reviews.router, prefix="/api/reviews", tags=["Reviews"])
app.include_router(responses.router, prefix="/api/responses", tags=["Responses"])
app.include_router(integrations.router, prefix="/api/integrations", tags=["Integrations"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}
