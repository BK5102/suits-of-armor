"""The candidate log: data/candidates/candidates_log.csv (decision D4.1).

Every candidate deal is logged, kept or rejected, with the evidence for each
D3 rule. The file is append-only:
- rows are never edited or deleted, so rejected candidates stay visible;
- a later decision about the same candidate is a new row, and the newest row
  for a candidate is its current state;
- an exact repeat of the latest row for a candidate is not written again
  (two searches finding the same deal do not create two candidates).

A candidate is identified by (target CIK, signing date). One target can sign
two separate agreements (Aerojet Rocketdyne in 2020 and 2022, D3 rule 7),
so the target alone is not enough.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from datetime import date, datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from suits_of_armor import config

LOG_PATH = config.CANDIDATES_DIR / "candidates_log.csv"


class RuleResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"  # not checked yet
    AMBIGUOUS_USG = "ambiguous_usg"  # rule 5 only: "U.S. government" revenue with no defense split (D3)


class Status(str, Enum):
    PENDING = "pending"
    KEPT = "kept"
    REJECTED = "rejected"


RULE_FIELDS = (
    "rule1_public_us_target",
    "rule2_whole_company",
    "rule3_signing_date",
    "rule4_deal_value",
    "rule5_defense_revenue",
    "rule6_not_spac",
    "rule7_one_record_per_agreement",
)


class CandidateRow(BaseModel):
    model_config = ConfigDict(use_enum_values=True, frozen=True)

    target_name: str
    target_cik: str
    signing_date: date
    buyer_name: str = ""
    buyer_cik: str = ""
    accession_number: str = ""  # filing that holds the agreement, once located
    source_form: str = ""  # 8-K, DEFM14A, SC TO-T, ...
    exhibit_number: str = ""  # EX-2.1, ...
    deal_value_usd: float | None = None
    defense_revenue_share: float | None = None  # 0.0 to 1.0, from the last 10-K before signing
    rule1_public_us_target: RuleResult = RuleResult.UNKNOWN
    rule2_whole_company: RuleResult = RuleResult.UNKNOWN
    rule3_signing_date: RuleResult = RuleResult.UNKNOWN
    rule4_deal_value: RuleResult = RuleResult.UNKNOWN
    rule5_defense_revenue: RuleResult = RuleResult.UNKNOWN
    rule6_not_spac: RuleResult = RuleResult.UNKNOWN
    rule7_one_record_per_agreement: RuleResult = RuleResult.UNKNOWN
    evidence: str = ""  # e.g. the 10-K sentence and its accession number for rule 5
    rejection_reason: str = ""
    status: Status = Status.PENDING
    found_by: str = ""  # which search found it, e.g. "fts_sic", "fts_10k", "hand_list"
    logged_at: datetime | None = None

    @field_validator("target_cik", "buyer_cik")
    @classmethod
    def _pad(cls, v: str) -> str:
        v = v.strip()
        return v.zfill(10) if v.isdigit() else v

    @model_validator(mode="after")
    def _consistent(self) -> "CandidateRow":
        for name in RULE_FIELDS:
            if name != "rule5_defense_revenue" and getattr(self, name) == RuleResult.AMBIGUOUS_USG.value:
                raise ValueError(f"{name}: ambiguous_usg is allowed only for rule 5")
        if self.status == Status.REJECTED.value and not self.rejection_reason.strip():
            raise ValueError("a rejected candidate needs a rejection_reason")
        if self.status == Status.KEPT.value:
            failing = [n for n in RULE_FIELDS if getattr(self, n) != RuleResult.PASS.value]
            if failing:
                raise ValueError(f"a kept candidate must pass every rule; not passed: {failing}")
        return self

    @property
    def key(self) -> tuple[str, date]:
        return (self.target_cik, self.signing_date)

    def content(self) -> dict:
        """Every field except the timestamp, for detecting exact repeats."""
        return self.model_dump(exclude={"logged_at"})


COLUMNS = list(CandidateRow.model_fields)


class CandidateLog:
    def __init__(self, path: Path | str = LOG_PATH):
        self.path = Path(path)

    def read(self) -> list[CandidateRow]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames != COLUMNS:
                raise ValueError(f"{self.path}: columns {reader.fieldnames} do not match {COLUMNS}")
            rows = []
            for raw in reader:
                clean = {k: (v if v != "" else None) for k, v in raw.items()}
                for k in ("target_name", "target_cik", "buyer_name", "buyer_cik", "accession_number",
                          "source_form", "exhibit_number", "evidence", "rejection_reason", "found_by"):
                    if clean.get(k) is None:
                        clean[k] = ""
                rows.append(CandidateRow.model_validate(clean))
            return rows

    def latest(self) -> dict[tuple[str, date], CandidateRow]:
        """The current state of each candidate: its newest row."""
        current: dict[tuple[str, date], CandidateRow] = {}
        for row in self.read():
            current[row.key] = row
        return current

    def append(self, row: CandidateRow, *, now: datetime | None = None) -> bool:
        """Add a row. Returns False if it exactly repeats the candidate's latest row."""
        previous = self.latest().get(row.key)
        if previous is not None and previous.content() == row.content():
            return False
        stamped = row.model_copy(update={"logged_at": now or datetime.now(timezone.utc).replace(tzinfo=None)})
        new_file = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            if new_file:
                writer.writeheader()
            data = stamped.model_dump(mode="json")
            writer.writerow({k: ("" if data[k] is None else data[k]) for k in COLUMNS})
        return True

    def conflicts(self) -> list[tuple[tuple[str, date], list[str]]]:
        """Candidates logged with more than one agreement accession number.

        Not always an error (an amendment may be logged later), but each one
        must be looked at, because it can mean the same deal was logged twice
        from different filings.
        """
        seen: dict[tuple[str, date], set[str]] = {}
        for row in self.read():
            if row.accession_number:
                seen.setdefault(row.key, set()).add(row.accession_number)
        return [(k, sorted(v)) for k, v in seen.items() if len(v) > 1]


def summarize(rows: Iterable[CandidateRow]) -> dict[str, int]:
    counts: dict[str, int] = {s.value: 0 for s in Status}
    for row in rows:
        counts[str(row.status)] += 1
    return counts
