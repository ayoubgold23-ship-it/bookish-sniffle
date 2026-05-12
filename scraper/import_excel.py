"""
Import scraped Excel output into SQLite.

Usage:
    python -m app.scraper.import_excel                                    # latest file in ../outputs/
    python -m app.scraper.import_excel path/to/safaqat_*.xlsx            # explicit path
"""
import os
import sys
import glob
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import create_engine, text

_db_url = os.environ.get("SYNC_DATABASE_URL", "sqlite:///./safaqat.db")

COLUMN_MAP = {
    "annonce_id":        "annonce_id",
    "objet":             "objet",
    "nature_prestation": "type_marche",
    "organisme":         "organisme",
    "procedure":         "procedure",
    "date_ouverture":    "date_ouverture",
    "date_publication":  "date_publication",
    "lieu_execution":    "wilaya",
    "source":            "source",
    "montant_estime":    "montant_estime",
    "cautionnement":     "cautionnement",
    "dossier_url":       "dossier_url",
    "ref_consultation":  "numero_ao",
}

# Resolve the outputs directory relative to this file's location
_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_OUTPUTS_DIR = _BACKEND_DIR.parent / "outputs"


def _pick_file(path_arg: str | None) -> str:
    if path_arg:
        return path_arg
    pattern = str(_OUTPUTS_DIR / "safaqat_*.xlsx")
    outputs = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    if not outputs:
        sys.exit(f"No safaqat_*.xlsx found in {_OUTPUTS_DIR}")
    return outputs[0]


def _build_contact(row: pd.Series) -> str | None:
    parts = [
        str(row.get("contact_nom") or "").strip(),
        str(row.get("contact_email") or "").strip(),
        str(row.get("contact_telephone") or "").strip(),
    ]
    combined = " | ".join(p for p in parts if p and p.lower() not in ("nan", "none", ""))
    return combined or None


def _compute_statut(date_ouverture) -> str:
    if pd.isna(date_ouverture):
        return "active"
    try:
        dt = pd.to_datetime(date_ouverture)
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return "active" if dt > now else "closed"
    except Exception:
        return "active"


def import_file(xlsx_path: str) -> None:
    print(f"Reading {xlsx_path} ...")
    df = pd.read_excel(xlsx_path, engine="openpyxl")
    print(f"  {len(df)} rows loaded")

    rows = []
    for _, row in df.iterrows():
        record: dict = {}
        for excel_col, db_col in COLUMN_MAP.items():
            val = row.get(excel_col)
            record[db_col] = None if pd.isna(val) else val

        if not record.get("annonce_id"):
            continue

        record["contact_acheteur"] = _build_contact(row)
        record["statut"] = _compute_statut(row.get("date_ouverture"))

        for num_col in ("montant_estime", "cautionnement"):
            v = record.get(num_col)
            if isinstance(v, str):
                cleaned = v.replace(" ", "").replace(",", ".")
                try:
                    record[num_col] = float(cleaned)
                except ValueError:
                    record[num_col] = None

        for dt_col in ("date_ouverture", "date_publication"):
            v = record.get(dt_col)
            if v is not None and not pd.isna(v):
                try:
                    record[dt_col] = pd.to_datetime(v).isoformat()
                except Exception:
                    record[dt_col] = None

        rows.append(record)

    print(f"  {len(rows)} valid rows to import")

    upsert_sql = text("""
        INSERT INTO tenders (
            annonce_id, objet, type_marche, organisme, procedure,
            date_ouverture, date_publication, wilaya, source,
            montant_estime, cautionnement, dossier_url, numero_ao,
            contact_acheteur, statut
        ) VALUES (
            :annonce_id, :objet, :type_marche, :organisme, :procedure,
            :date_ouverture, :date_publication, :wilaya, :source,
            :montant_estime, :cautionnement, :dossier_url, :numero_ao,
            :contact_acheteur, :statut
        )
        ON CONFLICT (annonce_id) DO UPDATE SET
            objet            = excluded.objet,
            type_marche      = excluded.type_marche,
            organisme        = excluded.organisme,
            procedure        = excluded.procedure,
            date_ouverture   = excluded.date_ouverture,
            date_publication = excluded.date_publication,
            wilaya           = excluded.wilaya,
            source           = excluded.source,
            montant_estime   = excluded.montant_estime,
            cautionnement    = excluded.cautionnement,
            dossier_url      = excluded.dossier_url,
            numero_ao        = excluded.numero_ao,
            contact_acheteur = excluded.contact_acheteur,
            statut           = excluded.statut,
            updated_at       = CURRENT_TIMESTAMP
    """)

    engine = create_engine(_db_url, connect_args={"check_same_thread": False})
    inserted = 0
    with engine.begin() as conn:
        for record in rows:
            result = conn.execute(upsert_sql, record)
            if result.rowcount:
                inserted += 1

    print(f"  Done — {inserted} rows upserted into tenders table")
    engine.dispose()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else None
    import_file(_pick_file(path))
