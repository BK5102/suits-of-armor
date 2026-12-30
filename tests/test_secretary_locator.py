"""Agreement locator (D4.2 Option C): ranking, classification, duplicates, end to end on fakes."""

from datetime import date
from pathlib import Path

import httpx
import pytest

from suits_of_armor.secretary import edgar
from suits_of_armor.secretary.http import SecClient
from suits_of_armor.secretary.locator import (
    CandidateDocument,
    Deal,
    DocKind,
    candidate_filings,
    classify_document,
    contained_in,
    document_tier,
    duplicate_groups,
    locate_agreement,
    looks_like_merger_agreement,
    proxy_has_agreement_annex,
    rank_documents,
)
from suits_of_armor.secretary.text import to_text

FIX = Path(__file__).parent / "fixtures" / "secretary"
UA = "Test Client test@example.invalid"


def text_of(name):
    return to_text((FIX / name).read_bytes())


# classification -------------------------------------------------------------


def test_merger_agreement_is_recognized():
    kind, reason = classify_document(text_of("merger_agreement.htm"))
    assert kind is DocKind.MERGER_AGREEMENT, reason
    assert looks_like_merger_agreement(text_of("merger_agreement.htm"))


def test_credit_agreement_is_rejected_even_though_it_mentions_the_merger():
    kind, _ = classify_document(text_of("credit_agreement.htm"))
    assert kind is DocKind.OTHER
    assert not looks_like_merger_agreement(text_of("credit_agreement.htm"))


def test_voting_agreement_is_rejected():
    assert classify_document(text_of("voting_agreement.htm"))[0] is DocKind.OTHER


def test_amendment_is_its_own_kind():
    assert classify_document(text_of("amendment.htm"))[0] is DocKind.AMENDMENT


@pytest.mark.parametrize("line,kind", [
    ("AGREEMENT AND PLAN OF MERGER", DocKind.MERGER_AGREEMENT),
    ("Exhibit 2.1 Agreement and Plan of Merger", DocKind.MERGER_AGREEMENT),
    ("MERGER AGREEMENT", DocKind.MERGER_AGREEMENT),
    ("FIRST AMENDMENT TO AGREEMENT AND PLAN OF MERGER", DocKind.AMENDMENT),
    ("Amendment No. 2 to the Merger Agreement", DocKind.AMENDMENT),
    ("TENDER AND SUPPORT AGREEMENT", DocKind.OTHER),
    ("This Agreement and Plan of Merger is entered into as of the date first written above", DocKind.OTHER),
    ("Press release: Example Buyer to acquire Example Target under the merger agreement", DocKind.OTHER),
])
def test_title_lines(line, kind):
    assert classify_document(line)[0] is kind


def test_sentence_mentioning_merger_agreement_is_not_a_title():
    text = "Dear Stockholder:\nYou are invited to vote on the merger agreement described below."
    assert classify_document(text)[0] is DocKind.OTHER


def test_proxy_annex_detection():
    assert proxy_has_agreement_annex(text_of("proxy.htm"))
    assert not proxy_has_agreement_annex("Dear stockholder. The merger agreement is described in this proxy.")


# ranking ---------------------------------------------------------------------


def doc(role, form, doc_type, filed=date(2020, 12, 21), seq="1", url=None):
    return CandidateDocument(role, "1", "0000000001-20-000001", form, doc_type,
                             url or f"https://x/{role}/{form}/{doc_type}", filed, seq=seq)


def test_tiers_follow_d42_order():
    assert document_tier("target", "8-K", "EX-2.1") == 1
    assert document_tier("buyer", "8-K", "EX-2.1") == 2
    assert document_tier("target", "8-K", "EX-10.1") == 3
    assert document_tier("buyer", "8-K", "EX-99.1") == 3
    assert document_tier("target", "DEFM14A", "DEFM14A") == 4
    assert document_tier("target", "SC TO-T", "EX-99.(D)(1)") == 5
    assert document_tier("target", "8-K", "8-K") is None  # the 8-K cover document itself
    assert document_tier("target", "8-K", "EX-101.SCH") is None
    assert document_tier("target", "10-K", "EX-2.1") is None


def test_rank_documents_order_and_filtering():
    docs = [
        doc("target", "SC TO-T", "EX-99.(D)(1)"),
        doc("buyer", "8-K", "EX-2.1"),
        doc("target", "S-4", "S-4"),
        doc("target", "DEFM14A", "DEFM14A"),
        doc("buyer", "8-K", "EX-99.1"),
        doc("target", "8-K", "EX-10.1"),
        doc("target", "8-K", "EX-2.1"),
        doc("target", "8-K", "8-K"),
    ]
    ranked = [(d.role, d.form, d.doc_type) for d in rank_documents(docs)]
    assert ranked == [
        ("target", "8-K", "EX-2.1"),
        ("buyer", "8-K", "EX-2.1"),
        ("target", "8-K", "EX-10.1"),
        ("buyer", "8-K", "EX-99.1"),
        ("target", "DEFM14A", "DEFM14A"),  # DEFM14A before S-4 within tier 4
        ("target", "S-4", "S-4"),
        ("target", "SC TO-T", "EX-99.(D)(1)"),
    ]


def test_candidate_filings_uses_windows():
    deal = Deal("0001111111", date(2020, 12, 20), "0002222222")
    target = edgar.parse_submissions(__import__("json").loads((FIX / "submissions_target.json").read_text()))
    buyer = edgar.parse_submissions(__import__("json").loads((FIX / "submissions_buyer.json").read_text()))
    found = {(c.role, c.filing.accession_number) for c in candidate_filings(deal, target, buyer)}
    assert found == {
        ("target", "0000000001-20-000001"),  # 8-K one day after signing
        ("target", "0000000003-21-000003"),  # DEFM14A within a year
        ("buyer", "0000000002-20-000002"),   # buyer 8-K
    }
    # the 10-K and the 8-K from a year before signing are excluded


# duplicates ------------------------------------------------------------------


def test_duplicate_groups_ignore_formatting():
    a = "AGREEMENT AND PLAN OF MERGER\nSection 1.1  The Merger."
    b = "Agreement and Plan of Merger  section 1.1 the merger"
    c = "CREDIT AGREEMENT"
    assert duplicate_groups({"target_8k": a, "buyer_8k": b, "credit": c}) == [["buyer_8k", "target_8k"]]


def test_contained_in_finds_agreement_inside_proxy():
    agreement = " ".join(f"Section {i}. The parties agree to covenant number {i} in full." for i in range(200))
    proxy = "Dear stockholder, please vote. " * 50 + "ANNEX A " + agreement.upper() + " ANNEX B fairness opinion"
    assert contained_in(agreement, proxy)
    other = " ".join(f"Section {i}. A different covenant {i * 7}." for i in range(200))
    assert not contained_in(other, proxy)


# end to end on fakes ------------------------------------------------------------


def test_locate_agreement_picks_target_ex21_and_logs_checks(tmp_path):
    routes = {
        "CIK0001111111.json": (FIX / "submissions_target.json").read_bytes(),
        "CIK0002222222.json": (FIX / "submissions_buyer.json").read_bytes(),
        "CIK0002222222-submissions-001.json": (FIX / "submissions_buyer_page1.json").read_bytes(),
        "0000000001-20-000001-index.htm": (FIX / "index_target_8k.htm").read_bytes(),
        "/000000000120000001/ex21.htm": (FIX / "merger_agreement.htm").read_bytes(),
        "/000000000120000001/ex991.htm": b"<html><p>PRESS RELEASE</p></html>",
    }

    def handler(request):
        url = str(request.url)
        for key, body in routes.items():
            if key in url:
                return httpx.Response(200, content=body)
        # Index pages for the other filings: empty tables, so no documents.
        if url.endswith("-index.htm"):
            return httpx.Response(200, content=b"<html><table class='tableFile'></table></html>")
        return httpx.Response(404)

    c = SecClient(UA, cache_dir=tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)
    result = locate_agreement(c, Deal("0001111111", date(2020, 12, 20), "0002222222"))
    assert result.agreement is not None
    assert result.agreement.doc_type == "EX-2.1" and result.agreement.role == "target"
    assert result.agreement.url.endswith("/000000000120000001/ex21.htm")
    assert result.checked[0][1] is DocKind.MERGER_AGREEMENT
