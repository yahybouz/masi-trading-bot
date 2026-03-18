"""
MASI Trading Bot — Application principale FastAPI
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
import structlog

from app.core.config import settings
from app.core.logging import configure_logging
from app.core.rate_limiter import rate_limit_middleware
from app.monitoring.metrics import setup_metrics

# Configure logging
configure_logging()
logger = structlog.get_logger()

# ── App initialization ─────────────────────────────────────
app = FastAPI(
    title="MASI Trading Bot API",
    description="Bot de trading intelligent pour le marché boursier marocain (MASI)",
    version="1.0.0",
    docs_url="/docs" if settings.APP_ENV != "production" else None,
    redoc_url="/redoc" if settings.APP_ENV != "production" else None,
)

# ── Middlewares ────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.APP_ENV == "production":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)

# ── Metrics ────────────────────────────────────────────────
setup_metrics(app)

# ── Rate Limiting ──────────────────────────────────────────
app.middleware("http")(rate_limit_middleware)

# ── Auth Router ───────────────────────────────────────────
from app.auth.router import router as auth_router  # noqa: E402
app.include_router(auth_router, prefix="/api/v1")


# ── Routes ─────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": "1.0.0"}


@app.get("/")
async def root():
    return {"message": "🤖 MASI Trading Bot API", "docs": "/docs"}


# ── Startup / Shutdown ─────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    logger.info("MASI Trading Bot démarré", env=settings.APP_ENV)


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("MASI Trading Bot arrêté")
