"""Thin, typed wrappers around three SEC EDGAR endpoints.

Each wrapper has a pure parse function (tested on hand-written fakes) and a
fetch function that goes through SecClient.

UNVERIFIED: the response formats below were written from the SEC's public
documentation and general knowledge, not from live responses. They must be
checked against real responses before milestone 3 collection starts.

1. Full-text search:  https://efts.sec.gov/LATEST/search-index
   Query parameters used: q, dateRange=custom, startdt, enddt, forms, from.
   Response (Elasticsearch style): {"hits": {"total": {"value": N},
   "hits": [{"_id": "<accession>:<filename>", "_source": {"ciks": [...],
   "display_names": [...], "file_date": "YYYY-MM-DD", "form": "8-K",
   "root_forms": [...], "adsh": "<accession>", "file_type": "EX-2.1",
   "file_description": "...", "sics": [...]}}]}}
   Full-text search covers filings from 2001 onward (kickoff claim, D11, UNVERIFIED).

2. Company submissions:  https://data.sec.gov/submissions/CIK##########.json
   Response: {"cik", "name", "sic", "sicDescription", "tickers", "exchanges",
   "filings": {"recent": {parallel arrays: "accessionNumber", "filingDate",
   "reportDate", "form", "primaryDocument", "primaryDocDescription", "items"},
   "files": [{"name": "CIK##########-submissions-001.json", ...}]}}
   Older pages (from "files") hold the same parallel arrays at the top level.

3. Filing index:  https://www.sec.gov/Archives/edgar/data/<cik>/<accession
   without dashes>/<accession>-index.htm
   An HTML page with a table (class "tableFile") whose rows are:
   Seq | Description | Document (link) | Type | Size.
   The Type column holds the exhibit type, e.g. "EX-2.1".
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode, urljoin

from suits_of_armor.secretary.http import SecClient

FTS_URL = "https://efts.sec.gov/LATEST/search-index"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SUBMISSIONS_PAGE_URL = "https://data.sec.gov/submissions/{name}"
ARCHIVES_BASE = "https://www.sec.gov/Archives/edgar/data"

ACCESSION_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")


# helpers -------------------------------------------------------------------


def pad_cik(cik: str | int) -> str:
    digits = str(cik).strip().lstrip("0") or "0"
    if not digits.isdigit():
        raise ValueError(f"not a CIK: {cik!r}")
    return digits.zfill(10)


def check_accession(accession: str) -> str:
    if not ACCESSION_RE.match(accession):
        raise ValueError(f"not an accession number (##########-##-######): {accession!r}")
    return accession


def filing_folder_url(cik: str | int, accession: str) -> str:
    return f"{ARCHIVES_BASE}/{int(pad_cik(cik))}/{check_accession(accession).replace('-', '')}"


def document_url(cik: str | int, accession: str, filename: str) -> str:
    return f"{filing_folder_url(cik, accession)}/{filename}"


def filing_index_url(cik: str | int, accession: str) -> str:
    return f"{filing_folder_url(cik, accession)}/{accession}-index.htm"


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


# 1. full-text search -------------------------------------------------------


@dataclass(frozen=True)
class FtsHit:
    accession_number: str
    filename: str
    ciks: tuple[str, ...]
    display_names: tuple[str, ...]
    form: str
    file_type: str
    file_description: str
    filed_date: date | None
    sics: tuple[str, ...] = ()

    @property
    def url(self) -> str:
        if not self.ciks:
            raise ValueError(f"hit {self.accession_number} has no CIK")
        return document_url(self.ciks[0], self.accession_number, self.filename)


@dataclass(frozen=True)
class FtsPage:
    total: int
    hits: tuple[FtsHit, ...]


def fts_query_url(
    q: str,
    start: date | None = None,
    end: date | None = None,
    forms: list[str] | None = None,
    offset: int = 0,
) -> str:
    params: dict[str, str] = {"q": q}
    if start or end:
        params["dateRange"] = "custom"
        if start:
            params["startdt"] = start.isoformat()
        if end:
            params["enddt"] = end.isoformat()
    if forms:
        params["forms"] = ",".join(forms)
    if offset:
        params["from"] = str(offset)
    return f"{FTS_URL}?{urlencode(params)}"


def parse_fts(payload: dict[str, Any]) -> FtsPage:
    hits_obj = payload.get("hits") or {}
    total_obj = hits_obj.get("total") or {}
    total = int(total_obj.get("value", 0)) if isinstance(total_obj, dict) else int(total_obj)
    hits = []
    for raw in hits_obj.get("hits") or []:
        src = raw.get("_source") or {}
        raw_id = str(raw.get("_id", ""))
        accession, _, filename = raw_id.partition(":")
        accession = str(src.get("adsh") or accession)
        hits.append(
            FtsHit(
                accession_number=accession,
                filename=filename,
                ciks=tuple(str(c) for c in src.get("ciks") or []),
                display_names=tuple(str(n) for n in src.get("display_names") or []),
                form=str(src.get("form") or ""),
                file_type=str(src.get("file_type") or ""),
                file_description=str(src.get("file_description") or ""),
                filed_date=_parse_date(src.get("file_date")),
                sics=tuple(str(s) for s in src.get("sics") or []),
            )
        )
    return FtsPage(total=total, hits=tuple(hits))


def full_text_search(
    client: SecClient,
    q: str,
    start: date | None = None,
    end: date | None = None,
    forms: list[str] | None = None,
    *,
    max_pages: int = 100,
    refresh: bool = False,
) -> Iterator[FtsHit]:
    """Yield every hit, page by page, until no new hits come back or max_pages is reached."""
    offset = 0
    for _ in range(max_pages):
        page = parse_fts(client.get_json(fts_query_url(q, start, end, forms, offset), refresh=refresh))
        if not page.hits:
            return
        yield from page.hits
        offset += len(page.hits)
        if offset >= page.total:
            return


# 2. company submissions ----------------------------------------------------


@dataclass(frozen=True)
class FilingRef:
    accession_number: str
    form: str
    filed_date: date | None
    primary_document: str
    report_date: date | None = None
    description: str = ""
    items: str = ""


@dataclass(frozen=True)
class CompanySubmissions:
    cik: str
    name: str
    sic: str
    sic_description: str
    tickers: tuple[str, ...]
    exchanges: tuple[str, ...]
    filings: tuple[FilingRef, ...]
    extra_pages: tuple[str, ...] = field(default=())


def _parse_filing_arrays(arrays: dict[str, Any]) -> list[FilingRef]:
    accessions = arrays.get("accessionNumber") or []
    n = len(accessions)

    def col(name: str) -> list[Any]:
        values = list(arrays.get(name) or [])
        return values + [None] * (n - len(values))

    forms, filed, primary = col("form"), col("filingDate"), col("primaryDocument")
    reports, descs, items = col("reportDate"), col("primaryDocDescription"), col("items")
    return [
        FilingRef(
            accession_number=str(accessions[i]),
            form=str(forms[i] or ""),
            filed_date=_parse_date(filed[i]),
            primary_document=str(primary[i] or ""),
            report_date=_parse_date(reports[i]),
            description=str(descs[i] or ""),
            items=str(items[i] or ""),
        )
        for i in range(n)
    ]


def parse_submissions(payload: dict[str, Any]) -> CompanySubmissions:
    filings_obj = payload.get("filings") or {}
    return CompanySubmissions(
        cik=pad_cik(payload.get("cik", "0")),
        name=str(payload.get("name") or ""),
        sic=str(payload.get("sic") or ""),
        sic_description=str(payload.get("sicDescription") or ""),
        tickers=tuple(payload.get("tickers") or []),
        exchanges=tuple(str(e) for e in payload.get("exchanges") or [] if e),
        filings=tuple(_parse_filing_arrays(filings_obj.get("recent") or {})),
        extra_pages=tuple(str(f["name"]) for f in filings_obj.get("files") or [] if f.get("name")),
    )


def parse_submissions_page(payload: dict[str, Any]) -> list[FilingRef]:
    return _parse_filing_arrays(payload)


def company_submissions(client: SecClient, cik: str | int, *, all_pages: bool = True) -> CompanySubmissions:
    """All filings of one company. Older filings live in extra pages, fetched when all_pages is True."""
    subs = parse_submissions(client.get_json(SUBMISSIONS_URL.format(cik=pad_cik(cik))))
    if not all_pages or not subs.extra_pages:
        return subs
    more: list[FilingRef] = list(subs.filings)
    for name in subs.extra_pages:
        more.extend(parse_submissions_page(client.get_json(SUBMISSIONS_PAGE_URL.format(name=name))))
    return CompanySubmissions(
        cik=subs.cik, name=subs.name, sic=subs.sic, sic_description=subs.sic_description,
        tickers=subs.tickers, exchanges=subs.exchanges, filings=tuple(more), extra_pages=subs.extra_pages,
    )


# 3. filing index -----------------------------------------------------------


@dataclass(frozen=True)
class IndexDocument:
    seq: str
    description: str
    filename: str
    url: str
    doc_type: str  # e.g. "8-K", "EX-2.1", "EX-99.(D)(1)"
    size: str


class _IndexTableParser(HTMLParser):
    """Collects rows of every table whose class includes 'tableFile'."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[tuple[str, str | None]]] = []  # each cell: (text, href)
        self._in_table = 0
        self._row: list[tuple[str, str | None]] | None = None
        self._cell: list[str] | None = None
        self._href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "table" and "tablefile" in (a.get("class") or "").lower():
            self._in_table += 1
        elif self._in_table and tag == "tr":
            self._row = []
        elif self._in_table and tag in ("td", "th") and self._row is not None:
            self._cell, self._href = [], None
        elif self._in_table and tag == "a" and self._cell is not None and self._href is None:
            self._href = a.get("href")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._in_table:
            self._in_table -= 1
        elif self._in_table and tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append((" ".join("".join(self._cell).split()), self._href))
            self._cell = None
        elif self._in_table and tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def parse_filing_index(html_text: str, base_url: str) -> list[IndexDocument]:
    parser = _IndexTableParser()
    parser.feed(html_text)
    parser.close()
    docs = []
    for row in parser.rows:
        if len(row) < 4 or row[0][0].lower() == "seq":
            continue  # header row or malformed row
        seq, desc, doc, typ = row[0][0], row[1][0], row[2], row[3][0]
        size = row[4][0] if len(row) > 4 else ""
        href = doc[1]
        if not href:
            continue
        # Index pages sometimes link through the inline XBRL viewer: /ix?doc=/Archives/...
        href = re.sub(r"^/ix\?doc=", "", href)
        url = urljoin(base_url, href)
        docs.append(IndexDocument(seq, desc, url.rsplit("/", 1)[-1], url, typ.upper(), size))
    return docs


def filing_index(client: SecClient, cik: str | int, accession: str) -> list[IndexDocument]:
    url = filing_index_url(cik, accession)
    return parse_filing_index(client.get_bytes(url).decode("utf-8", errors="replace"), url)

