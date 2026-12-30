"""Candidate log (D4.1): append-only, rejected rows kept, duplicates detected."""

from datetime import date, datetime

import pytest
from pydantic import ValidationError

from suits_of_armor.secretary.candidates import (
    COLUMNS,
    RULE_FIELDS,
    CandidateLog,
    CandidateRow,
    summarize,
)

SIGN = date(2020, 12, 20)


def row(**kw):
    base = dict(target_name="Example Target Corp", target_cik="1111111", signing_date=SIGN, found_by="fts_sic")
    base.update(kw)
    return CandidateRow(**base)


def all_pass():
    return {name: "pass" for name in RULE_FIELDS}


def test_columns_cover_d41():
    for col in ("target_name", "target_cik", "buyer_name", "signing_date", "accession_number",
                "evidence", "rejection_reason", "source_form", "exhibit_number", *RULE_FIELDS):
        assert col in COLUMNS


def test_cik_is_padded():
    assert row().target_cik == "0001111111"


def test_round_trip(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    r = row(accession_number="0000000001-20-000001", source_form="8-K", exhibit_number="EX-2.1",
            deal_value_usd=4.4e9, defense_revenue_share=0.9, evidence="10-K sentence ... (accession X)")
    assert log.append(r, now=datetime(2026, 12, 29, 10))
    back = log.read()
    assert len(back) == 1
    assert back[0].content() == r.content()
    assert back[0].logged_at == datetime(2026, 12, 29, 10)


def test_exact_repeat_is_not_written(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    assert log.append(row())
    assert not log.append(row())  # a second search found the same deal
    assert len(log.read()) == 1


def test_rejection_is_appended_and_earlier_rows_stay(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    log.append(row(), now=datetime(2026, 12, 29, 10))
    log.append(row(status="rejected", rule5_defense_revenue="fail",
                   rejection_reason="10-K shows 12% defense revenue"), now=datetime(2026, 12, 29, 11))
    rows = log.read()
    assert len(rows) == 2  # nothing deleted
    current = log.latest()[("0001111111", SIGN)]
    assert current.status == "rejected"


def test_two_agreements_by_same_target_are_two_candidates(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    log.append(row(signing_date=date(2020, 12, 20)))
    log.append(row(signing_date=date(2022, 12, 17)))
    assert len(log.latest()) == 2


def test_rejected_needs_reason():
    with pytest.raises(ValidationError):
        row(status="rejected")


def test_kept_must_pass_every_rule():
    with pytest.raises(ValidationError):
        row(status="kept")
    assert row(status="kept", **all_pass()).status == "kept"


def test_ambiguous_usg_only_for_rule5():
    assert row(rule5_defense_revenue="ambiguous_usg").rule5_defense_revenue == "ambiguous_usg"
    with pytest.raises(ValidationError):
        row(rule1_public_us_target="ambiguous_usg")


def test_conflicting_accessions_are_reported(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    log.append(row(accession_number="0000000001-20-000001"))
    log.append(row(accession_number="0000000002-20-000002"))
    assert log.conflicts() == [(("0001111111", SIGN), ["0000000001-20-000001", "0000000002-20-000002"])]


def test_wrong_header_fails_loudly(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("target_name,oops\nx,y\n")
    with pytest.raises(ValueError, match="columns"):
        CandidateLog(p).read()


def test_summarize(tmp_path):
    log = CandidateLog(tmp_path / "c.csv")
    log.append(row())
    log.append(row(target_cik="2", status="rejected", rejection_reason="SPAC"))
    assert summarize(log.latest().values()) == {"pending": 1, "kept": 0, "rejected": 1}
