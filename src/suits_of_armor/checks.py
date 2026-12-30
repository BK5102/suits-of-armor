"""Loud checks (PLAN.md, Architecture). Each failure stops the run.

Every check raises a specific subclass of CheckError. ``run_all`` runs every
check on every record, collects all failures, and raises one CheckFailures
error listing them, so a run can never pass silently and the reader sees
every problem at once instead of one per rerun.

Checks:
- missing quote               MissingQuoteError
- quote too short             QuoteTooShortCheckError
- quote not in source         QuoteNotInSourceError
- unmapped MAUD contract      UnmappedMaudContractError
- duplicate deal              DuplicateDealError
- fee above 20% of deal value FeeTooLargeError
- amendment found, not read   AmendmentNotReadError
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal

from suits_of_armor import quotes as q
from suits_of_armor.schemas import ABSENCE_VALUES, DealRecord, FieldStatus

# Fee sanity cap (PLAN.md). Real fees can exceed it: Dale Collins's 2026 class
# notes (page 39) list a 39.8% antitrust reverse termination fee in Monsanto's
# acquisition of Delta and Pine Land. So the cap is a prompt to look, not a
# rule of law. A fee above it fails unless the run lists that accession number
# in ``fee_cap_exceptions`` with a written reason.
FEE_CAP_SHARE = Decimal("0.20")


class CheckError(Exception):
    """Base class for every loud check failure."""


class MissingQuoteError(CheckError):
    pass


class QuoteTooShortCheckError(CheckError):
    pass


class QuoteNotInSourceError(CheckError):
    pass


class UnmappedMaudContractError(CheckError):
    pass


class DuplicateDealError(CheckError):
    pass


class FeeTooLargeError(CheckError):
    pass


class AmendmentNotReadError(CheckError):
    pass


class CheckFailures(CheckError):
    """Raised by run_all with every failure found."""

    def __init__(self, failures: Sequence[CheckError]):
        self.failures = list(failures)
        lines = [f"{len(self.failures)} check failure(s):"]
        lines += [f"  - {type(f).__name__}: {f}" for f in self.failures]
        super().__init__("\n".join(lines))


def _label(r: DealRecord) -> str:
    return f"{r.target_name} ({r.accession_number})"


# ---- per-record checks: each returns a list of failures (empty if clean) ----

def find_missing_quotes(r: DealRecord) -> list[CheckError]:
    """Every answered field whose value is not an absence value needs a quote and section.

    The schema already enforces this. It is checked again here because records
    can be built without validation (for example ``model_construct``), and this
    rule is the core of the project.
    """
    out: list[CheckError] = []
    for name in ("buyer_pays_if_blocked", "buyer_fee_usd", "effort_level", "must_litigate",
                 "deadline", "buyer_fee_other_usd"):
        fa = getattr(r, name)
        if fa is None or fa.status is FieldStatus.ESCALATED:
            continue
        absence = str(getattr(fa.value, "value", fa.value)) in ABSENCE_VALUES
        if absence and not fa.quote.strip():
            continue
        if not fa.quote.strip() or not fa.section.strip():
            out.append(MissingQuoteError(f"{_label(r)}: {name} has no quote or no section."))
    return out


def find_quotes_not_in_source(r: DealRecord, documents: Sequence[str] | None) -> list[CheckError]:
    """Every quote must appear word for word (quotes.py rules) in one of the record's documents.

    ``documents`` is the agreement text plus any amendment texts. A record with
    quotes but no documents fails, because nothing can be verified.
    """
    claimed = r.quotes()
    if not claimed:
        return []
    if not documents:
        return [QuoteNotInSourceError(f"{_label(r)}: no source text supplied, so no quote can be verified.")]
    out: list[CheckError] = []
    normalized = [q.normalize(d) for d in documents]
    for name, quote in claimed:
        try:
            found = any(q.find_quote(quote, nd).found for nd in normalized)
        except q.QuoteTooShortError as e:
            out.append(QuoteTooShortCheckError(f"{_label(r)}: {name}: {e}"))
            continue
        if not found:
            short = quote if len(quote) <= 80 else quote[:77] + "..."
            out.append(QuoteNotInSourceError(f"{_label(r)}: {name} quote not found in source: {short!r}"))
    return out


def find_fee_too_large(
    r: DealRecord, fee_cap_exceptions: Mapping[str, str] | None = None
) -> list[CheckError]:
    reason = (fee_cap_exceptions or {}).get(r.accession_number, "").strip()
    out: list[CheckError] = []
    for name in ("buyer_fee_usd", "buyer_fee_other_usd"):
        fa = getattr(r, name)
        if fa is None or fa.value is None:
            continue
        if Decimal(fa.value) > FEE_CAP_SHARE * r.deal_value_usd and not reason:
            share = Decimal(fa.value) / r.deal_value_usd * 100
            out.append(FeeTooLargeError(
                f"{_label(r)}: {name} is {share:.1f}% of deal value, above 20%. Check it, then "
                "list the accession number in fee_cap_exceptions with a reason if it is right."
            ))
    return out


def find_amendment_not_read(r: DealRecord) -> list[CheckError]:
    if r.amendments and not r.amendments_checked:
        return [AmendmentNotReadError(
            f"{_label(r)}: {len(r.amendments)} amendment(s) found but amendments_checked is false."
        )]
    return []


# ---- checks across records ----

def find_duplicates(records: Iterable[DealRecord]) -> list[CheckError]:
    """Same accession number, or same target CIK and signing date (D3 rule 7)."""
    by_acc: dict[str, list[DealRecord]] = defaultdict(list)
    by_target_date: dict[tuple[str, object], list[DealRecord]] = defaultdict(list)
    for r in records:
        by_acc[r.accession_number].append(r)
        by_target_date[(r.target_cik, r.signed_date)].append(r)
    out: list[CheckError] = []
    for acc, rs in by_acc.items():
        if len(rs) > 1:
            out.append(DuplicateDealError(f"accession {acc} appears {len(rs)} times."))
    for (cik, signed), rs in by_target_date.items():
        if len(rs) > 1 and len({r.accession_number for r in rs}) > 1:
            out.append(DuplicateDealError(
                f"target CIK {cik} has {len(rs)} records signed on {signed}: "
                + ", ".join(sorted(r.accession_number for r in rs))
            ))
    return out


def find_unmapped_maud(
    mapping: Mapping[str, str | None],
    contract_files: Iterable[str],
    allow_shared: Mapping[str, str] | None = None,
) -> list[CheckError]:
    """MAUD mapping must be one to one (D8).

    ``mapping``: CSV row id -> contract file name (None if no match).
    ``contract_files``: every contract file on disk.
    ``allow_shared``: file -> written reason, for a file that may legitimately
    have more than one row (for example, if the 153 vs 152 investigation finds
    one agreement labeled twice). Without a reason, sharing fails.
    """
    files = set(contract_files)
    allow = {k: v for k, v in (allow_shared or {}).items() if v.strip()}
    out: list[CheckError] = []
    rows_per_file: dict[str, list[str]] = defaultdict(list)
    for row, f in mapping.items():
        if f is None:
            out.append(UnmappedMaudContractError(f"row {row} matched no contract file."))
        elif f not in files:
            out.append(UnmappedMaudContractError(f"row {row} maps to unknown file {f}."))
        else:
            rows_per_file[f].append(row)
    for f in sorted(files - set(rows_per_file)):
        out.append(UnmappedMaudContractError(f"contract file {f} has no CSV row."))
    for f, rows in sorted(rows_per_file.items()):
        if len(rows) > 1 and f not in allow:
            out.append(UnmappedMaudContractError(
                f"contract file {f} is matched by {len(rows)} rows ({', '.join(map(str, rows))}); "
                "the mapping must be one to one."
            ))
    return out


def check_maud_mapping(mapping, contract_files, allow_shared=None) -> None:
    failures = find_unmapped_maud(mapping, contract_files, allow_shared)
    if failures:
        raise CheckFailures(failures)


def run_all(
    records: Sequence[DealRecord],
    sources: Mapping[str, Sequence[str]],
    *,
    fee_cap_exceptions: Mapping[str, str] | None = None,
    maud_mapping: Mapping[str, str | None] | None = None,
    maud_files: Iterable[str] | None = None,
    maud_allow_shared: Mapping[str, str] | None = None,
) -> None:
    """Run every check. Raise CheckFailures listing all failures, or return None if clean.

    ``sources`` maps accession number -> the agreement text and any amendment texts.
    """
    failures: list[CheckError] = []
    for r in records:
        failures += find_missing_quotes(r)
        failures += find_quotes_not_in_source(r, sources.get(r.accession_number))
        failures += find_fee_too_large(r, fee_cap_exceptions)
        failures += find_amendment_not_read(r)
    failures += find_duplicates(records)
    if maud_mapping is not None or maud_files is not None:
        failures += find_unmapped_maud(maud_mapping or {}, maud_files or [], maud_allow_shared)
    if failures:
        raise CheckFailures(failures)
