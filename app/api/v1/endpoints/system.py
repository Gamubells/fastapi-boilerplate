from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import logger
from app.core.metrics import render_prometheus_metrics
from database.db import get_db


router = APIRouter(tags=["System"])


@router.get("/ready", include_in_schema=False)
async def liveness_probe():
    return {"status": "ok"}


@router.get("/health", include_in_schema=False)
async def readiness_probe(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "online"}
    except Exception as exc:
        logger.error(f"Readiness probe failed: {exc}")
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


@router.get("/metrics", include_in_schema=False)
async def metrics_endpoint():
    return Response(render_prometheus_metrics(), media_type="text/plain; version=0.0.4")
