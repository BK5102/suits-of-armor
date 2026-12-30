"""Fetch a filing document and store it in raw_filings (the untouched layer).

Incremental: if the (accession number, document URL) pair is already stored,
nothing is fetched. The bytes are saved exactly as received, and their
SHA-256 is recorded, so any later quote can be traced to these bytes.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from suits_of_armor import config, store
from suits_of_armor.secretary.edgar import check_accession
from suits_of_armor.secretary.http import SecClient


def _safe_name(url: str) -> str:
    name = url.rstrip("/").rsplit("/", 1)[-1] or "document"
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def _display_path(path: Path) -> str:
    """Store paths relative to the repo when possible, so the database is portable."""
    try:
        return path.resolve().relative_to(config.REPO_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def fetch_and_store(
    client: SecClient,
    con: duckdb.DuckDBPyConnection,
    accession_number: str,
    url: str,
    *,
    cik: str | None = None,
    form_type: str | None = None,
    exhibit_number: str | None = None,
    filed_date: date | None = None,
    raw_dir: Path | str | None = None,
    now: datetime | None = None,
) -> store.RawFiling | None:
    """Return the stored record, or None if this document was already stored."""
    check_accession(accession_number)
    if store.has_document(con, accession_number, url):
        return None

    # use_cache=False: the bytes are kept once, in raw_dir, not also in the HTTP cache.
    content = client.get_bytes(url, use_cache=False)
    digest = hashlib.sha256(content).hexdigest()

    base = Path(raw_dir) if raw_dir is not None else config.CACHE_DIR / "raw"
    path = base / accession_number / _safe_name(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)

    record = store.RawFiling(
        accession_number=accession_number,
        document_url=url,
        sha256=digest,
        local_path=_display_path(path),
        fetched_at=now or datetime.now(timezone.utc).replace(tzinfo=None),
        cik=cik,
        form_type=form_type,
        exhibit_number=exhibit_number,
        filed_date=filed_date,
    )
    store.insert_raw_filing(con, record)
    return record


def verify_stored(record: store.RawFiling) -> bool:
    """True if the stored bytes still match the recorded hash."""
    path = Path(record.local_path)
    if not path.is_absolute():
        path = config.REPO_ROOT / path
    return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == record.sha256
