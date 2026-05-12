import asyncio
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.db.base import AsyncSessionLocal
from app.models.tender import Tender
from app.scraper.portal import PortalScraper
from app.tasks.celery_app import celery_app
from app.tasks.notify import dispatch_alerts
import structlog

log = structlog.get_logger()


async def _upsert_tenders(records: list[dict]) -> list[int]:
    """Insert new tenders; skip existing ones. Returns IDs of newly inserted rows."""
    if not records:
        return []

    new_ids = []
    async with AsyncSessionLocal() as session:
        for rec in records:
            stmt = (
                insert(Tender)
                .values(**rec)
                .on_conflict_do_nothing(index_elements=["annonce_id"])
                .returning(Tender.id)
            )
            result = await session.execute(stmt)
            row = result.fetchone()
            if row:
                new_ids.append(row[0])

        # Update full-text search vector for new rows
        if new_ids:
            await session.execute(
                text(
                    "UPDATE tenders "
                    "SET search_vector = to_tsvector('french', coalesce(objet,'') || ' ' || coalesce(organisme,'')) "
                    "WHERE id = ANY(:ids)"
                ),
                {"ids": new_ids},
            )

        await session.commit()

    return new_ids


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def run_full_scrape(self):
    try:
        scraper = PortalScraper()
        records = asyncio.run(scraper.scrape_all())
        new_ids = asyncio.run(_upsert_tenders(records))
        log.info("scrape complete", total=len(records), new=len(new_ids))

        if new_ids:
            dispatch_alerts.delay(new_ids)

    except Exception as exc:
        log.error("scrape task failed", error=str(exc))
        raise self.retry(exc=exc)
