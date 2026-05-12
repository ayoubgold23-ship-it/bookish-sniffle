from fastapi import APIRouter
from app.api.v1.endpoints import tenders, stats, alerts, bookmarks, calculator, auth

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router)
router.include_router(tenders.router)
router.include_router(stats.router)
router.include_router(alerts.router)
router.include_router(bookmarks.router)
router.include_router(calculator.router)
