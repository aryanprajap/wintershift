from contextlib import asynccontextmanager
import logging
from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.rate_limit import api_rate_limiter
from app.db.session import engine, get_db

logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
logger = logging.getLogger("wintershift")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    yield
    engine.dispose()


app = FastAPI(
    title="WinterShift API",
    description=(
        "WinterShift — Intelligent Winter Workforce Management & Safety Platform. "
        "Predict. Optimize. Protect."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    client_host = request.client.host if request.client else "unknown"
    if request.url.path.startswith("/api/"):
        api_rate_limiter.check(f"api:{client_host}")

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def safe_unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error. Check server logs for diagnostic ID."},
    )


@app.get("/health", tags=["Health"])
def health():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "tagline": "Predict. Optimize. Protect.",
    }


@app.get("/ready", tags=["Health"])
def ready(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    ml_ready = (settings.ML_MODELS_DIR / "latest_rf_model.joblib").exists()
    return {
        "status": "ready",
        "database": "connected",
        "ml_model_ready": ml_ready,
    }


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
