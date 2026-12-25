import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import get_settings
from app.db import SessionLocal, db_initialization_lock, init_db
from app.models import ModerationHistory, utc_now
from app.errors import CodedError, coded_error_response
from app.notifications import purge_expired_notifications
from app.privacy import MODERATION_HISTORY_RETENTION_DAYS
from app.rate_limit import check_dynamic_rate_limit, limiter, shared_limits_missing
from sqlalchemy import delete
from app.audit import actor_from_request, request_audit_details, write_audit_log_with_details
from app.routers import app_settings, appeals, audit, auth, banners, championships, competitions, crews, dashboard, hall_of_fame, iracing, news, notifications, penalties, race_assets, races, setups, teams, twitch, users
from app.seed import seed_defaults
from app.routers import live_timing


logger = logging.getLogger(__name__)
settings = get_settings()
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)


async def purge_expired_records() -> None:
    cutoff = utc_now() - timedelta(days=MODERATION_HISTORY_RETENTION_DAYS)
    async with SessionLocal() as session:
        await session.execute(delete(ModerationHistory).where(ModerationHistory.resolved_at < cutoff))
        await purge_expired_notifications(session)
        await session.commit()


async def retention_loop() -> None:
    while True:
        await asyncio.sleep(24 * 60 * 60)
        await purge_expired_records()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_create_tables:
        async with db_initialization_lock():
            await init_db()
            async with SessionLocal() as session:
                await seed_defaults(session)
                await app_settings.load_runtime_settings(session)
    await purge_expired_records()
    retention_task = asyncio.create_task(retention_loop())
    try:
        yield
    finally:
        retention_task.cancel()
        with suppress(asyncio.CancelledError):
            await retention_task


app = FastAPI(
    title=settings.app_name,
    default_response_class=ORJSONResponse,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: ORJSONResponse({"detail": "Rate limit exceeded"}, status_code=429))
app.add_exception_handler(CodedError, coded_error_response)
app.add_middleware(SlowAPIMiddleware)


@app.middleware("http")
async def audit_changes(request, call_next):
    actor = actor_from_request(request)
    details = await request_audit_details(request) if actor is not None else {}
    response = await call_next(request)
    if actor is not None and 200 <= response.status_code < 400:
        await write_audit_log_with_details(request, response.status_code, actor, details)
    return response


@app.middleware("http")
async def runtime_rate_limits(request, call_next):
    violation = check_dynamic_rate_limit(request)
    if shared_limits_missing():
        try:
            async with SessionLocal() as session:
                await app_settings.load_runtime_settings(session)
        except Exception:
            logger.exception("Could not restore the rate limits from the database")
    if violation is not None:
        scope, limit = violation
        return ORJSONResponse(
            {"detail": f"Rate limit exceeded for {scope}", "limit": limit, "window": "minute"},
            status_code=429,
        )
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.mount("/api/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(races.router, prefix="/api/races", tags=["races"])
app.include_router(iracing.router, prefix="/api/races", tags=["races"])
app.include_router(championships.router, prefix="/api/championships", tags=["championships"])
app.include_router(race_assets.router, prefix="/api/race-assets", tags=["race-assets"])
app.include_router(penalties.router, prefix="/api/penalties", tags=["penalties"])
app.include_router(appeals.router, prefix="/api/appeals", tags=["appeals"])
app.include_router(banners.router, prefix="/api/banners", tags=["banners"])
app.include_router(news.router, prefix="/api/news", tags=["news"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(setups.router, prefix="/api/setups", tags=["setups"])
app.include_router(teams.router, prefix="/api/teams", tags=["teams"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(hall_of_fame.router, prefix="/api/hall-of-fame", tags=["hall-of-fame"])
app.include_router(twitch.router, prefix="/api/twitch", tags=["twitch"])
app.include_router(live_timing.router, prefix="/api/live-timing/ac", tags=["live-timing"])
app.include_router(app_settings.router, prefix="/api/app-settings", tags=["app-settings"])
app.include_router(competitions.router, prefix="/api/competitions", tags=["competitions"])
app.include_router(crews.router, prefix="/api", tags=["crews"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
