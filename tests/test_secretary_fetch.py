"""fetch_and_store: exact bytes, SHA-256, incremental skip."""

import hashlib
from datetime import date, datetime

import httpx

from suits_of_armor import store
from suits_of_armor.secretary.fetch import fetch_and_store, verify_stored
from suits_of_armor.secretary.http import SecClient

UA = "Test Client test@example.invalid"
URL = "https://www.sec.gov/Archives/edgar/data/1111111/000000000120000001/ex21.htm"
ACC = "0000000001-20-000001"
BODY = b"<html>fake agreement \xe2\x80\x9cquoted\xe2\x80\x9d</html>"


def make(tmp_path, calls):
    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=BODY)

    return SecClient(UA, cache_dir=tmp_path / "http", transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_stores_exact_bytes_and_hash(tmp_path):
    calls = []
    con = store.connect(":memory:")
    rec = fetch_and_store(make(tmp_path, calls), con, ACC, URL, cik="0001111111", form_type="8-K",
                          exhibit_number="EX-2.1", filed_date=date(2020, 12, 21), raw_dir=tmp_path / "raw",
                          now=datetime(2026, 12, 29))
    assert rec is not None
    assert rec.sha256 == hashlib.sha256(BODY).hexdigest()
    saved = tmp_path / "raw" / ACC / "ex21.htm"
    assert saved.read_bytes() == BODY
    assert verify_stored(rec)
    row = con.execute("SELECT sha256, exhibit_number, form_type FROM raw_filings").fetchone()
    assert row == (rec.sha256, "EX-2.1", "8-K")
    # bytes are kept once, not also in the HTTP cache
    assert not (tmp_path / "http").exists()


def test_already_stored_document_is_not_fetched_again(tmp_path):
    calls = []
    con = store.connect(":memory:")
    client = make(tmp_path, calls)
    assert fetch_and_store(client, con, ACC, URL, raw_dir=tmp_path / "raw") is not None
    assert fetch_and_store(client, con, ACC, URL, raw_dir=tmp_path / "raw") is None
    assert len(calls) == 1
    assert con.execute("SELECT count(*) FROM raw_filings").fetchone()[0] == 1


def test_verify_detects_changed_file(tmp_path):
    con = store.connect(":memory:")
    rec = fetch_and_store(make(tmp_path, []), con, ACC, URL, raw_dir=tmp_path / "raw")
    (tmp_path / "raw" / ACC / "ex21.htm").write_bytes(b"tampered")
    assert not verify_stored(rec)
