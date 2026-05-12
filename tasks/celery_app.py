from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "safaqat",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.scrape", "app.tasks.notify"],
)

celery_app.conf.beat_schedule = {
    "scrape-portal-every-3h": {
        "task": "app.tasks.scrape.run_full_scrape",
        "schedule": crontab(minute=0, hour="*/3"),
    },
    "send-daily-digest": {
        "task": "app.tasks.notify.send_daily_digest",
        "schedule": crontab(minute=0, hour=7),
    },
}

celery_app.conf.timezone = "Africa/Casablanca"
