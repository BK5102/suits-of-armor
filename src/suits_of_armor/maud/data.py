"""Load MAUD files: raw/main.csv and the contract text files.

MAUD (Wang et al., arXiv 2301.00876, CC BY 4.0) is downloaded by hand into a
gitignored folder. Every function takes that folder as a parameter, so no
path is hard-coded and tests can point at small synthetic folders.

The MAUD folder is untrusted data: it is only read, never executed.
"""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

# Some MAUD cells hold whole contract sections, far above csv's default limit.
csv.field_size_limit(2**31 - 1)

MAIN_CSV = Path("raw") / "main.csv"
CONTRACTS = Path("contracts")

FILENAME_COL = "Filename"
ANON_COL = "Filename (anon)"
EFFORT_LIMIT_COL = "Limitations on Antitrust Efforts-Answer"

_WS = re.compile(r"\s+")


def normalize_ws(text: str) -> str:
    """Collapse every run of whitespace to one space and trim the ends.

    This is the only normalization used for matching. Case, punctuation and
    quote characters are kept, so a match is word for word.
    """
    return _WS.sub(" ", text).strip()


@dataclass(frozen=True)
class MainRow:
    row_id: int          # 0-based position in raw/main.csv, header excluded
    filename: str        # MAUD's "Filename" column (company names)
    anon: str            # MAUD's "Filename (anon)" column, e.g. contract_79.pdf
    cells: dict[str, str]


def load_main_csv(maud_dir: Path | str) -> tuple[list[str], list[MainRow]]:
    path = Path(maud_dir) / MAIN_CSV
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = []
        for i, values in enumerate(reader):
            cells = dict(zip(header, values, strict=True))
            rows.append(MainRow(i, cells[FILENAME_COL], cells[ANON_COL], cells))
    return header, rows


def load_contracts(maud_dir: Path | str) -> dict[str, str]:
    """Return {file name: raw text} for every .txt file in contracts/."""
    folder = Path(maud_dir) / CONTRACTS
    return {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted(folder.glob("*.txt"))
    }


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def identical_file_groups(contracts: dict[str, str]) -> list[list[str]]:
    """Groups of two or more files whose text is exactly the same."""
    by_hash: dict[str, list[str]] = {}
    for name, text in contracts.items():
        by_hash.setdefault(sha256_text(text), []).append(name)
    return sorted(sorted(g) for g in by_hash.values() if len(g) > 1)


def file_number(name: str) -> int | None:
    """contract_79.pdf -> 79, contract_41.txt -> 41."""
    m = re.fullmatch(r"contract_(\d+)\.(?:pdf|txt)", name.strip())
    return int(m.group(1)) if m else None
