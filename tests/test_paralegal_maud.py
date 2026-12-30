"""Spot checks on real MAUD files. Skipped unless MAUD_DATA_DIR is set.

MAUD_DATA_DIR is the folder that contains contracts/ (for example
data/external/maud/data). No contract text is stored in the repo; these tests
read the local copy and check where things are, quoting nothing back.
"""

import os
from pathlib import Path

import pytest

from suits_of_armor.paralegal.coverage import measure
from suits_of_armor.paralegal.packet import build_packet
from suits_of_armor.paralegal.sections import split_sections
from suits_of_armor.paralegal.text import load_text

MAUD = os.environ.get("MAUD_DATA_DIR")
pytestmark = pytest.mark.skipif(not MAUD, reason="MAUD_DATA_DIR not set")


def _contract(n: int) -> str:
    return load_text(Path(MAUD) / "contracts" / f"contract_{n}.txt")


def test_cubic_packet_has_trigger_definition_and_amendment():
    text = _contract(41)
    doc = split_sections(text)
    p = build_packet(text, "contract_41", doc)
    start, end = doc.find("7.02(c)")
    assert text[start:end].startswith("(c)")
    assert "Parent Termination Fee" in text[start:end][:80]
    # 7.02(c) sits inside a packet item.
    assert any(i.start <= start and end <= i.end for i in p.items if i.kind in ("fee", "termination"))
    terms = {d.term: d for d in p.definitions}
    assert "Antitrust Failure" in terms and terms["Antitrust Failure"].section == "7.02"
    # The amendment is in the packet, and so is the term it introduces.
    assert p.has_amendment and "amendment" in p.kinds()
    amend = next(i for i in p.items if i.kind == "amendment")
    assert "169,479,619" in amend.text  # amended fee, kickoff trap 3
    assert "Regulatory Failure" in terms and terms["Regulatory Failure"].section is None


def test_perspecta_packet_has_fee_paragraphs():
    text = _contract(110)
    doc = split_sections(text)
    p = build_packet(text, "contract_110", doc)
    for ref in ("8.4(d)", "8.4(e)"):
        start, end = doc.find(ref)
        assert any(i.start <= start and end <= i.end for i in p.items if i.kind == "fee"), ref
    fee_def = next(d for d in p.definitions if d.term == "Parent Termination Fee")
    assert "$242,534,936" in fee_def.text  # kickoff trap 1


def test_coverage_on_all_maud_contracts():
    r = measure(Path(MAUD) / "contracts")
    assert r["files"] == 152
    # Measured 2026-12-29. Known misses: contract_53 (section numbers lost in
    # conversion; article fallback), contract_88 (file stops mid-way),
    # contract_30 (its fee is called only "the Fee").
    assert r["found"]["sections"] >= 151
    assert r["found"]["efforts"] >= 151
    assert r["found"]["termination"] >= 150
    assert r["found"]["fee"] >= 149
    assert r["found"]["definitions"] >= 151
