from datetime import date
from decimal import Decimal

import pytest
from test_schemas import CUBIC_AMENDED_FEE, PLACEHOLDER_QUOTE, answer, base_record, make_record

from suits_of_armor import checks as c
from suits_of_armor.schemas import DealRecord

SOURCE = f"Article 1. {PLACEHOLDER_QUOTE}. Article 2. More text here."


def _sources(*records, text=SOURCE):
    return {r.accession_number: [text] for r in records}


# ---------------- quotes ----------------

def test_clean_record_passes():
    r = make_record()
    c.run_all([r], _sources(r))


def test_missing_quote_found_even_if_schema_was_bypassed():
    good = make_record()
    bad_answer = good.effort_level.model_construct(
        value="capped", quote="", section="", label_source="agent_only", notes="", status="answered"
    )
    bad = good.model_copy(update={"effort_level": bad_answer})
    failures = c.find_missing_quotes(bad)
    assert len(failures) == 1 and isinstance(failures[0], c.MissingQuoteError)


def test_quote_not_in_source():
    r = make_record(effort_level=answer("capped", quote="This sentence is not in the agreement at all."))
    with pytest.raises(c.CheckFailures) as e:
        c.run_all([r], _sources(r))
    assert any(isinstance(f, c.QuoteNotInSourceError) for f in e.value.failures)


def test_quote_found_in_amendment_text():
    amendment_quote = "The Parent Termination Fee is hereby amended in full."
    r = make_record(effort_level=answer("capped", quote=amendment_quote))
    c.run_all([r], {r.accession_number: [SOURCE, "Amendment No. 1. " + amendment_quote]})


def test_record_with_quotes_but_no_source_fails():
    r = make_record()
    with pytest.raises(c.CheckFailures, match="no source text"):
        c.run_all([r], {})


def test_short_quote_fails():
    r = make_record(effort_level=answer("capped", quote="Article 2."))
    failures = c.find_quotes_not_in_source(r, [SOURCE])
    assert len(failures) == 1 and isinstance(failures[0], c.QuoteTooShortCheckError)


# ---------------- duplicates ----------------

def test_duplicate_accession():
    a, b = make_record(), make_record(target_cik="0000000002")
    failures = c.find_duplicates([a, b])
    assert len(failures) == 1 and "accession" in str(failures[0])


def test_duplicate_target_and_signing_date():
    a = make_record()
    b = make_record(accession_number="0000000000-20-000002")
    failures = c.find_duplicates([a, b])
    assert len(failures) == 1 and "target CIK" in str(failures[0])


def test_same_target_different_dates_is_not_a_duplicate():
    # Like Aerojet Rocketdyne's two separate agreements (D3 rule 7).
    a = make_record()
    b = make_record(accession_number="0000000000-22-000002", signed_date=date(2022, 12, 1),
                    deadline=answer(date(2023, 12, 1)))
    assert c.find_duplicates([a, b]) == []


# ---------------- fee cap ----------------

def _big_fee_record():
    return make_record(deal_value_usd=Decimal(500_000_000),
                       buyer_pays_if_blocked=answer("yes"),
                       buyer_fee_usd=answer(Decimal(150_000_000)))


def test_fee_above_twenty_percent_fails():
    r = _big_fee_record()
    failures = c.find_fee_too_large(r)
    assert len(failures) == 1 and "30.0%" in str(failures[0])


def test_fee_cap_exception_needs_a_reason():
    r = _big_fee_record()
    assert c.find_fee_too_large(r, {r.accession_number: ""}) != []
    assert c.find_fee_too_large(r, {r.accession_number: "Checked: fee is 30% in 7.3(b)."}) == []


def test_fee_at_exactly_twenty_percent_passes():
    r = make_record(deal_value_usd=Decimal(500_000_000), buyer_pays_if_blocked=answer("yes"),
                    buyer_fee_usd=answer(Decimal(100_000_000)))
    assert c.find_fee_too_large(r) == []


# ---------------- amendments ----------------

def test_amendment_found_but_not_read():
    r = make_record(amendments=["0000000000-21-000003"], amendments_checked=False)
    failures = c.find_amendment_not_read(r)
    assert len(failures) == 1 and isinstance(failures[0], c.AmendmentNotReadError)


def test_trap3_cubic_amendment_must_be_read():
    # Cubic after Amendment No. 1 (D18): the fee sits in the other-triggers column.
    data = base_record(buyer_pays_if_blocked=answer("buyer_fee_other_triggers_only"),
                       buyer_fee_other_usd=answer(CUBIC_AMENDED_FEE),
                       amendments=["Amendment No. 1"],
                       amendments_checked=False)
    r = DealRecord(**data)
    with pytest.raises(c.CheckFailures) as e:
        c.run_all([r], _sources(r))
    assert any(isinstance(f, c.AmendmentNotReadError) for f in e.value.failures)


# ---------------- MAUD mapping ----------------

FILES = ["contract_1.txt", "contract_2.txt", "contract_3.txt"]


def test_maud_one_to_one_passes():
    c.check_maud_mapping({"r1": "contract_1.txt", "r2": "contract_2.txt", "r3": "contract_3.txt"}, FILES)


def test_maud_unmapped_file_and_unmatched_row():
    with pytest.raises(c.CheckFailures) as e:
        c.check_maud_mapping({"r1": "contract_1.txt", "r2": None}, FILES)
    msgs = [str(f) for f in e.value.failures]
    assert any("row r2 matched no contract" in m for m in msgs)
    assert any("contract_2.txt has no CSV row" in m for m in msgs)
    assert any("contract_3.txt has no CSV row" in m for m in msgs)


def test_maud_unknown_file():
    with pytest.raises(c.CheckFailures, match="unknown file"):
        c.check_maud_mapping({"r1": "contract_1.txt", "r2": "contract_2.txt",
                              "r3": "contract_3.txt", "r4": "contract_99.txt"}, FILES)


def test_maud_shared_file_needs_a_written_reason():
    mapping = {"r1": "contract_1.txt", "r2": "contract_2.txt", "r3": "contract_3.txt",
               "r4": "contract_3.txt"}
    with pytest.raises(c.CheckFailures, match="one to one"):
        c.check_maud_mapping(mapping, FILES)
    with pytest.raises(c.CheckFailures):
        c.check_maud_mapping(mapping, FILES, allow_shared={"contract_3.txt": "  "})
    c.check_maud_mapping(mapping, FILES, allow_shared={"contract_3.txt": "Same agreement labeled twice; see D8."})


# ---------------- run_all collects everything ----------------

def test_run_all_reports_every_failure_at_once():
    a = _big_fee_record()
    b = make_record(target_cik="0000000002", amendments=["x"], amendments_checked=False,
                    effort_level=answer("capped", quote="Nowhere in the source document."))
    with pytest.raises(c.CheckFailures) as e:
        c.run_all([a, b], _sources(a, b), maud_mapping={"r1": None}, maud_files=["contract_1.txt"])
    kinds = {type(f) for f in e.value.failures}
    assert {c.FeeTooLargeError, c.AmendmentNotReadError, c.QuoteNotInSourceError,
            c.DuplicateDealError, c.UnmappedMaudContractError} <= kinds
    assert str(len(e.value.failures)) in str(e.value)
