"""DuckDB storage for the data layers (PLAN.md, Architecture).

Layers: raw_filings, sections, agent_answers, human_labels, release.
This file defines raw_filings fully, because the Secretary needs it first.
The other layers get their columns in the milestone that first writes them.

raw_filings is append-only: a stored filing is never changed, and any
accession number already stored is skipped (incremental runs).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import duckdb

from suits_of_armor import config

RAW_FILINGS_DDL = """
CREATE TABLE IF NOT EXISTS raw_filings (
    accession_number VARCHAR NOT NULL,  -- e.g. 0001193125-20-323102
    document_url     VARCHAR NOT NULL,  -- the exact document fetched
    cik              VARCHAR,           -- filer CIK, zero-padded to 10 digits
    form_type        VARCHAR,           -- 8-K, DEFM14A, SC TO-T, 10-K, ...
    exhibit_number   VARCHAR,           -- EX-2.1 etc., null for the main document
    filed_date       DATE,
    sha256           VARCHAR NOT NULL,  -- hash of the exact bytes fetched
    local_path       VARCHAR NOT NULL,  -- where the bytes are cached (gitignored)
    fetched_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (accession_number, document_url)
);
"""


@dataclass(frozen=True)
class RawFiling:
    accession_number: str
    document_url: str
    sha256: str
    local_path: str
    fetched_at: datetime
    cik: str | None = None
    form_type: str | None = None
    exhibit_number: str | None = None
    filed_date: date | None = None


def connect(path: Path | str | None = None) -> duckdb.DuckDBPyConnection:
    """Open the project database (or an in-memory one with ":memory:") and create tables."""
    if path is None:
        path = config.DB_PATH
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(RAW_FILINGS_DDL)
    return con


def has_document(con: duckdb.DuckDBPyConnection, accession_number: str, document_url: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM raw_filings WHERE accession_number = ? AND document_url = ?",
        [accession_number, document_url],
    ).fetchone()
    return row is not None


def has_accession(con: duckdb.DuckDBPyConnection, accession_number: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM raw_filings WHERE accession_number = ? LIMIT 1", [accession_number]
    ).fetchone()
    return row is not None


def insert_raw_filing(con: duckdb.DuckDBPyConnection, f: RawFiling) -> bool:
    """Store one fetched document. Returns False (and changes nothing) if it is already stored."""
    if has_document(con, f.accession_number, f.document_url):
        return False
    con.execute(
        "INSERT INTO raw_filings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            f.accession_number, f.document_url, f.cik, f.form_type, f.exhibit_number,
            f.filed_date, f.sha256, f.local_path, f.fetched_at,
        ],
    )
    return True
