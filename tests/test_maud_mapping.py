"""Tests for the MAUD row-to-file mapping (decision D8).

Two kinds of tests:
- Synthetic tests always run. They build a tiny fake MAUD folder.
- Real-data tests run only when MAUD_DATA_DIR points at the extracted MAUD
  `data` folder (the one holding raw/ and contracts/). They check the committed
  mapping file data/derived/maud_mapping.csv against the real files.
  Set MAUD_FULL_REMAP=1 as well to rerun the full mapping (about 2 minutes).
"""

from __future__ import annotations

import csv
import os
import random
import statistics
from collections import Counter
from pathlib import Path

import pytest

from suits_of_armor.maud import data as md
from suits_of_armor.maud import mapping as mm

REPO = Path(__file__).resolve().parents[1]
MAPPING_CSV = REPO / "data" / "derived" / "maud_mapping.csv"
MAUD_DIR = os.environ.get("MAUD_DATA_DIR")
needs_maud = pytest.mark.skipif(not MAUD_DIR, reason="set MAUD_DATA_DIR to run real-data tests")


# ---------- synthetic tests ----------

def test_normalize_ws_only_touches_whitespace():
    assert md.normalize_ws("  A\n\n b\t“C”  ") == "A b “C”"


def test_file_number():
    assert md.file_number("contract_79.pdf") == 79
    assert md.file_number("contract_41.txt") == 41
    assert md.file_number("other.txt") is None


def test_row_chunks_split_on_markers_and_drop_short_pieces():
    long_a = "alpha " * 30
    long_b = "beta " * 30
    cell = f"{long_a}(Page 12)\n\nshort piece<omitted>{long_b}"
    row = md.MainRow(0, "X", "contract_1.pdf", {"Some Clause": cell, "Some Clause-Answer": long_a})
    chunks = mm.row_chunks(["Some Clause", "Some Clause-Answer"], row)
    assert len(chunks) == 2  # the answer column and the short piece are ignored
    assert all(len(c) == mm.CHUNK_CHARS for c in chunks)


def _sentences(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)
    words = ["merger", "parent", "company", "closing", "efforts", "antitrust", "fee",
             "termination", "law", "order", "consent", "approval", "outside", "date"]
    return [" ".join(rng.choice(words) for _ in range(30)) + f" clause {seed}-{i}." for i in range(n)]


def _fake_maud(tmp_path: Path) -> Path:
    root = tmp_path / "maud"
    (root / "raw").mkdir(parents=True)
    (root / "contracts").mkdir()
    texts = {
        "contract_1.txt": "AGREEMENT among ALPHA CORP and BRAVO INC. " + " ".join(_sentences(1, 15)),
        "contract_2.txt": "AGREEMENT among CHARLIE CORP and DELTA INC. " + " ".join(_sentences(2, 15)),
    }
    texts["contract_3.txt"] = texts["contract_2.txt"]  # byte-identical copy, like MAUD's 148/149
    for name, text in texts.items():
        (root / "contracts" / name).write_text(text, encoding="utf-8")
    header = ["Filename", "Filename (anon)", "Efforts Clause", md.EFFORT_LIMIT_COL]
    rows = [
        # The anon numbers deliberately do not match the file numbers.
        ["Bravo Inc._Alpha Corp.pdf", "contract_9.pdf", "\n\n".join(_sentences(1, 15)[:12]),
         "Dollar-based standard"],
        ["Delta Inc._Charlie Corp.pdf", "contract_1.pdf", "\n\n".join(_sentences(2, 15)[:12]),
         "Reference to a schedule"],
    ]
    with open(root / "raw" / "main.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([header] + rows)
    return root


def test_map_rows_on_fake_maud(tmp_path):
    results = mm.map_rows(_fake_maud(tmp_path))
    assert [r.mapped_files for r in results] == ["contract_1.txt", "contract_2.txt;contract_3.txt"]
    assert [r.confidence for r in results] == ["high", "high"]
    assert not any(r.anon_number_equals_file_number for r in results)
    assert [r.effort_level for r in results] == ["capped", "unclear"]


def test_identical_file_groups():
    assert md.identical_file_groups({"a": "x", "b": "x", "c": "y"}) == [["a", "b"]]


def test_effort_map_covers_nine_labels_with_allowed_values():
    allowed = {"whatever_it_takes", "best_efforts_no_cap", "capped", "no_duty_to_divest", "unclear"}
    assert len(mm.MAUD_TO_EFFORT_LEVEL) == 9
    assert set(mm.MAUD_TO_EFFORT_LEVEL.values()) == allowed


def test_confidence_rules():
    assert mm.confidence(40, 38, 20, 0, True, False) == "high"
    assert mm.confidence(40, 38, 20, 0, False, False) == "low"        # name check fails
    assert mm.confidence(40, 38, 3, 0, True, False) == "low"          # same-template runner-up
    assert mm.confidence(40, 38, 3, 0, True, True) == "high_name_separated"
    assert mm.confidence(40, 5, 5, 0, True, True) == "low"            # too little evidence


# ---------- real-data tests ----------

@pytest.fixture(scope="module")
def mapping():
    assert MAPPING_CSV.exists(), "run suits_of_armor.maud.mapping to create the mapping file"
    return mm.read_mapping_csv(MAPPING_CSV)


@pytest.fixture(scope="module")
def maud():
    header, rows = md.load_main_csv(MAUD_DIR)
    return header, rows, md.load_contracts(MAUD_DIR)


def _row(mapping, word):
    found = [r for r in mapping if word.lower() in r["maud_filename"].lower()]
    assert len(found) >= 1, word
    return found


@needs_maud
def test_counts_153_rows_152_files(maud, mapping):
    _, rows, contracts = maud
    assert len(rows) == 153
    assert len(contracts) == 152
    assert [r["filename_anon"] for r in mapping] == [row.anon for row in rows]


@needs_maud
def test_anon_numbers_never_match_file_numbers(mapping):
    # The kickoff reported 0 of 153 matched. Confirmed for every row with a file.
    assert not any(r["anon_number_equals_file_number"] == "True" for r in mapping)


@needs_maud
def test_every_row_is_confident_or_documented(mapping):
    for r in mapping:
        if r["filename_anon"] in mm.OVERRIDES:
            assert r["method"] in ("override", "none") and r["note"]
        else:
            assert r["confidence"] in ("high", "high_name_separated"), r


@needs_maud
def test_mapping_covers_all_files_with_two_documented_exceptions(maud, mapping):
    _, _, contracts = maud
    uses = Counter(f for r in mapping for f in r["mapped_files"].split(";") if f)
    assert set(uses) == set(contracts)  # every one of the 152 files is used
    # Exception 1: Soliton/AbbVie was annotated twice (two rows, one file).
    assert {f for f, n in uses.items() if n > 1} == {"contract_127.txt"}
    soliton = [r for r in mapping if r["mapped_files"] == "contract_127.txt"]
    assert [r["row_id"] for r in soliton] == ["40", "41"]
    assert all("soliton" in r["maud_filename"].lower() for r in soliton)
    # Exception 2: Welbilt/Ali Group has a row but no file.
    unmapped = [r for r in mapping if not r["mapped_files"]]
    assert len(unmapped) == 1 and "welbilt" in unmapped[0]["maud_filename"].lower()


@needs_maud
def test_duplicate_files_148_149_are_one_agreement(maud, mapping):
    _, _, contracts = maud
    assert md.identical_file_groups(contracts) == [["contract_148.txt", "contract_149.txt"]]
    rows = [r for r in mapping if "contract_148.txt" in r["mapped_files"]]
    assert len(rows) == 1
    assert rows[0]["mapped_files"] == "contract_148.txt;contract_149.txt"
    assert "weingarten" in rows[0]["maud_filename"].lower()


@needs_maud
def test_no_row_maps_to_more_than_one_distinct_agreement(maud, mapping):
    _, _, contracts = maud
    for r in mapping:
        files = [f for f in r["mapped_files"].split(";") if f]
        assert len({md.sha256_text(contracts[f]) for f in files}) <= 1


@needs_maud
def test_cubic_and_perspecta_identities(maud, mapping):
    _, _, contracts = maud
    (cubic,) = _row(mapping, "Cubic")
    assert cubic["filename_anon"] == "contract_79.pdf"
    assert cubic["mapped_files"] == "contract_41.txt"
    assert "CUBIC CORPORATION" in md.normalize_ws(contracts["contract_41.txt"][:2000])
    (perspecta,) = _row(mapping, "Perspecta")
    assert perspecta["mapped_files"] == "contract_110.txt"
    assert "PERSPECTA INC." in md.normalize_ws(contracts["contract_110.txt"][:2000])


@needs_maud
def test_magellan_override_file_is_truncated_but_named(maud, mapping):
    _, _, contracts = maud
    (magellan,) = _row(mapping, "Magellan")
    assert magellan["mapped_files"] == "contract_88.txt" and magellan["method"] == "override"
    head = md.normalize_ws(contracts["contract_88.txt"][:2000])
    assert "CENTENE CORPORATION" in head and "MAGELLAN HEALTH, INC." in head
    assert len(contracts["contract_88.txt"].split()) < 20000


@needs_maud
def test_welbilt_has_no_contract_file(maud):
    _, _, contracts = maud
    assert not any("welbilt" in t.lower() for t in contracts.values())


@needs_maud
def test_effort_label_counts_match_kickoff(mapping):
    counts = Counter(r["maud_effort_label"] for r in mapping)
    assert counts == {
        '"Hell or high water" standard (no limitation & flat standard)': 9,
        "No limitation + reasonable best efforts standard": 37,
        "Material adverse effect (undefined)-based standard": 28,
        "Specified Limitations": 21,
        '"Materiality"-based standard': 15,
        "Material Adverse Effect (defined term)-based standard": 12,
        "Dollar-based standard": 7,
        "Agreement expressly states there is no obligation to divest or take other actions": 19,
        "Reference to a schedule": 5,
    }
    assert all(r["effort_level"] for r in mapping)


@needs_maud
def test_committed_mapping_still_holds_on_the_files(maud, mapping):
    """Fast check: each text-mapped row's chunks really are in its file."""
    header, rows, contracts = maud
    for r, row in zip(mapping, rows, strict=True):
        if r["method"] != "text":
            continue
        text = md.normalize_ws(contracts[r["mapped_files"].split(";")[0]])
        chunks = mm.row_chunks(header, row)
        found = sum(c in text for c in chunks)
        assert found == int(r["chunks_in_mapped"]) >= mm.MIN_CHUNKS_IN_MAPPED, r["row_id"]


@needs_maud
def test_median_contract_length(maud):
    _, _, contracts = maud
    words = [len(t.split()) for t in contracts.values()]
    assert statistics.median(words) == 52093  # kickoff: "about 52,000 words"


@pytest.mark.skipif(not (MAUD_DIR and os.environ.get("MAUD_FULL_REMAP")),
                    reason="set MAUD_DATA_DIR and MAUD_FULL_REMAP=1 for the slow full remap")
def test_full_remap_matches_committed_file(mapping, tmp_path):
    out = tmp_path / "remap.csv"
    mm.write_mapping_csv(mm.map_rows(MAUD_DIR), out)
    assert mm.read_mapping_csv(out) == mapping
