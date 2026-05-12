"""
Playwright-based scraper for marchespublics.gov.ma
Targets the mobile-optimized endpoint which returns simplified HTML.
"""
import asyncio
import re
from datetime import datetime
from typing import AsyncIterator

import structlog
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, Page, Browser
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings

log = structlog.get_logger()

SOURCES = {
    "marchespublics": settings.PORTAL_BASE_URL + settings.PORTAL_SEARCH_PATH,
    "marsamaroc": "https://achats.marsamaroc.co.ma/page/entreprise.EntrepriseAdvancedSearch&WithCritere&item=9",
    "adm": "https://achats.adm.co.ma/page/entreprise.EntrepriseAdvancedSearch&WithCritere&item=9",
}


def _parse_date(raw: str) -> datetime | None:
    raw = raw.strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def _parse_amount(raw: str) -> float | None:
    cleaned = re.sub(r"[^\d,.]", "", raw).replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_row(cells: list) -> dict | None:
    if len(cells) < 6:
        return None

    texts = [c.get_text(separator=" ", strip=True) for c in cells]

    links = cells[-1].find_all("a", href=True) if cells else []
    dossier_url = links[0]["href"] if links else None

    return {
        "annonce_id": texts[0] or None,
        "objet": texts[1],
        "organisme": texts[2],
        "region": texts[3] if len(texts) > 3 else None,
        "date_publication": _parse_date(texts[4]) if len(texts) > 4 else None,
        "date_ouverture": _parse_date(texts[5]) if len(texts) > 5 else None,
        "montant_estime": _parse_amount(texts[6]) if len(texts) > 6 else None,
        "statut": "active",
        "dossier_url": dossier_url,
    }


def _parse_html(html: str, source: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    records = []

    table = soup.find("table", {"class": re.compile(r"result|tender|liste", re.I)})
    if not table:
        table = soup.find("table")
    if not table:
        return records

    rows = table.find_all("tr")[1:]  # skip header
    for row in rows:
        cells = row.find_all("td")
        rec = _parse_row(cells)
        if rec and rec.get("annonce_id"):
            rec["source"] = source
            records.append(rec)

    return records


class PortalScraper:
    def __init__(self):
        self._browser: Browser | None = None

    async def _get_page_html(self, page: Page, url: str, page_num: int) -> str:
        target = f"{url}&pageNum_requete={page_num}" if page_num > 1 else url
        await page.goto(target, wait_until="networkidle", timeout=30_000)
        await asyncio.sleep(settings.CRAWL_DELAY_SECONDS)
        return await page.content()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=4, max=30))
    async def _scrape_source(self, source_key: str, url: str) -> list[dict]:
        all_records: list[dict] = []
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent="Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36",
                locale="fr-MA",
            )
            page = await ctx.new_page()

            page_num = 1
            while True:
                log.info("scraping", source=source_key, page=page_num)
                html = await self._get_page_html(page, url, page_num)
                records = _parse_html(html, source_key)

                if not records:
                    break

                all_records.extend(records)
                log.info("batch scraped", source=source_key, count=len(records), total=len(all_records))
                page_num += 1

                # Safety cap — portal rarely exceeds 500 pages
                if page_num > 500:
                    break

            await browser.close()
        return all_records

    async def scrape_all(self) -> list[dict]:
        all_records: list[dict] = []
        for source_key, url in SOURCES.items():
            try:
                records = await self._scrape_source(source_key, url)
                all_records.extend(records)
            except Exception as exc:
                log.error("scrape failed", source=source_key, error=str(exc))
        return all_records
