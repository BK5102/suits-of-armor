"""Schema rules (D2, D3, D5, D9) and the three kickoff trap cases.

Helpers ``answer`` and ``make_record`` are also used by test_checks.py.
Every value they fill in is a PLACEHOLDER chosen only to satisfy the schema
(for example a $10 billion deal value so the fee cap is not triggered). They
are not facts about any company or deal.
"""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from suits_of_armor.schemas import (
    BuyerPaysIfBlocked,
    DealRecord,
    FieldAnswer,
    FieldStatus,
    LabelSource,
    MustLitigate,
)

PLACEHOLDER_QUOTE = "PLACEHOLDER QUOTE long enough to pass the length rule"


def answer(value, quote=PLACEHOLDER_QUOTE, section="0.0", label_source="human_verified", **kw):
    return {"value": value, "quote": quote, "section": section, "label_source": label_source, **kw}


def base_record(**overrides) -> dict:
    data = {
        "dataset": "comparison",
        "target_name": "PLACEHOLDER TARGET",
        "target_cik": "0000000001",
        "buyer_name": "PLACEHOLDER BUYER",
        "source_url": "https://www.sec.gov/Archives/edgar/data/1/placeholder.htm",
        "accession_number": "0000000000-20-000001",
        "source_form": "8-K",
        "exhibit_number": "EX-2.1",
        "signed_date": date(2020, 6, 1),
        "deal_value_usd": Decimal(10_000_000_000),
        "defense_revenue_share": 0.0,
        "buyer_pays_if_blocked": answer("no_buyer_fee", quote="", section="",
                                        notes="Searched the termination article; no buyer fee."),
        "effort_level": answer("best_efforts_no_cap"),
        "must_litigate": answer("silent", quote="", section="", notes="No litigation clause found."),
        "deadline": answer(date(2021, 6, 1)),
    }
    data.update(overrides)
    return data


def make_record(**overrides) -> DealRecord:
    return DealRecord(**base_record(**overrides))


# ---------------- FieldAnswer: no quote, no answer ----------------

def test_answer_without_quote_is_rejected():
    with pytest.raises(ValidationError, match="No quote, no answer"):
        FieldAnswer[MustLitigate](value="yes", label_source="human_blind")


def test_quote_without_section_is_rejected():
    with pytest.raises(ValidationError, match="section"):
        FieldAnswer[MustLitigate](value="yes", quote=PLACEHOLDER_QUOTE, label_source="human_blind")


def test_absence_value_may_skip_quote_only_with_notes():
    ok = FieldAnswer[MustLitigate](value="silent", label_source="agent_only",
                                   notes="Searched litigat, contest, challenge; nothing found.")
    assert ok.value is MustLitigate.SILENT
    with pytest.raises(ValidationError, match="notes"):
        FieldAnswer[MustLitigate](value="silent", label_source="agent_only")


def test_absence_value_with_a_quote_still_needs_section():
    with pytest.raises(ValidationError, match="section"):
        FieldAnswer[BuyerPaysIfBlocked](value="no_buyer_fee", quote=PLACEHOLDER_QUOTE,
                                        label_source="human_verified")


def test_escalated_field_has_no_value_and_needs_notes():
    esc = FieldAnswer[MustLitigate](status="escalated", label_source="agent_only",
                                    notes="Associates disagree; partner could not settle.")
    assert esc.value is None and esc.status is FieldStatus.ESCALATED
    with pytest.raises(ValidationError, match="never guessed"):
        FieldAnswer[MustLitigate](status="escalated", value="yes", label_source="agent_only",
                                  notes="x")
    with pytest.raises(ValidationError, match="why"):
        FieldAnswer[MustLitigate](status="escalated", label_source="agent_only")


def test_answered_field_without_value_is_rejected():
    with pytest.raises(ValidationError, match="escalated"):
        FieldAnswer[MustLitigate](label_source="agent_only", quote=PLACEHOLDER_QUOTE, section="1")


def test_unknown_enum_value_is_rejected():
    with pytest.raises(ValidationError):
        FieldAnswer[MustLitigate](value="maybe", quote=PLACEHOLDER_QUOTE, section="1",
                                  label_source="agent_only")


# ---------------- DealRecord: single-field rules ----------------

def test_valid_base_record():
    r = make_record()
    assert r.counts_in_finding


@pytest.mark.parametrize("field,value", [
    ("accession_number", "1193125-20-323102"),
    ("target_cik", "40888"),
    ("source_url", "http://example.com/a.htm"),
    ("signed_date", date(2009, 12, 31)),
    ("signed_date", date(2026, 1, 1)),
    ("deal_value_usd", Decimal(99_999_999)),
])
def test_single_field_rules(field, value):
    with pytest.raises(ValidationError):
        make_record(**{field: value})


def test_unknown_column_is_rejected():
    with pytest.raises(ValidationError):
        make_record(favorite_color="blue")


# ---------------- DealRecord: cross-field rules ----------------

def test_yes_needs_a_fee_or_notes():
    with pytest.raises(ValidationError, match="buyer_fee_usd is required"):
        make_record(buyer_pays_if_blocked=answer("yes"))
    ok = make_record(buyer_pays_if_blocked=answer("yes"),
                     buyer_fee_notes="Amount is in an unfiled schedule.")
    assert ok.buyer_fee_usd is None


def test_no_buyer_fee_cannot_have_any_fee():
    with pytest.raises(ValidationError, match="must be empty"):
        make_record(buyer_fee_usd=answer(Decimal(1_000_000)))
    with pytest.raises(ValidationError, match="no_buyer_fee cannot"):
        make_record(buyer_fee_other_usd=answer(Decimal(1_000_000)))


def test_other_fee_allowed_alongside_yes():
    r = make_record(buyer_pays_if_blocked=answer("yes"),
                    buyer_fee_usd=answer(Decimal(300_000_000)),
                    buyer_fee_other_usd=answer(Decimal(500_000_000)))
    assert r.buyer_fee_other_usd.value == Decimal(500_000_000)


def test_outside_date_max_not_before_initial():
    with pytest.raises(ValidationError, match="outside_date_max"):
        make_record(outside_date_max=date(2021, 5, 31))
    assert make_record(outside_date_max=date(2021, 12, 1)).outside_date_max == date(2021, 12, 1)


def test_extension_terms_needs_section():
    with pytest.raises(ValidationError, match="extension_terms_section"):
        make_record(extension_terms=PLACEHOLDER_QUOTE)


def test_maud_lawyer_label_not_allowed_in_deal_records():
    with pytest.raises(ValidationError, match="maud_lawyer"):
        make_record(effort_level=answer("capped", label_source="maud_lawyer"))


def test_defense_record_needs_evidence_and_share():
    defense = {"dataset": "defense", "defense_revenue_share": 0.40,
               "defense_evidence": "PLACEHOLDER 10-K sentence",
               "defense_evidence_accession": "0000000000-19-000009"}
    assert make_record(**defense).dataset == "defense"
    with pytest.raises(ValidationError, match="defense_evidence"):
        make_record(**{**defense, "defense_evidence": ""})
    with pytest.raises(ValidationError, match="0.25"):
        make_record(**{**defense, "defense_revenue_share": 0.24})
    # ambiguous_usg records may sit below 0.25 but never count in a finding.
    amb = make_record(**{**defense, "defense_revenue_share": 0.60, "ambiguous_usg": True})
    assert not amb.counts_in_finding


def test_comparison_record_needs_share_under_ten_percent():
    with pytest.raises(ValidationError, match="0.10"):
        make_record(defense_revenue_share=0.10)
    with pytest.raises(ValidationError, match="ambiguous_usg"):
        make_record(ambiguous_usg=True)


@pytest.mark.parametrize("source,status,counts", [
    ("human_blind", "answered", True),
    ("human_verified", "answered", True),
    ("agent_only", "answered", False),
])
def test_counts_in_finding(source, status, counts):
    r = make_record(buyer_pays_if_blocked=answer("no_buyer_fee", quote="", section="",
                                                 notes="none found", label_source=source))
    assert r.counts_in_finding is counts


def test_escalated_primary_field_does_not_count():
    r = make_record(buyer_pays_if_blocked={"status": "escalated", "label_source": "agent_only",
                                           "notes": "Partner could not settle the trigger."})
    assert not r.counts_in_finding


def test_flat_row_has_release_columns():
    row = make_record(buyer_pays_if_blocked=answer("yes"),
                      buyer_fee_usd=answer(Decimal(300_000_000))).to_flat_row()
    for col in ("buyer_pays_if_blocked", "buyer_pays_if_blocked_quote",
                "buyer_pays_if_blocked_section", "buyer_pays_if_blocked_label_source",
                "buyer_fee_usd", "buyer_fee_other_usd_quote", "deadline", "deadline_section"):
        assert col in row
    assert row["buyer_pays_if_blocked"] == "yes"
    assert row["buyer_fee_other_usd"] is None


# ---------------- The three kickoff trap cases (schema level only) ----------------
# Amounts verified in the MAUD text on 2026-12-29 (D8, D11). The full answer key
# with quotes is tests/fixtures/traps/maud_trap_gold.json, checked against the
# contract text in tests/test_traps.py. Everything else here is a placeholder.
# These tests check only what a schema can enforce: where each fee may go.

PERSPECTA_OTHER_FEE = Decimal(242_534_936)  # contract_110.txt, 8.4(j)
CUBIC_ORIGINAL_FEE = Decimal(113_635_760)  # contract_41.txt, Annex I as first signed
CUBIC_AMENDED_FEE = Decimal(169_479_619)  # contract_41.txt, Amendment No. 1, 1.3(b)


@pytest.fixture
def perspecta_trap() -> dict:
    """Trap 1: a buyer fee whose triggers are buyer breach and failure to close, not a block."""
    return base_record(
        target_name="Perspecta (trap 1)",
        buyer_pays_if_blocked=answer("buyer_fee_other_triggers_only", section="8.4(d)"),
        buyer_fee_other_usd=answer(PERSPECTA_OTHER_FEE, section="8.4(j)"),
    )


@pytest.fixture
def cubic_original() -> dict:
    """Trap 2, as first signed: an antitrust trigger that also needs the buyer to sign another deal."""
    return base_record(
        target_name="Cubic as first signed (trap 2)",
        buyer_pays_if_blocked=answer("conditional", section="7.02(c)"),
        buyer_fee_usd=answer(CUBIC_ORIGINAL_FEE, section="Annex I"),
    )


@pytest.fixture
def cubic_amended() -> dict:
    """Trap 3, after Amendment No. 1: the trigger covers investment screening, not antitrust (D18)."""
    return base_record(
        target_name="Cubic after Amendment No. 1 (trap 3)",
        buyer_pays_if_blocked=answer("buyer_fee_other_triggers_only", section="Amendment No. 1, 1.3(c)"),
        buyer_fee_other_usd=answer(CUBIC_AMENDED_FEE, section="Amendment No. 1, 1.3(b)"),
        amendments=["Amendment No. 1"],
        amendments_checked=True,
    )


def test_trap1_perspecta_valid_as_other_triggers_only(perspecta_trap):
    r = DealRecord(**perspecta_trap)
    assert r.buyer_pays_if_blocked.value is BuyerPaysIfBlocked.BUYER_FEE_OTHER_TRIGGERS_ONLY
    assert r.buyer_fee_usd is None
    assert r.buyer_fee_other_usd.value == PERSPECTA_OTHER_FEE


def test_trap1_perspecta_fee_cannot_sit_in_the_blocked_deal_column(perspecta_trap):
    perspecta_trap["buyer_fee_usd"] = answer(PERSPECTA_OTHER_FEE, section="8.4(e)")
    with pytest.raises(ValidationError, match="must be empty"):
        DealRecord(**perspecta_trap)


def test_trap1_perspecta_cannot_be_no_buyer_fee(perspecta_trap):
    perspecta_trap["buyer_pays_if_blocked"] = answer("no_buyer_fee")
    with pytest.raises(ValidationError, match="no_buyer_fee cannot"):
        DealRecord(**perspecta_trap)


def test_trap2_cubic_original_is_conditional(cubic_original):
    r = DealRecord(**cubic_original)
    assert r.buyer_pays_if_blocked.value is BuyerPaysIfBlocked.CONDITIONAL
    assert r.buyer_fee_usd.value == CUBIC_ORIGINAL_FEE
    assert r.counts_in_finding


def test_trap3_cubic_amended_fee_goes_in_the_other_triggers_column(cubic_amended):
    r = DealRecord(**cubic_amended)
    assert r.buyer_pays_if_blocked.value is BuyerPaysIfBlocked.BUYER_FEE_OTHER_TRIGGERS_ONLY
    assert r.buyer_fee_usd is None
    assert r.buyer_fee_other_usd.value == CUBIC_AMENDED_FEE
    assert r.amendments_checked


def test_trap3_cubic_amended_fee_cannot_sit_in_the_blocked_deal_column(cubic_amended):
    cubic_amended["buyer_fee_usd"] = answer(CUBIC_AMENDED_FEE, section="Amendment No. 1, 1.3(b)")
    with pytest.raises(ValidationError, match="must be empty"):
        DealRecord(**cubic_amended)


def test_labels_enum_values_match_d9():
    assert {s.value for s in LabelSource} == {"human_blind", "human_verified", "agent_only",
                                              "maud_lawyer"}
