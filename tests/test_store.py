from datetime import datetime

from suits_of_armor import store


def _filing(url="https://www.sec.gov/Archives/edgar/data/1/a.htm"):
    return store.RawFiling(
        accession_number="0000000000-20-000001",
        document_url=url,
        sha256="ab" * 32,
        local_path="data/cache/x.htm",
        fetched_at=datetime(2026, 12, 29, 12, 0, 0),
        form_type="8-K",
        exhibit_number="EX-2.1",
    )


def test_insert_then_skip_duplicate():
    con = store.connect(":memory:")
    assert store.insert_raw_filing(con, _filing()) is True
    assert store.insert_raw_filing(con, _filing()) is False
    assert con.execute("SELECT count(*) FROM raw_filings").fetchone()[0] == 1


def test_same_accession_different_document_is_kept():
    con = store.connect(":memory:")
    store.insert_raw_filing(con, _filing())
    store.insert_raw_filing(con, _filing(url="https://www.sec.gov/Archives/edgar/data/1/b.htm"))
    assert store.has_accession(con, "0000000000-20-000001")
    assert con.execute("SELECT count(*) FROM raw_filings").fetchone()[0] == 2
