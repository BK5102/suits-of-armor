"""The kickoff's trap cases, checked against the real MAUD text (decisions D11, D18).

The answer key is tests/fixtures/traps/maud_trap_gold.json. It plays the role a
teacher's marked answer sheet plays: each expected answer comes with the exact
sentences that justify it, so anyone can check the key itself, not just trust it.

Two kinds of tests:
- Always run: the key is well formed, every quote is long enough to prove
  something, and every expected answer is a valid record under the schema.
- Need MAUD_DATA_DIR: every quote really appears in the contract, in the part
  the key says (main agreement or amendment). These are the tests that "find
  the traps": if the key or the text were misread, they fail.

Milestone 5 will reuse this key to score the extraction agents.
"""

from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_schemas import answer, base_record

from suits_of_armor.paralegal.sections import split_sections
from suits_of_armor.paralegal.text import load_text
from suits_of_armor.quotes import MIN_QUOTE_CHARS, find_quote, normalize
from suits_of_armor.schemas import BuyerPaysIfBlocked, DealRecord

GOLD_PATH = Path(__file__).parent / "fixtures" / "traps" / "maud_trap_gold.json"
GOLD = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
CASES = {c["id"]: c for c in GOLD["cases"]}

MAUD = os.environ.get("MAUD_DATA_DIR")
needs_maud = pytest.mark.skipif(not MAUD, reason="set MAUD_DATA_DIR to check quotes against MAUD text")

MAX_QUOTE_WORDS = 40  # CLAUDE.md rule 10: publish short quotes, not contract text


def _contract(case: dict) -> str:
    return load_text(Path(MAUD) / "contracts" / case["maud_file"])


def _record_from_expected(case: dict) -> DealRecord:
    """Turn a case's expected answer into a schema record. Fields the traps do not test are placeholders."""
    exp = case["expected"]
    ev = case["evidence"]
    data = base_record(
        target_name=f"{case['id']} (trap answer key)",
        buyer_pays_if_blocked=answer(exp["buyer_pays_if_blocked"], quote=ev[0]["quote"],
                                     section=ev[0]["section"]),
        amendments=["Amendment No. 1"] if case["version"] == "amended" else [],
        amendments_checked=True,
    )
    if exp["buyer_fee_usd"] is not None:
        data["buyer_fee_usd"] = answer(Decimal(exp["buyer_fee_usd"]), quote=ev[0]["quote"],
                                       section=ev[0]["section"])
    if exp["buyer_fee_other_usd"] is not None:
        data["buyer_fee_other_usd"] = answer(Decimal(exp["buyer_fee_other_usd"]), quote=ev[0]["quote"],
                                             section=ev[0]["section"])
    if "outside_date_initial" in exp:
        data["deadline"] = answer(date.fromisoformat(exp["outside_date_initial"]))
    if "outside_date_max" in exp:
        data["outside_date_max"] = date.fromisoformat(exp["outside_date_max"])
    return DealRecord(**data)


# ---------------- Always run ----------------

def test_answer_key_has_the_three_cases():
    assert set(CASES) == {"perspecta", "cubic_original", "cubic_amended"}


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_every_quote_is_long_enough_and_short_enough(case_id):
    for ev in CASES[case_id]["evidence"]:
        n = normalize(ev["quote"]).text
        assert len(n) >= MIN_QUOTE_CHARS, ev["quote"]
        assert len(n.split()) <= MAX_QUOTE_WORDS, ev["quote"]
        assert ev["part"] in {"main", "definitions", "amendment"}


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_expected_answer_is_a_valid_record(case_id):
    r = _record_from_expected(CASES[case_id])
    assert r.buyer_pays_if_blocked.value == CASES[case_id]["expected"]["buyer_pays_if_blocked"]


def test_cubic_amended_fee_is_in_the_other_triggers_column():
    r = _record_from_expected(CASES["cubic_amended"])
    assert r.buyer_pays_if_blocked.value is BuyerPaysIfBlocked.BUYER_FEE_OTHER_TRIGGERS_ONLY
    assert r.buyer_fee_usd is None
    assert r.buyer_fee_other_usd.value == Decimal(169_479_619)
    # It is not a blocked-deal fee, so it adds 0 (not 1) to the primary test.
    assert r.buyer_pays_if_blocked.value not in {"yes", "conditional"}


def test_cubic_amended_supersedes_the_original():
    assert CASES["cubic_amended"]["supersedes"] == "cubic_original"
    assert CASES["cubic_original"]["expected"]["buyer_pays_if_blocked"] == "conditional"
    assert CASES["cubic_amended"]["expected"]["buyer_pays_if_blocked"] == "buyer_fee_other_triggers_only"


# ---------------- Need the MAUD text ----------------

@needs_maud
@pytest.mark.parametrize("case_id", sorted(CASES))
def test_every_quote_appears_in_the_contract_in_the_stated_part(case_id):
    case = CASES[case_id]
    text = _contract(case)
    doc = split_sections(text)
    for ev in case["evidence"]:
        result = find_quote(ev["quote"], text)
        assert result.found, f"{case_id}: quote not found: {ev['quote']}"
        parts = {doc.part_at(start).split(":")[0] for start, _ in result.spans}
        assert ev["part"] in parts, f"{case_id}: quote found in {parts}, key says {ev['part']}"


@needs_maud
def test_trap_cubic_original_trigger_is_antitrust_plus_an_extra_event():
    """Trap 2, on the agreement as first signed: section 7.02(c) carries the
    Antitrust Failure trigger, and its definition needs the buyer to sign
    another deal. So the original reads `conditional`."""
    case = CASES["cubic_original"]
    text = _contract(case)
    doc = split_sections(text)
    start, end = doc.find("7.02(c)")
    section_text = text[start:end]
    assert find_quote("If this Agreement is validly terminated (i) and there exists an Antitrust Failure",
                      section_text).found
    assert find_quote("enters into a definitive agreement to effect the matter set forth on Section 5.06(c)",
                      section_text).found


@needs_maud
def test_trap_cubic_amendment_replaces_the_antitrust_trigger():
    """Trap 3: Amendment No. 1 swaps the antitrust trigger for one tied to
    investment screening laws and raises the fee. An extractor that reads only
    the original agreement gets `conditional` and $113,635,760, both wrong."""
    case = CASES["cubic_amended"]
    text = _contract(case)
    doc = split_sections(text)
    assert doc.amendments, "the amendment block was not found"
    amendment = "".join(text[b.start:b.end] for b in doc.amendments)
    assert find_quote('replacing "and there exists an Antitrust Failure" with '
                      '"and there exists a Regulatory Failure"', amendment).found
    assert find_quote('"Select Regulatory Laws" means the Investment Screening Laws', amendment).found
    assert find_quote('"$113,635,760" with "$169,479,619"', amendment).found
    # The amended trigger never mentions antitrust laws.
    start = amendment.find("Regulatory Failure")
    restated = normalize(amendment[start:start + 3000]).text
    assert "Antitrust Laws" not in restated
