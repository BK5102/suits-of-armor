"""EDGAR wrappers on hand-written fake responses (formats UNVERIFIED against live SEC)."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from suits_of_armor.secretary import edgar
from suits_of_armor.secretary.http import SecClient

FIX = Path(__file__).parent / "fixtures" / "secretary"
UA = "Test Client test@example.invalid"


def fixture_json(name):
    return json.loads((FIX / name).read_text())


def client_for(routes, tmp_path):
    def handler(request):
        url = str(request.url)
        for key, body in routes.items():
            if key in url:
                return httpx.Response(200, content=body)
        return httpx.Response(404)

    return SecClient(UA, cache_dir=tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_pad_cik_and_urls():
    assert edgar.pad_cik(40888) == "0000040888"
    assert edgar.pad_cik("0000040888") == "0000040888"
    with pytest.raises(ValueError):
        edgar.pad_cik("abc")
    assert edgar.document_url("0001111111", "0000000001-20-000001", "ex21.htm") == (
        "https://www.sec.gov/Archives/edgar/data/1111111/000000000120000001/ex21.htm"
    )
    assert edgar.filing_index_url(1111111, "0000000001-20-000001").endswith(
        "/1111111/000000000120000001/0000000001-20-000001-index.htm"
    )
    with pytest.raises(ValueError):
        edgar.check_accession("000000000120000001")


def test_fts_query_url_parameters():
    url = edgar.fts_query_url('"Agreement and Plan of Merger"', date(2020, 1, 1), date(2020, 12, 31), ["8-K", "DEFM14A"], 100)
    qs = parse_qs(urlparse(url).query)
    assert urlparse(url).netloc == "efts.sec.gov"
    assert qs["q"] == ['"Agreement and Plan of Merger"']
    assert qs["dateRange"] == ["custom"] and qs["startdt"] == ["2020-01-01"] and qs["enddt"] == ["2020-12-31"]
    assert qs["forms"] == ["8-K,DEFM14A"] and qs["from"] == ["100"]


def test_parse_fts():
    page = edgar.parse_fts(fixture_json("fts_page1.json"))
    assert page.total == 3 and len(page.hits) == 2
    h = page.hits[0]
    assert h.accession_number == "0000000001-20-000001" and h.filename == "ex21.htm"
    assert h.file_type == "EX-2.1" and h.form == "8-K" and h.filed_date == date(2020, 12, 21)
    assert h.url == "https://www.sec.gov/Archives/edgar/data/1111111/000000000120000001/ex21.htm"


def test_full_text_search_pages_until_total(tmp_path):
    p1 = (FIX / "fts_page1.json").read_bytes()
    p2 = (FIX / "fts_page2.json").read_bytes()

    def handler(request):
        offset = parse_qs(urlparse(str(request.url)).query).get("from", ["0"])[0]
        return httpx.Response(200, content={"0": p1, "2": p2}.get(offset, b'{"hits":{"total":{"value":3},"hits":[]}}'))

    c = SecClient(UA, cache_dir=tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)
    hits = list(edgar.full_text_search(c, "merger", forms=["8-K"]))
    assert [h.accession_number for h in hits] == [
        "0000000001-20-000001", "0000000002-20-000002", "0000000003-21-000003"]
    assert c.requests_made == 2  # stopped at the reported total


def test_parse_submissions():
    s = edgar.parse_submissions(fixture_json("submissions_target.json"))
    assert s.cik == "0001111111" and s.sic == "3760" and s.exchanges == ("NYSE",)
    assert len(s.filings) == 4
    f = s.filings[0]
    assert f.accession_number == "0000000001-20-000001" and f.form == "8-K"
    assert f.filed_date == date(2020, 12, 21) and f.items == "1.01,9.01"
    assert s.filings[1].report_date is None  # empty string becomes None


def test_company_submissions_reads_older_pages(tmp_path):
    c = client_for({
        "CIK0002222222.json": (FIX / "submissions_buyer.json").read_bytes(),
        "CIK0002222222-submissions-001.json": (FIX / "submissions_buyer_page1.json").read_bytes(),
    }, tmp_path)
    s = edgar.company_submissions(c, 2222222)
    assert [f.accession_number for f in s.filings] == ["0000000002-20-000002", "0000000009-05-000009"]


def test_parse_filing_index():
    base = edgar.filing_index_url(1111111, "0000000001-20-000001")
    docs = edgar.parse_filing_index((FIX / "index_target_8k.htm").read_text(), base)
    types = [d.doc_type for d in docs]
    assert types == ["8-K", "EX-2.1", "EX-99.1", "EX-101.SCH"]
    ex21 = docs[1]
    # the inline XBRL viewer prefix is removed from the link
    assert ex21.url == "https://www.sec.gov/Archives/edgar/data/1111111/000000000120000001/ex21.htm"
    assert ex21.filename == "ex21.htm" and ex21.seq == "2"
