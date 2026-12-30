"""Record schemas for defense-merger-terms (decisions D2, D3, D9; kickoff 2 and 4b).

A record that breaks a rule here cannot be created. The rules that need the
source text or several records at once (quote in source, duplicates, fee cap,
amendments read) live in ``checks.py``.

"No quote, no answer": every answered field carries an exact quote and a
section number, with one documented exception for answers that mean
"nothing was found" (see ``ABSENCE_VALUES``).
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class BuyerPaysIfBlocked(StrEnum):
    """D2.2. Primary field. "Blocked" means an antitrust block (D2.1)."""

    YES = "yes"
    CONDITIONAL = "conditional"
    BUYER_FEE_OTHER_TRIGGERS_ONLY = "buyer_fee_other_triggers_only"
    NO_BUYER_FEE = "no_buyer_fee"


class EffortLevel(StrEnum):
    """D2.4."""

    WHATEVER_IT_TAKES = "whatever_it_takes"
    BEST_EFFORTS_NO_CAP = "best_efforts_no_cap"
    CAPPED = "capped"
    NO_DUTY_TO_DIVEST = "no_duty_to_divest"
    UNCLEAR = "unclear"


class MustLitigate(StrEnum):
    """D2.5."""

    YES = "yes"
    NO = "no"
    BUYER_DECIDES = "buyer_decides"
    SILENT = "silent"


class LabelSource(StrEnum):
    """D9. Only HUMAN_BLIND and HUMAN_VERIFIED count in a finding."""

    HUMAN_BLIND = "human_blind"
    HUMAN_VERIFIED = "human_verified"
    AGENT_ONLY = "agent_only"
    MAUD_LAWYER = "maud_lawyer"


class Dataset(StrEnum):
    DEFENSE = "defense"
    COMPARISON = "comparison"


class FieldStatus(StrEnum):
    """ANSWERED: a value with its proof. ESCALATED: the senior partner could not
    settle the field, so it has no value (kickoff section 3: never guessed)."""

    ANSWERED = "answered"
    ESCALATED = "escalated"


# Answers that mean "the contract has no supporting text". A sentence proving
# that something is absent usually does not exist, so for these values the
# quote may be empty, but the notes must then say what was searched and why
# the answer follows. If a sentence does exist (for example "in no event shall
# Parent be required to pay any fee"), it should be quoted like any other.
ABSENCE_VALUES: frozenset[str] = frozenset(
    {EffortLevel.UNCLEAR.value, MustLitigate.SILENT.value, BuyerPaysIfBlocked.NO_BUYER_FEE.value}
)

COUNTING_SOURCES = frozenset({LabelSource.HUMAN_BLIND, LabelSource.HUMAN_VERIFIED})

# D3 rule 3 and D3 rule 4 (D5 applies both to comparison deals too).
SIGNED_FROM = date(2010, 1, 1)
SIGNED_TO = date(2025, 12, 31)
MIN_DEAL_VALUE_USD = Decimal(100_000_000)
DEFENSE_SHARE_MIN = 0.25  # D3 rule 5
COMPARISON_SHARE_MAX = 0.10  # D5 pool rule (gap from 10% to 25%)

ACCESSION_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
CIK_RE = re.compile(r"^\d{10}$")

V = TypeVar("V")


class FieldAnswer(BaseModel, Generic[V]):
    """One answered (or escalated) field with its proof."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value: V | None = None
    status: FieldStatus = FieldStatus.ANSWERED
    quote: str = ""
    section: str = ""
    label_source: LabelSource
    notes: str = ""

    @model_validator(mode="after")
    def _no_quote_no_answer(self) -> FieldAnswer[V]:
        quote, section, notes = self.quote.strip(), self.section.strip(), self.notes.strip()
        if self.status is FieldStatus.ESCALATED:
            if self.value is not None:
                raise ValueError("An escalated field must not carry a value (never guessed).")
            if not notes:
                raise ValueError("An escalated field needs notes saying why it was escalated.")
            return self
        if self.value is None:
            raise ValueError("An answered field needs a value. Use status 'escalated' instead.")
        if quote and not section:
            raise ValueError("A quote needs its section number.")
        is_absence = str(getattr(self.value, "value", self.value)) in ABSENCE_VALUES
        if is_absence:
            if not quote and not notes:
                raise ValueError(
                    f"'{self.value}' with no quote needs notes saying what was searched."
                )
            return self
        if not quote or not section:
            raise ValueError("No quote, no answer: an answered field needs a quote and a section.")
        return self


class DealRecord(BaseModel):
    """One agreement in the defense or comparison set (kickoff 4b, D2, D3, D5)."""

    model_config = ConfigDict(extra="forbid")

    # Identity and source
    dataset: Dataset
    target_name: str = Field(min_length=1)
    target_cik: str
    buyer_name: str = Field(min_length=1)
    source_url: str
    accession_number: str
    source_form: str = Field(min_length=1)  # 8-K, DEFM14A, SC TO-T, ... (D4.2)
    exhibit_number: str | None = None  # e.g. EX-2.1; None for a proxy annex
    signed_date: date
    deal_value_usd: Decimal
    deal_value_is_enterprise_value: bool = False  # D3 rule 4: flagged when only EV is stated

    # Defense evidence (D3 rule 5)
    defense_revenue_share: float = Field(ge=0.0, le=1.0)
    defense_evidence: str = ""  # the 10-K sentence
    defense_evidence_accession: str | None = None  # the 10-K it came from
    ambiguous_usg: bool = False  # D3: "U.S. government" total with no defense split

    # The five fields (kickoff section 2)
    buyer_pays_if_blocked: FieldAnswer[BuyerPaysIfBlocked]
    buyer_fee_usd: FieldAnswer[Decimal] | None = None
    effort_level: FieldAnswer[EffortLevel]
    must_litigate: FieldAnswer[MustLitigate]
    deadline: FieldAnswer[date]  # value = outside_date_initial (D2.6)

    # D2.3 and D2.6 extras
    buyer_fee_other_usd: FieldAnswer[Decimal] | None = None
    buyer_fee_notes: str = ""
    extension_terms: str = ""  # quote (D2.6)
    extension_terms_section: str = ""
    outside_date_max: date | None = None
    extension_needs_regulatory_pending: bool | None = None

    # Amendments and process flags
    amendments: list[str] = Field(default_factory=list)  # accession numbers or URLs found
    amendments_checked: bool = False
    pilot: bool = False  # D12: label came from the pilot

    # ---- single-field rules ----

    @field_validator("accession_number", "defense_evidence_accession")
    @classmethod
    def _accession_format(cls, v: str | None) -> str | None:
        if v is not None and not ACCESSION_RE.match(v):
            raise ValueError(f"Accession number must look like 0001193125-20-323102, got {v!r}")
        return v

    @field_validator("target_cik")
    @classmethod
    def _cik_format(cls, v: str) -> str:
        if not CIK_RE.match(v):
            raise ValueError(f"CIK must be 10 digits, zero-padded, got {v!r}")
        return v

    @field_validator("source_url")
    @classmethod
    def _sec_url(cls, v: str) -> str:
        if not v.startswith("https://www.sec.gov/"):
            raise ValueError("source_url must be an https://www.sec.gov/ link (D1).")
        return v

    @field_validator("signed_date")
    @classmethod
    def _signed_in_range(cls, v: date) -> date:
        if not SIGNED_FROM <= v <= SIGNED_TO:
            raise ValueError(f"signed_date {v} is outside {SIGNED_FROM} to {SIGNED_TO} (D3 rule 3).")
        return v

    @field_validator("deal_value_usd")
    @classmethod
    def _deal_value_floor(cls, v: Decimal) -> Decimal:
        if v < MIN_DEAL_VALUE_USD:
            raise ValueError("deal_value_usd is below $100 million (D3 rule 4).")
        return v

    # ---- cross-field rules ----

    @model_validator(mode="after")
    def _cross_field(self) -> DealRecord:
        for name in ("buyer_pays_if_blocked", "effort_level", "must_litigate", "deadline",
                     "buyer_fee_usd", "buyer_fee_other_usd"):
            fa = getattr(self, name)
            if fa is not None and fa.label_source is LabelSource.MAUD_LAWYER:
                raise ValueError(
                    f"{name}: 'maud_lawyer' labels belong to MAUD practice data, not to "
                    "defense or comparison records."
                )
            if fa is not None and name in ("buyer_fee_usd", "buyer_fee_other_usd") \
                    and fa.value is not None and fa.value < 0:
                raise ValueError(f"{name} cannot be negative.")

        bp = self.buyer_pays_if_blocked.value  # None when escalated
        if bp is not None:
            if bp in (BuyerPaysIfBlocked.YES, BuyerPaysIfBlocked.CONDITIONAL):
                if self.buyer_fee_usd is None and not self.buyer_fee_notes.strip():
                    raise ValueError(
                        f"buyer_pays_if_blocked is '{bp}', so buyer_fee_usd is required, or "
                        "buyer_fee_notes must explain why the amount is missing."
                    )
            elif self.buyer_fee_usd is not None:
                raise ValueError(
                    f"buyer_fee_usd must be empty when buyer_pays_if_blocked is '{bp}'. A fee "
                    "with no antitrust trigger goes in buyer_fee_other_usd (D2.3)."
                )
            if (
                bp is BuyerPaysIfBlocked.BUYER_FEE_OTHER_TRIGGERS_ONLY
                and self.buyer_fee_other_usd is None
                and not self.buyer_fee_notes.strip()
            ):
                raise ValueError(
                    "buyer_fee_other_triggers_only needs buyer_fee_other_usd, or "
                    "buyer_fee_notes explaining why the amount is missing."
                )
            if bp is BuyerPaysIfBlocked.NO_BUYER_FEE and self.buyer_fee_other_usd is not None:
                raise ValueError("no_buyer_fee cannot have a buyer_fee_other_usd.")

        initial = self.deadline.value
        if initial is not None and self.outside_date_max is not None and self.outside_date_max < initial:
            raise ValueError("outside_date_max is earlier than the initial outside date (deadline).")

        if self.extension_terms.strip() and not self.extension_terms_section.strip():
            raise ValueError("extension_terms is a quote, so it needs extension_terms_section.")

        if self.dataset is Dataset.DEFENSE:
            if not self.defense_evidence.strip() or self.defense_evidence_accession is None:
                raise ValueError(
                    "A defense record needs defense_evidence (the 10-K sentence) and "
                    "defense_evidence_accession (kickoff 4b)."
                )
            if not self.ambiguous_usg and self.defense_revenue_share < DEFENSE_SHARE_MIN:
                raise ValueError("A defense record needs defense_revenue_share >= 0.25 (D3 rule 5).")
        else:
            if self.ambiguous_usg:
                raise ValueError(
                    "A comparison record cannot be ambiguous_usg: its defense share must be "
                    "shown to be under 10% (D5)."
                )
            if self.defense_revenue_share >= COMPARISON_SHARE_MAX:
                raise ValueError("A comparison record needs defense_revenue_share < 0.10 (D5).")
        return self

    # ---- helpers ----

    @property
    def counts_in_finding(self) -> bool:
        """D9: only answered, human-labeled primary fields count; ambiguous_usg never does."""
        bp = self.buyer_pays_if_blocked
        return (
            bp.status is FieldStatus.ANSWERED
            and bp.label_source in COUNTING_SOURCES
            and not self.ambiguous_usg
        )

    def quotes(self) -> list[tuple[str, str]]:
        """Every (field name, quote) pair the record claims, for the quote check."""
        pairs: list[tuple[str, str]] = []
        for name in ("buyer_pays_if_blocked", "buyer_fee_usd", "effort_level", "must_litigate",
                     "deadline", "buyer_fee_other_usd"):
            fa = getattr(self, name)
            if fa is not None and fa.quote.strip():
                pairs.append((name, fa.quote))
        if self.extension_terms.strip():
            pairs.append(("extension_terms", self.extension_terms))
        return pairs

    def to_flat_row(self) -> dict[str, Any]:
        """One flat row for release files: <field>, <field>_quote, <field>_section,
        <field>_label_source, <field>_status (kickoff 4b)."""
        row: dict[str, Any] = {}
        for name, value in self.model_dump(mode="json").items():
            if isinstance(value, dict) and "label_source" in value:
                row[name] = value["value"]
                for part in ("quote", "section", "label_source", "status", "notes"):
                    row[f"{name}_{part}"] = value[part]
            elif value is None and name in ("buyer_fee_usd", "buyer_fee_other_usd"):
                row[name] = None
                for part in ("quote", "section", "label_source", "status", "notes"):
                    row[f"{name}_{part}"] = None
            else:
                row[name] = value
        return row
