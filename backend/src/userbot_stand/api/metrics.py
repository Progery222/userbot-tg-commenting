"""Prometheus metrics for the API process."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Response, status

from userbot_stand.config import get_settings

try:
    from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest, REGISTRY
except ImportError:
    CONTENT_TYPE_LATEST = "text/plain"
    REGISTRY = None
    Counter = None  # type: ignore[assignment]


events_total: object = None
if Counter is not None:
    events_total = Counter(
        "userbot_events_total",
        "Total system events recorded by log_event(), labelled by type and level.",
        labelnames=("event_type", "level"),
    )


router = APIRouter()


@router.get("/metrics")
async def metrics(
    authorization: str | None = Header(default=None),
) -> Response:
    settings = get_settings()
    if settings.metrics_token:
        expected = f"Bearer {settings.metrics_token}"
        if authorization != expected:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid metrics token"
            )
    if REGISTRY is None:
        return Response(
            "# prometheus_client not installed\n", media_type="text/plain"
        )
    data = generate_latest(REGISTRY)
    return Response(data, media_type=CONTENT_TYPE_LATEST)
