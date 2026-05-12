import asyncio
import structlog
from sqlalchemy import select

from app.db.base import AsyncSessionLocal
from app.models.tender import Tender
from app.models.user import Alert, User
from app.tasks.celery_app import celery_app

log = structlog.get_logger()


def _tender_matches_alert(tender: Tender, alert: Alert) -> bool:
    kw = (alert.keyword or "").lower()
    filters = alert.filters or {}

    if kw and kw not in (tender.objet or "").lower() and kw not in (tender.organisme or "").lower():
        return False

    if filters.get("region") and tender.region != filters["region"]:
        return False

    if filters.get("type_marche") and tender.type_marche != filters["type_marche"]:
        return False

    if filters.get("statut") and tender.statut != filters["statut"]:
        return False

    return True


async def _send_fcm(token: str, title: str, body: str, data: dict):
    try:
        import firebase_admin
        from firebase_admin import messaging

        msg = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data={k: str(v) for k, v in data.items()},
            token=token,
        )
        messaging.send(msg)
    except Exception as exc:
        log.error("FCM send failed", error=str(exc))


async def _dispatch(new_ids: list[int]):
    async with AsyncSessionLocal() as session:
        tenders_result = await session.execute(
            select(Tender).where(Tender.id.in_(new_ids))
        )
        tenders = tenders_result.scalars().all()

        alerts_result = await session.execute(
            select(Alert, User.fcm_token)
            .join(User, Alert.user_id == User.id)
            .where(Alert.is_active == True, User.fcm_token != None)  # noqa: E711
        )
        alert_rows = alerts_result.all()

    tasks = []
    for tender in tenders:
        for alert, fcm_token in alert_rows:
            if _tender_matches_alert(tender, alert):
                tasks.append(
                    _send_fcm(
                        token=fcm_token,
                        title=f"Nouvelle consultation — {alert.name}",
                        body=tender.objet[:120],
                        data={"tender_id": tender.id, "annonce_id": tender.annonce_id},
                    )
                )

    await asyncio.gather(*tasks)
    log.info("notifications dispatched", count=len(tasks))


@celery_app.task
def dispatch_alerts(new_ids: list[int]):
    asyncio.run(_dispatch(new_ids))


@celery_app.task
def send_daily_digest():
    # Placeholder — send per-user digest of all new tenders in past 24h
    log.info("daily digest task triggered")
