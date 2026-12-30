"""Map each row of MAUD raw/main.csv to its contract text file (decision D8).

Why this exists: the "Filename (anon)" numbers in raw/main.csv do not match
the file numbers in contracts/. Joining on that number would give contracts
the wrong labels. So we join on text instead.

Method:
1. Take every text-span cell of a row (the clause text MAUD's annotators
   highlighted). Split it into pieces at "(Page N)" markers, blank lines and
   "<omitted>" markers. Keep pieces of at least MIN_PIECE_CHARS characters.
2. From each piece take the middle CHUNK_CHARS characters. The middle avoids
   section headings at piece edges, which are formatted differently in the
   CSV and the text files.
3. Look for each chunk, word for word after whitespace normalization only
   (no lowercasing, no punctuation changes), in every contract file.
   Byte-identical files are treated as one group.
4. The file (group) containing the most chunks wins. Confidence is "high"
   only if the evidence is strong and the company-name check passes
   (see `confidence`). Otherwise the row needs a documented override.
5. Company names from MAUD's "Filename" column are a second check only.

Run:
    uv run python -m suits_of_armor.maud.mapping --maud-dir PATH --out data/derived/maud_mapping.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from suits_of_armor.maud.data import (
    ANON_COL,
    EFFORT_LIMIT_COL,
    FILENAME_COL,
    MainRow,
    file_number,
    identical_file_groups,
    load_contracts,
    load_main_csv,
    normalize_ws,
)

MIN_PIECE_CHARS = 120
CHUNK_CHARS = 100

# Thresholds for "high" confidence. Chosen after looking at the full run:
# true matches have dozens of chunks; similar agreements from the same law
# firm template share many chunks, so we also require chunks that the winner
# has and the runner-up lacks.
MIN_CHUNKS_IN_MAPPED = 10
MIN_SHARE_IN_MAPPED = 0.5
MIN_MARGIN_OVER_RUNNER_UP = 5
MAX_RUNNER_UP_ONLY = 1

# Second route to a confident match, for agreements built on the same template
# (for example two bank deals by the same buyer within months). The text must
# still favor the winner, and the company name must appear on the winner's
# title page but not on the runner-up's.
TEMPLATE_MIN_MARGIN = 1
TEMPLATE_MAX_RUNNER_UP_ONLY = 3

# Rows the text method cannot settle, decided by hand with evidence.
# Keyed by MAUD's "Filename (anon)", which is unique per row.
OVERRIDES: dict[str, tuple[str | None, str]] = {
    "contract_148.pdf": (
        "contract_88.txt",
        "Magellan Health and Centene. contract_88.txt names CENTENE CORPORATION and "
        "MAGELLAN HEALTH, INC. on its title page, but the file is truncated (about "
        "16,300 words, ending at page 30 inside the representations), so most "
        "annotated spans, including the antitrust efforts section, are not in it. "
        "Text matching alone points at another Centene-era agreement; the title "
        "page settles it.",
    ),
    "contract_150.pdf": (
        None,
        "Welbilt and Ali Group. No file in contracts/ names Welbilt or Ali Group. "
        "The agreement text is missing from MAUD's data.zip, so this row cannot be "
        "mapped.",
    ),
}

# Decision D2.4: MAUD "Limitations on Antitrust Efforts-Answer" -> effort_level.
MAUD_TO_EFFORT_LEVEL: dict[str, str] = {
    '"Hell or high water" standard (no limitation & flat standard)': "whatever_it_takes",
    "No limitation + reasonable best efforts standard": "best_efforts_no_cap",
    "Material adverse effect (undefined)-based standard": "capped",
    "Specified Limitations": "capped",
    '"Materiality"-based standard': "capped",
    "Material Adverse Effect (defined term)-based standard": "capped",
    "Dollar-based standard": "capped",
    "Agreement expressly states there is no obligation to divest or take other actions": "no_duty_to_divest",
    "Reference to a schedule": "unclear",
}

_SPLIT = re.compile(r"\(Page \d+\)|\n\s*\n|<omitted>")

# Words too common in company names to identify a party.
_NAME_STOPWORDS = {
    "inc", "incorporated", "corp", "corporation", "company", "companies", "holdings",
    "holding", "group", "llc", "ltd", "limited", "the", "and", "amendment", "pdf",
    "investment", "investments", "partners", "management", "capital", "global",
    "international", "trust", "fund", "led", "buyout", "agreement", "merger",
}


def is_text_span_column(name: str) -> bool:
    low = name.lower()
    if name in (FILENAME_COL, ANON_COL):
        return False
    return "answer" not in low and "(y/n)" not in low


def row_chunks(header: list[str], row: MainRow) -> list[str]:
    """Distinct middle chunks from every long piece of every text-span cell."""
    chunks: set[str] = set()
    for col in header:
        if not is_text_span_column(col):
            continue
        for part in _SPLIT.split(row.cells.get(col, "")):
            piece = normalize_ws(part)
            if len(piece) >= MIN_PIECE_CHARS:
                mid = len(piece) // 2
                half = CHUNK_CHARS // 2
                chunks.add(piece[mid - half: mid + half])
    return sorted(chunks)


def name_tokens(filename: str) -> list[str]:
    words = re.sub(r"[^a-z]", " ", filename.lower()).split()
    kept = [w for w in words if len(w) >= 4 and w not in _NAME_STOPWORDS]
    return list(dict.fromkeys(kept))  # drop repeats, keep order


def tokens_found(filename: str, contract_text: str, head_chars: int = 20000) -> list[str]:
    """Name tokens from MAUD's "Filename" that appear near the top of the contract."""
    head = normalize_ws(contract_text[:head_chars]).lower()
    return [t for t in name_tokens(filename) if re.search(rf"\b{re.escape(t)}\b", head)]


def name_check(filename: str, contract_text: str, head_chars: int = 20000) -> str | None:
    """Return the first name token found near the top of the contract, or None."""
    found = tokens_found(filename, contract_text, head_chars)
    return found[0] if found else None


@dataclass
class MappingResult:
    row_id: int
    filename_anon: str
    maud_filename: str
    mapped_files: str            # ";"-joined; several only for byte-identical files
    method: str                  # text | override | none
    confidence: str              # high | high_name_separated | low | override | none
    chunks_total: int
    chunks_in_mapped: int
    chunks_unique_to_mapped: int
    runner_up: str
    chunks_in_runner_up: int
    margin_over_runner_up: int   # chunks in mapped but not in runner-up
    runner_up_only: int          # chunks in runner-up but not in mapped
    name_token_found: str
    runner_up_name_token_found: str
    text_winner: str             # what text matching alone chose
    anon_number_equals_file_number: bool
    maud_effort_label: str
    effort_level: str
    note: str


def confidence(chunks_total: int, in_mapped: int, margin: int, runner_only: int,
               name_ok: bool, name_separates: bool) -> str:
    """Grade a text match.

    "high": the text alone clearly separates the winner, and the name check passes.
    "high_name_separated": the text favors the winner but a same-template
    runner-up is close; at least one name token is on the winner's title page
    and not on the runner-up's (the shared buyer's name does not count).
    "low": neither holds. A low row must get a documented override.
    """
    enough = in_mapped >= MIN_CHUNKS_IN_MAPPED and in_mapped >= MIN_SHARE_IN_MAPPED * chunks_total
    if (enough and margin >= MIN_MARGIN_OVER_RUNNER_UP
            and runner_only <= MAX_RUNNER_UP_ONLY and name_ok):
        return "high"
    if (enough and margin >= TEMPLATE_MIN_MARGIN
            and runner_only <= TEMPLATE_MAX_RUNNER_UP_ONLY
            and name_ok and name_separates):
        return "high_name_separated"
    return "low"


def map_rows(maud_dir: Path | str, progress: bool = False) -> list[MappingResult]:
    header, rows = load_main_csv(maud_dir)
    raw = load_contracts(maud_dir)
    norm = {name: normalize_ws(text) for name, text in raw.items()}

    # Byte-identical files count as one candidate, named by their sorted members.
    group_of: dict[str, str] = {name: name for name in norm}
    for group in identical_file_groups(raw):
        key = ";".join(group)
        for name in group:
            group_of[name] = key
    candidates: dict[str, str] = {}
    for name, key in group_of.items():
        candidates.setdefault(key, norm[name])

    results = []
    for row in rows:
        chunks = row_chunks(header, row)
        hits: dict[str, set[int]] = {}
        unique: Counter[str] = Counter()
        for ci, chunk in enumerate(chunks):
            found = [key for key, text in candidates.items() if chunk in text]
            for key in found:
                hits.setdefault(key, set()).add(ci)
            if len(found) == 1:
                unique[found[0]] += 1
        ranked = sorted(hits, key=lambda k: (-len(hits[k]), k))
        text_winner = ranked[0] if ranked else ""

        label = row.cells.get(EFFORT_LIMIT_COL, "")
        override = OVERRIDES.get(row.anon)
        if override is not None:
            mapped = override[0] or ""
            method = "override" if mapped else "none"
            note = override[1]
        else:
            mapped = text_winner
            method = "text"
            note = ""

        mapped_set = hits.get(mapped, set())
        # The strongest candidate other than the one we mapped to.
        runner_name = next((k for k in ranked if k != mapped), "")
        runner_set = hits.get(runner_name, set())
        first_file = mapped.split(";")[0] if mapped else ""
        token = name_check(row.filename, raw[first_file]) if first_file else None
        runner_first = runner_name.split(";")[0] if runner_name else ""
        runner_tokens = tokens_found(row.filename, raw[runner_first]) if runner_first else []
        winner_tokens = tokens_found(row.filename, raw[first_file]) if first_file else []
        separating = [t for t in winner_tokens if t not in runner_tokens]
        runner_token = ",".join(runner_tokens)

        if method == "text":
            conf = confidence(len(chunks), len(mapped_set), len(mapped_set - runner_set),
                              len(runner_set - mapped_set), token is not None,
                              name_separates=bool(separating))
        else:
            conf = method  # override | none

        results.append(MappingResult(
            row_id=row.row_id,
            filename_anon=row.anon,
            maud_filename=row.filename.replace("\n", " ").strip(),
            mapped_files=mapped,
            method=method,
            confidence=conf,
            chunks_total=len(chunks),
            chunks_in_mapped=len(mapped_set),
            chunks_unique_to_mapped=unique.get(mapped, 0),
            runner_up=runner_name,
            chunks_in_runner_up=len(runner_set),
            margin_over_runner_up=len(mapped_set - runner_set),
            runner_up_only=len(runner_set - mapped_set),
            name_token_found=token or "",
            runner_up_name_token_found=runner_token,
            text_winner=text_winner,
            anon_number_equals_file_number=(
                bool(first_file) and file_number(row.anon) == file_number(first_file)
            ),
            maud_effort_label=label,
            effort_level=MAUD_TO_EFFORT_LEVEL.get(label, ""),
            note=note,
        ))
        if progress:
            print(f"row {row.row_id}: {row.anon} -> {mapped or '(none)'} [{conf}]", file=sys.stderr)
    return results


def write_mapping_csv(results: list[MappingResult], out: Path | str) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in fields(MappingResult)]
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=names, lineterminator="\n")
        w.writeheader()
        for r in results:
            w.writerow(asdict(r))


def read_mapping_csv(path: Path | str) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--maud-dir", required=True, help="folder holding raw/ and contracts/")
    ap.add_argument("--out", default="data/derived/maud_mapping.csv")
    ap.add_argument("--progress", action="store_true")
    args = ap.parse_args(argv)
    results = map_rows(args.maud_dir, progress=args.progress)
    write_mapping_csv(results, args.out)
    low = [r for r in results if r.confidence == "low"]
    print(f"{len(results)} rows written to {args.out}; {len(low)} low-confidence rows")
    for r in low:
        print(f"  LOW row {r.row_id} {r.filename_anon} -> {r.mapped_files}")
    return 1 if low else 0


if __name__ == "__main__":
    raise SystemExit(main())
