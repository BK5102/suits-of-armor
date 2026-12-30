# Decisions

This file records every choice that could change a result. Nothing in this file is a finding.

Each entry has the same parts:

- **Status**: PROPOSED (written by Claude, waiting for the owner), APPROVED (the owner agreed), or FROZEN (locked before the data it governs was collected or labeled).
- **Decision**: the rule itself.
- **Why**: the reasoning behind it.
- **Alternatives considered**: what else we could do, and why we did not.
- **Consequences**: what the rule changes for scope, method or results.

A change to an APPROVED decision is logged at the bottom of its entry with a date and a reason. A change to a FROZEN decision must also be reported in the README as a deviation. The step-by-step record of actions is in `docs/worklog.md`.

Dates are YYYY-MM-DD. "The owner" is the project owner (the managing partner in the firm design). "The kickoff" is `PROMPT.md`.

---

## D1. Sources and licenses

**Status:** PROPOSED

**Decision.**
- MAUD (Wang et al., arXiv 2301.00876, CC BY 4.0) is used only for practice and to grade `effort_level`. Files come from the GitHub copy (`data.zip`).
- SEC EDGAR is the only source for defense and comparison agreements.
- Code is MIT. The dataset `defense-merger-terms` is CC BY 4.0.
- EDGAR requests send a User-Agent from the env var `SEC_USER_AGENT` and stay at or under 5 requests per second.

**Why.**
- The kickoff says the label we need (`Limitations on Antitrust Efforts-Answer`) is in `data/raw/main.csv`, which is in the GitHub zip and not in the Hugging Face split files.
- SEC filings are public records, so linking to them and quoting short passages is safe. Publishing full contract text is not needed and makes the dataset harder to keep clean.
- CC BY 4.0 matches MAUD, so anyone who uses both faces one license rule.
- The SEC limit is 10 requests per second. Using half leaves a margin for retries and keeps us far from being blocked.

**Alternatives considered.** A commercial deal database (for example, one that lists all M&A deals with values) would make search easier. Rejected because it is paid and not reproducible by readers.

**Consequences.** Everything in the dataset can be checked by anyone with a browser. Search is harder, because EDGAR has no "list all mergers" feature (see D4).

---

## D2. What the five fields mean

### D2.1 "The government blocks the deal" means antitrust only

**Status:** APPROVED by the owner on 2026-12-28.

**Decision.** A deal is "blocked" when the agreement can be terminated because **antitrust** approval was not obtained or an **antitrust** order or suit stops the deal. Antitrust means:
- the U.S. HSR Act waiting period (the pre-merger filing period run by the FTC and DOJ),
- a suit, injunction or order by the FTC, the DOJ, a state attorney general or a court under antitrust law, and
- foreign competition or merger control approvals (for example, the European Commission).

Fee triggers tied only to other approvals (CFIUS national security review, export licenses, industry regulators) do **not** count as a block. If a fee trigger covers a group of approvals that includes antitrust (for example, any "Regulatory Restraint"), it counts, because an antitrust block would trigger it.

`effort_level` and `must_litigate` are also read for antitrust. If the agreement has one efforts clause for all approvals, that clause is used.

**Why.**
- The owner chose antitrust only.
- It matches MAUD, whose effort label is about antitrust, so our `effort_level` and MAUD's mean the same thing.
- It matches the kickoff's Aerojet example, where the FTC sued.
- It makes our numbers comparable with prior work on antitrust risk-shifting terms (Lin and Ricks; Wilson Sonsini and NERA).

**Alternatives considered.** Counting all government approvals, including CFIUS. Claude proposed this first, because foreign buyers of defense firms face CFIUS review. Rejected by the owner.

**Consequences.**
- A fee owed only when CFIUS (or another non-antitrust body) blocks the deal is labeled `buyer_fee_other_triggers_only`, not `yes`.
- We will write a short note in `buyer_fee_notes` when a fee also covers CFIUS, so the information is not lost. It is not counted in any finding.
- Limitation for the README: deals with foreign buyers may carry CFIUS protection that this dataset does not count.

### D2.2 `buyer_pays_if_blocked`: where `yes` ends and `conditional` starts

**Status:** APPROVED by the owner on 2026-12-28.

**Decision.**
- `yes`: the buyer owes a fee when the deal ends because of an antitrust block (D2.1), and the only extra requirements are **standard qualifiers**. Standard qualifiers are: (a) the seller did not cause the failure through its own breach, and (b) the other closing conditions were met or could have been met.
- `conditional`: the fee also needs an **additional event** that is not a standard qualifier. Examples: the buyer must also have signed a specific other deal (Cubic, trap 2); the block must come from one named agency; the block must involve a specific remedy.
- `buyer_fee_other_triggers_only`: a buyer fee exists, but no trigger is an antitrust block. Example: Perspecta (trap 1).
- `no_buyer_fee`: no fee is payable by the buyer to the seller.

If a deal has both an antitrust trigger and other triggers, the antitrust trigger decides the value.

**Why.** Almost every buyer fee has the two standard qualifiers. If they made a fee `conditional`, nearly every fee would be `conditional` and the split would carry no information. The split is useful only if `conditional` marks fees that are truly narrower than usual.

**Alternatives considered.** Treating any extra requirement as `conditional`. Rejected for the reason above.

**Consequences.** Labelers need a clear list of standard qualifiers. It goes in `docs/hand_check_guide.md`. Any qualifier not on the list makes the fee `conditional`, and new cases are added to the guide with an example.

### D2.3 `buyer_fee_usd`

**Status:** PROPOSED

**Decision.** The fee payable on the antitrust trigger, in U.S. dollars, after all amendments filed before the deal closed or ended. If the fee has tiers, record the highest tier here and describe the tiers in `buyer_fee_notes`. `null` when there is no antitrust buyer fee. A fee with other triggers only goes in `buyer_fee_other_usd`.

**Why.** Amendments change fees (Cubic, trap 3), so the last amended value is the one that applied. The highest tier is the most a seller could receive, which is what a seller cares about.

**Alternatives considered.** Recording the first tier. Rejected because it understates the protection in deals where the fee rises over time.

**Consequences.** Every record must have `amendments_checked = true` before release.

### D2.4 `effort_level`

**Status:** PROPOSED

**Decision.**

| Value | Meaning |
|---|---|
| `whatever_it_takes` | The buyer must accept any divestiture or condition ("hell or high water"). |
| `best_efforts_no_cap` | A best or reasonable best efforts duty with no stated limit on remedies. |
| `capped` | Remedies are required only up to a stated limit (dollars, materiality, listed assets, a material adverse effect). |
| `no_duty_to_divest` | The buyer has no duty to divest or accept conditions. |
| `unclear` | The limit is in an unfiled schedule, or the text cannot be classified. |

**Why.** These five values map one to one onto groups of MAUD labels (D8), so MAUD can grade this field.

**Alternatives considered.** Keeping all nine MAUD categories. Rejected because several have under 10 examples, too few to learn from or report on.

**Consequences.** We lose detail inside `capped` (for example, dollar cap versus materiality). The detail is kept in the quote.

### D2.5 `must_litigate`

**Status:** PROPOSED

**Decision.** `yes` (must contest an antitrust suit or order), `no` (expressly not required), `buyer_decides` (the buyer controls whether to litigate), `silent` (the agreement says nothing).

**Why.** "Silent" and "no" are different. A silent agreement leaves the question to the efforts clause and to later dispute. Merging them would hide that.

**Alternatives considered.** A yes or no field. Rejected for the reason above.

**Consequences.** None beyond the four values.

### D2.6 `deadline`

**Status:** PROPOSED

**Decision.** Separate columns: `outside_date_initial`, `extension_terms` (quote), `outside_date_max` (latest date after all extensions), `extension_needs_regulatory_pending` (true or false). A relative date ("12 months after the date of this Agreement") is converted to a calendar date, and the conversion is logged.

**Why.** Extensions usually exist only because antitrust review is still running. Storing that link lets us ask how much extra time a seller gave for antitrust review.

**Alternatives considered.** One free-text field. Rejected because it cannot be counted or compared.

**Consequences.** Slightly more labeling work per deal.

---

## D3. What counts as a defense deal

**Status:** APPROVED by the owner on 2026-12-28 (wording, the `ambiguous_usg` handling, and the merger-of-equals rule). The whole entry becomes FROZEN at the start of milestone 3, before any candidate is collected, by recording the commit hash here.

**Decision (proposed wording).**

> A deal is in the defense set if all of the following hold.
>
> 1. **Public U.S. target.** On the signing date, the target files annual reports on Form 10-K with the SEC and its common stock is listed on the NYSE, Nasdaq or NYSE American.
> 2. **Whole company.** The agreement is for the acquisition of the whole target company (by merger, tender offer followed by a merger, or merger of equals). Sales of a division or a group of assets are excluded.
> 3. **Signing date.** The agreement is dated from 2010-01-01 to 2025-12-31, inclusive. If an agreement is amended and restated, the date of the original agreement counts.
> 4. **Deal value.** At least $100 million in nominal dollars. Deal value is the equity value stated in the announcement press release or 8-K. If only an enterprise value is stated, that is used and flagged.
> 5. **Defense revenue.** The target's last Form 10-K filed before the signing date states that at least 25% of its revenue for that fiscal year came from defense customers. Defense customers are: the U.S. Department of Defense and its military departments and agencies; prime contractors or higher-tier subcontractors, where the 10-K says the end customer is the Department of Defense; and foreign military sales made through the U.S. government. NASA, the Department of Homeland Security, the Department of Energy and the intelligence community count only when the 10-K groups them inside a defense figure it reports.
> 6. **Not a SPAC.** Mergers where either party is a special purpose acquisition company are excluded.
> 7. **Every agreement counts once.** Terminated deals stay in. If the same target signed two separate agreements (as Aerojet Rocketdyne did in 2020 and 2022), each agreement is its own record.

**Why, clause by clause.**
1. **Form 10-K and a major exchange.** Clause 5 needs a 10-K to measure defense revenue, so the target must file one. Foreign companies file a different form (20-F) and are not "U.S. public companies" as the kickoff requires. Requiring a major exchange drops shell companies and thinly traded firms, whose deals are not comparable.
2. **Whole company.** A division sale uses a different contract (an asset or stock purchase agreement), and the 10-K revenue split describes the parent, not the division. Both break the rule's logic.
3. **Dates.** The range is from the kickoff. The original date counts for an amended and restated agreement, because that is when the terms were agreed. The amendment's changes are captured by `amendments_checked`.
4. **$100 million, equity value, nominal.** The threshold is from the kickoff. Equity value is the number press releases state most often, so it can be found for nearly every deal. Nominal dollars keep the rule simple and repeatable.
5. **25% defense revenue, last 10-K before signing.** The threshold is from the kickoff. The last 10-K before signing is what both sides knew when they negotiated, and it avoids using later information. Subcontractors are included because much of the defense industry sells to prime contractors rather than to DoD directly (Aerojet, for example, sells engines to missile makers). Leaving them out would drop much of the supplier base. Foreign military sales go through DoD, so they count. Civilian agencies are excluded by default because the question is about defense.
6. **No SPACs.** The kickoff excludes them. A SPAC merger is a shell company buying an operating company, with very different deal terms.
7. **Terminated deals stay.** Deals that died are the ones where blocked-deal terms mattered most. Dropping them would bias the data toward deals that closed.

**Alternatives considered.**
- Inflation-adjusted $100 million. Rejected for simplicity, but noted as a choice: $100 million in 2010 is worth more than $100 million in 2025, so the rule admits slightly smaller real deals in later years.
- DoD only, without subcontractors. Rejected for the reason in clause 5.

**Edge cases.**
- **"U.S. government" revenue with no defense breakdown.** APPROVED 2026-12-28. Many contractors report only a total for the U.S. government. These fail clause 5 but are logged as `ambiguous_usg` with the reported share. We report, as exploratory, how the headline changes if they are included. Why: counting them would let civilian agency revenue (NASA, health, tax systems) qualify a firm as defense, which breaks the rule's purpose. Dropping them silently would hide how many borderline firms exist.
- **Merger of equals.** APPROVED 2026-12-28. The target is the company whose shareholders own less than 50% of the combined company, or whose stock is cancelled. If unclear, log both and decide by hand. Why: in a merger of equals both companies sign the same agreement, so one side must be named the target to apply clause 5 and to record who pays whom. The side whose owners give up control is the economic seller, which is the party the blocked-deal fee is meant to protect.

**Consequences.** The count N depends heavily on clause 5 and on the `ambiguous_usg` choice. Sensitivity runs at 10% and 50% are reported as exploratory.

---

## D4. How candidates and agreements are found

### D4.1 Finding candidate deals

**Status:** PROPOSED

**Decision.**
1. **Wide search.** Any of these makes a candidate:
   - EDGAR full-text search for merger agreements from 2010 to 2025 filed by companies in defense-related industry codes (SIC codes, the SEC's industry labels; for example 3721 aircraft, 3761 guided missiles, 3812 navigation and guidance, 7373 computer systems design, 8711 engineering services).
   - EDGAR full-text search of 10-K filings for "Department of Defense" near a percentage of revenue, then a check for a merger by that company.
   - A hand list of known defense deals, used only to **test recall**. Every miss is a bug to fix, and the miss is logged.
2. **Filter** each candidate against D3, rule by rule, with code where possible.
3. **Log** every candidate in `data/candidates/candidates_log.csv`: target and CIK, buyer, signing date, accession number, pass or fail on each rule, evidence, and rejection reason. Rejected candidates are never deleted.
4. **Defense revenue (D3.5):** code finds candidate 10-K sentences; the owner confirms each one. No model decides inclusion alone.

**Why.**
- The goal is every qualifying deal. No single search finds them all. Industry codes miss IT contractors filed under general codes, and 10-K search misses companies that phrase revenue differently. Two different searches catch each other's misses.
- The hand list tests the search without becoming the search. If it were the search, the dataset would contain only deals someone happened to remember.
- A full rejection log lets a reader check that nothing was dropped for convenience.
- Inclusion decides the headline denominator, so a human confirms it.

**Alternatives considered.** Using only the hand list. Rejected because it cannot claim completeness.

**Consequences.** Milestone 3 includes manual confirmation work for every candidate that passes the code filters.

### D4.2 Where the agreement text comes from (the "exhibit 2.1" question)

**Status:** APPROVED by the owner on 2026-12-28: Option C (find deals first, then the agreement wherever it is filed).

**Background (verified 2026-12-28 against 17 CFR 229.601, Regulation S-K Item 601, read at law.cornell.edu/cfr/text/17/229.601).**
- SEC rules assign each type of exhibit a number. Paragraph (b)(2) is "Plan of acquisition, reorganization, arrangement, liquidation, or succession." That is why merger agreements are filed as exhibit **2**.
- The ".1" is not defined by the rule. Instruction 3 to the exhibit table says only that "numerical subparts may be used." So 2.1 means "the first exhibit of type 2 in this filing." Exhibit 2.2 is the second, often an amendment, a voting agreement, or a second merger agreement.
- Exhibit 10 is "Material contracts" (paragraph (b)(10)), a general category. Some filers put merger agreements there.
- Paragraph (a)(5) lets filers omit schedules to exhibits if they are not material and the exhibit lists what was omitted. This is why some terms sit in unfiled schedules.
- From experience, not verified for this project: a merger agreement also appears as Annex A of the proxy statement (form DEFM14A) or as an exhibit to a tender offer filing (form SC TO-T). These are filed weeks after signing, and a deal that dies early may never have one.

**Options.**
- **Option A: exhibit 2.1 only.** Simple and easy to repeat. But it misses any agreement filed as 2.2, 10.1, or only in a proxy. The headline would then be "X of N deals whose agreement was filed as exhibit 2.1," not "X of N deals." The misses are not random (filing habits differ by law firm and year), so they could bias the result.
- **Option B: any exhibit 2.x.** Catches amendments and second agreements filed as 2.2 or 2.3. Still misses agreements filed under exhibit 10 or only in a proxy.
- **Option C: find deals first, then find the agreement wherever it is filed.** The unit is the deal, not the exhibit. For each qualifying deal, code looks for the agreement in this order: target 8-K exhibit 2.x, buyer 8-K exhibit 2.x, exhibit 10.x or 99.x, proxy Annex A, tender offer exhibit. Later amendments are found the same way.

**Why Option C.** The headline claims every qualifying deal. Only Option C keeps that claim true, because a deal never drops out because of how its lawyers numbered an exhibit.

**Consequences of Option C for scope and method.**
- **Scope** does not change. D3 decides which deals are in. The exhibit number only changes where we look.
- **More search code.** Exhibit 10 holds many other contracts (credit agreements, employment agreements), so code must recognize a merger agreement by its title and content, and a test must check that.
- **Duplicates.** The same agreement is often filed by the target, by the buyer, and again in the proxy. Code must keep one copy, recorded in `source_url`, and the duplicate check must catch the rest.
- **Which copy counts.** The original signed agreement is the base. Amendments are read in date order. A proxy copy is used only when no 8-K copy exists, and that is flagged.
- **New columns:** `source_form` (8-K, DEFM14A, SC TO-T) and `exhibit_number`, so a reader can see where each agreement came from.
- **Quote check** is unchanged. Quotes are checked against whichever document is the source.

**Alternatives considered.** Options A and B, above.

---

## D5. How comparison deals are matched

**Status:** The comparison pool cutoff (under 10%, leaving a 10% to 25% gap) is APPROVED by the owner on 2026-12-28. The matching steps 1 to 5 are still PROPOSED. The whole entry must be FROZEN before any comparison deal is labeled.

**Decision.**

> For each defense deal, code picks two comparison deals from deals that meet D3 rules 1, 2, 3, 4, 6 and 7, and whose target's last 10-K shows **less than 10%** of revenue from defense customers.
>
> 1. Signed within 365 days of the defense deal (before or after).
> 2. Closest in deal value on a log scale.
> 3. Ties broken by the closer signing date, then by a fixed random seed (`MATCH_SEED` in config).
> 4. Without replacement. Defense deals are processed in signing date order.
> 5. If fewer than two deals qualify, the window widens to 18 months, and the widening is logged.

**Why the 10% limit.** This was Claude's judgment. It has no outside source. The reasoning:
- The defense group starts at 25%. If the comparison group were "under 25%," a target with 24% defense revenue could be a comparison deal while one with 25% is a defense deal. Those two firms are nearly the same, so the comparison would blur the difference we want to test.
- A gap between the groups (10% to 25%) keeps them clearly different. Deals in the gap are logged but not used in the primary test.
- 10% was picked because the kickoff already uses 10% as a sensitivity cutoff. Using the same number keeps the cutoffs consistent: at the 10% sensitivity setting, the defense group starts where the comparison group ends, and the gap disappears.
- A log scale for value. In dollars, $200 million vs $300 million and $5.1 billion vs $5.2 billion are equally close (both $100 million apart). In relative terms the second pair is far closer (about 2% apart versus 50%). A log scale measures the relative gap, which better reflects how similar two deals are in size.

**Alternatives considered.**
- **Under 25%, no gap.** Uses every deal and is the simplest rule. But near-25% firms on both sides weaken the contrast.
- **Zero defense revenue** (the 10-K reports none). The cleanest contrast. But many industrial firms have some small government sales, so the pool shrinks and checking "zero" is hard.
- **A different gap, such as under 5%.** Same logic as 10%, with a smaller pool. No reason to prefer it over 10%.

**Consequences.**
- The test compares "defense deals" with "deals by firms with little defense business," not with "all other deals." The README must say so.
- Each comparison deal needs a 10-K check, but for most non-defense firms (software, retail, health care) this is quick.
- Building a pool of non-defense deals for 16 years is large. We build it only inside each defense deal's 365-day window.

---

## D6. The one primary test (pre-registered)

**Status:** PROPOSED. Must be FROZEN before any labeling (milestone 4).

**Decision.**
- **H1:** the share of deals with `buyer_pays_if_blocked` equal to `yes` or `conditional` differs between defense deals and comparison deals.
- **Unit:** one agreement. Only records whose primary field is `human_blind` or `human_verified` count.
- **Statistic:** the defense share minus the comparison share, computed within matched sets and averaged across sets.
- **Test:** two-sided permutation test that shuffles the defense or comparison label within each matched set. 100,000 permutations, fixed seed, alpha 0.05, run once after all labels are final.
- **Interval:** 95% interval from a bootstrap that resamples whole matched sets (10,000 resamples).
- **Wording rule:** if p is 0.05 or more, write "no difference detected with this sample," never "there is no difference."
- **Headline (Level 1):** "X of N defense deals made the buyer pay if antitrust review blocked the deal." `yes` and `conditional` are reported separately and combined.
- Everything else is exploratory and labeled that way.

**Why.**
- One pre-registered test prevents trying many tests and reporting the one that worked.
- Shuffling within matched sets respects the matching. Shuffling across all deals would ignore it and give the wrong p-value.
- Resampling whole sets for the interval keeps each defense deal with its comparisons.
- Combining `yes` and `conditional` for H1 asks "does the seller have any antitrust fee protection," which is the kickoff's question. Reporting them separately in the headline keeps the detail.

**Alternatives considered.** Fisher's exact test on unmatched groups. Simpler, but it ignores the matching, which was built to control for time and deal size.

**Consequences.** The labels must be final before the test runs. The test cannot be rerun with a different setup without reporting it as a deviation.

### D6.1 Power and the 28% comparison rate

**Status:** SUPERSEDED by D12 on 2026-12-28. Kept unchanged below as a record. Do not use the 28% rate or the power table in this entry for planning. Earlier status: APPROVED by the owner on 2026-12-28 (treat 28% as a guess, search for a published rate, report power across a range).

> **Superseded.** The owner found that 28% came from MAUD labels about effort level, not about buyer fees, and used the wrong total. See D12 for the correction, the new assumed rates and the new power table.

**Where 28% came from.** It is in the kickoff, section 6: "With a comparison rate of 28% and simple unmatched groups, my calculation gives this chance of detecting a real difference." Claude did not choose it. Claude only checked that the table follows from it. The kickoff gives no source for 28%, and the owner has said there is none.

**What Claude checked.** On 2026-12-28, Claude reproduced the kickoff's table exactly with **Fisher's exact test** (two-sided, alpha 0.05, unmatched groups). A two-proportion z-test gives higher numbers (27% instead of 19% in the top left). The table's numbers are correct given 28%. Whether 28% is realistic is unknown.

| True defense rate | 30 vs 30 | 30 vs 60 | 50 vs 50 |
|---|---|---|---|
| 45% | 19% | 32% | 35% |
| 60% | 63% | 82% | 88% |
| 70% | 88% | 97% | 99% |

**Decision.**
1. Treat 28% as an unsourced guess and label it that way everywhere.
2. Look for a published rate of antitrust buyer fees in U.S. public deals (for example, the Wilson Sonsini and NERA study). Check that its definition and population match ours before using it.
3. Whether or not a source is found, report power across a range of comparison rates (for example 10% to 50%), so the plan does not rest on one number.
4. After milestone 3 gives N, rerun power by simulation for the real matched design.
5. Never set the comparison rate from our own comparison labels. That would use the data before the test is frozen.

**Why.** Power depends heavily on the comparison rate. A wrong guess could make us think a small sample can detect a gap it cannot. A range shows how much the plan depends on the guess.

**Consequences.** The README power section will show a range, and will name its source or say there is none.

#### Published rates found (searched 2026-12-28)

Each figure below was read on its source page or in its source PDF, not taken from a search summary.

1. **Wilson Sonsini and NERA**, "Risk Allocation in Merger Agreements in an Era of Increased Enforcement" (Sher, Coffman and Keck). Source: the PDF at wsgr.com/email/Antitrust/Antitrust-Risk-Shifting-Provisions/Antitrust-Risk-Shifting-Provisions.pdf, text extracted by Claude with `pypdf`. The publication date is not shown in the extracted text. The data runs to 2019.
   - Sample: "over 700 merger agreements from 2004-2019," "a combination of public and Wilson Sonsini deals." About half are high-risk (at least a Second Request, the agencies' in-depth review) and half low-risk, **by design**.
   - A buyer fee that "either explicitly covers antitrust or is sufficiently broad to encompass antitrust": **51%** of high-risk deals, **29%** of low-risk deals.
   - An antitrust-specific buyer fee: **33.5%** of high-risk deals, **17.4%** of low-risk deals. In 2019 alone, 2.8% of low-risk deals.
   - Caution: the summary table in the PDF shows "Overall 18.6% 31.1% 24.9%" under the headings High Risk, Low Risk, All. That order contradicts the text. The columns may have been scrambled by text extraction. We use the figures stated in the text.
2. **A&O Shearman**, "Antitrust Reverse Termination Fees" (2015 update), posted on JD Supra on 2015-02-06 (jdsupra.com/legalnews/antitrust-reverse-termination-fees-2015-14643).
   - Sample: 822 strategic negotiated public deals announced 2005-01-01 to 2014-12-31. No size floor stated. Not filtered for antitrust risk.
   - "Of these, 88 transactions, or about 10.7% of the total, had antitrust reverse termination fees."
3. **Fenwick** (2024-03-14): at least 42 deals in 2023 had an antitrust buyer fee. No total is given, so no share can be computed. Not usable as a rate.
4. **Ed Rock**, quoted secondhand by Choi and Wickelgren (CLS Blue Sky Blog, 2026-03-23): close to two-thirds of deals that received a Second Request had an antitrust buyer fee. Not read at the original source, and it covers only high-risk deals. Not used.

**How these compare with our definition.**
- Our primary field counts any fee whose trigger covers an antitrust block, including broad triggers (D2.1). That is closest to Wilson Sonsini's "explicitly covers antitrust or is sufficiently broad" measure. But "sufficiently broad" may include general failure-to-close fees, which our rule labels `buyer_fee_other_triggers_only` (as with Perspecta). So 29% is probably an upper bound for comparable low-risk deals.
- Wilson Sonsini's sample is not a random set of deals. It is half high-risk by design and includes the firm's own deals. Its pooled shares do not describe all deals.
- A&O Shearman's 10.7% is the only share of all deals. It covers strategic buyers only (no private equity), 2005 to 2014, and likely counts antitrust-specific fees only.

**Conclusion for planning (superseded by D12; the sentence about 28% no longer holds).** Under our definition, the comparison rate is plausibly **between about 11% and about 29%**. Power is lowest at the high end. The kickoff's 28% sits near that high end, so the kickoff's table is a cautious basis for planning. We still label 28% as unsourced, and we report power across the range.

**Power across the sourced range** (Fisher's exact test, two-sided, alpha 0.05, unmatched groups, computed by Claude 2026-12-28). Group sizes follow the 1 defense to 2 comparison design:

| Comparison rate | True defense rate | 30 vs 60 | 50 vs 100 |
|---|---|---|---|
| 10.7% | 30% | 57% | 79% |
| 10.7% | 45% | 94% | about 100% |
| 17.4% | 30% | 24% | 38% |
| 17.4% | 45% | 75% | 93% |
| 29% | 30% | 4% | 4% |
| 29% | 45% | 29% | 46% |
| 29% | 60% | 79% | 94% |

How to read it: if comparison deals have the fee 29% of the time, 30 defense deals can reliably detect a defense rate of 60% but not one of 45%. Fisher's test is cautious, so where there is no real difference (29% vs 30%) the chance of a false alarm is below 5%. The real test is a permutation test within matched sets, and its power will be simulated after milestone 3.

---

## D7. Sealed test set

**Status:** PROPOSED

**Decision.** After milestone 3, code draws 20 defense deals with a seed committed before the draw. The owner labels them blind. Before the scored run, the SHA-256 hash of the label file is committed. The code refuses to run on sealed accession numbers except with a one-time `--sealed-run` flag.

**Why.** Committing the seed first means the owner cannot redraw until the set looks convenient. Committing the hash means the labels cannot change after agents run. The code lock stops accidental tuning on the test set.

**Alternatives considered.** Owner picks the 20 by hand. Rejected because hand-picking can favor easy deals.

**Consequences.** Development uses only MAUD and the trap cases (milestone 5).

---

## D8. MAUD mapping

**Status:** PROPOSED

**Decision.** Never join on `Filename (anon)`. Map each CSV row to one contract file by its longest quoted text spans, matched word for word after whitespace normalization, with company names as a second check. A test asserts the mapping is one to one and covers every file. The 153 rows for 152 contracts gap is investigated in milestone 2 and explained here.

**Why.** The kickoff reports 0 of 153 numbers matched (Cubic is `contract_79.pdf` in the CSV but `contract_41.txt` on disk). A join on that number would silently give every contract the wrong label. Long passages are used because short clauses repeat across contracts.

**Alternatives considered.** Join on company name only. Rejected as the main key because MAUD anonymizes some names and the same company can appear in more than one agreement.

**Consequences.** Milestone 2 must pass this test before any agent runs on MAUD.

**Results (2026-12-29, agent 1, code in `src/suits_of_armor/maud/`, output `data/derived/maud_mapping.csv`).**
- Confirmed: for the 152 rows that have a file, no `Filename (anon)` number equals its file number (0 of 152). Joining on it would mislabel every contract.
- **Why 153 rows for 152 files:**
  - 153 rows = 151 agreements with files + 1 extra row (Soliton and AbbVie labeled twice, rows 40 and 41, both mapping to `contract_127.txt`; they agree on the antitrust effort label) + 1 row with no file (Welbilt and Ali Group, row 124; no file in `data.zip` mentions either company).
  - 152 files = 151 distinct agreements + 1 duplicate copy (`contract_148.txt` and `contract_149.txt` are byte-identical, both Kimco and Weingarten).
- 151 rows map with high confidence by text. One row needed a documented override: Magellan Health and Centene (row 81) belongs to `contract_88.txt`, whose title page names both companies, but the file is cut off at page 30 (16,340 words) and has no efforts section, so text matching alone picked the wrong file.
- Label counts match the kickoff exactly (9, 37, 28, 21, 15, 12, 7, 19, 5 = 153). After the D2.4 mapping: `capped` 83, `best_efforts_no_cap` 37, `no_duty_to_divest` 19, `whatever_it_takes` 9, `unclear` 5.
- Cubic is `contract_79.pdf` in the CSV and `contract_41.txt` on disk. Perspecta is `contract_110.txt`.
- Median contract length 52,093 words (mean 55,017; range 16,340 to 156,415). Matches the kickoff's "about 52,000".

**D8a. How MAUD is counted for grading.** Status: PROPOSED (agent 1).
- Decision: grade `effort_level` on 150 agreements: Soliton counted once, Welbilt dropped (no text), Magellan dropped (its file has no efforts section).
- Why: the grader needs text that contains the clause, and counting one deal twice would inflate the score.
- Alternatives: grade all 153 rows. Rejected: it double-counts Soliton and two rows cannot be graded.
- Consequences: every MAUD effort score is stated as out of 150, with the three exclusions named.

**D8b. Matching thresholds.** Status: PROPOSED (agent 1).
- Decision: a match is `high` with at least 10 matched text pieces, at least half of the row's pieces, a margin of at least 5 over the runner-up file, at most 1 piece found only in the runner-up, and a passing company-name check. Otherwise it can be `high_name_separated`: margin of at least 1, at most 3 runner-up-only pieces, and a name token on the winner's title page that is not on the runner-up's. Anything else needs a written override.
- Why: agreements drafted from the same law-firm template share most of their text (two Nicolet deals, two Bonanza Creek deals), so the top score alone is not enough. It mapped Magellan to the wrong file.
- Alternatives: top score only. Rejected for that reason.
- Consequences: two overrides, each with written evidence in the code.

**D8c. Normalization for mapping.** Status: PROPOSED (agent 1). Whitespace only. Why: keeps matching word for word; lowercasing and quote changes were never needed.

---

## D9. Label sources

**Status:** PROPOSED

**Decision.** Each field has `<field>_label_source`: `human_blind`, `human_verified`, `agent_only`, or `maud_lawyer`. Only `human_blind` and `human_verified` count in findings.

**Why.** Readers must be able to tell which answers a person checked. Agent answers that nobody checked cannot support a finding.

**Consequences.** Every defense and comparison record needs a human check before release.

---

## D10. Models and cost

**Status:** PROPOSED

**Decision.** Model names in config. Every request and response cached on disk by a hash of the request. Hard cost cap of $5 per run by default. Any run expected to cost more needs the owner's approval first. The README reports whether the full firm beats one associate alone, on accuracy and cost.

**Why.** Caching makes reruns free and results repeatable. The cap and the approval rule come from the kickoff. Comparing with one associate alone tests whether the firm design is worth its cost.

**Consequences.** If the firm does not win, the README says so plainly.

---

## D11. Facts from the kickoff that are not yet verified

None of these go into the README until checked against the source. Full evidence for the 2026-12-29 checks is in `docs/fact_checks.md` (agent 5) and in D8 (agent 1).

Still not verified:
- The exact FTC filing date (January 25, 2022). Secondary sources only; the FTC page refused automated requests. "Late January 2022" is verified through Lockheed's release.
- Whether any other open, defense-specific merger terms dataset exists. None found as of 2026-12-29; four gated Hugging Face datasets could not be read. The README must say "none found as of" a date, not "first".

Verified 2026-12-29:
- Aerojet and Lockheed, 2020: $150,000,000 seller fee (section 8.3(b)); no buyer fee of any kind; section 5.9 is the efforts clause (5.9(g) gives Parent the unilateral right to decide whether to litigate); section 8.1 sets an Outside Date of December 21, 2021, extendable to March 21, 2022.
- Aerojet and L3Harris, 2022: $95.6 million seller fee (section 7.3(a)) and $406.3 million buyer fee on antitrust failure (section 7.3(b)). **Correction to the kickoff's pointer: the 2022 efforts clause is section 5.7, not 5.9.** The deal closed on July 28, 2023 (L3Harris release, SEC exhibit 99.1).
- Lockheed terminated on February 13, 2022, after the FTC sued "late last month" (Lockheed release).
- MAUD: 152 agreements, CC BY 4.0 (arXiv paper, Appendix A.1, and the Hugging Face card; the GitHub repo has no license file, so cite the paper). The deals closed in 2021 and are over $200 million.
- MAUD files: 153 rows, label counts, median about 52,000 words, Cubic and Perspecta identities (D8).
- Perspecta: "'Parent Termination Fee' means a cash amount equal to $242,534,936" (8.4(j)); triggers in 8.4(d) and (e) are Parent breach and Parent's failure to close only. So `buyer_fee_other_triggers_only`.
- Cubic: 7.02(c)(i) applies when "there exists an Antitrust Failure", and the definition requires that Parent "enters into a definitive agreement to effect the matter set forth on Section 5.06(c) of the Parent Disclosure Letter". So `conditional`. The other deal is described only in an unfiled disclosure letter. The definition also covers foreign investment review, which D2.1 does not count.
- Cubic amendment (Amendment No. 1, March 30, 2021, section 1.3(b)): the fee goes from $113,635,760 to $169,479,619. **New: section 1.4 also moves the Outside Date from November 7, 2021 to July 31, 2021, with a Company option to extend back to November 7, 2021.** Section 1.3(c) also replaces the antitrust trigger (D18).
- Lin and Ricks: "5,058 definitive merger agreements involving U.S. public company targets signed between 1996 and 2020."
- EDGAR full-text search covers 2001 onward, including exhibits (SEC FAQ).
- GitHub disables scheduled workflows in public repos after 60 days without repository activity (GitHub Docs).
- Cravath (Hall and Fiore): 15% (2020), 16% (2021), 22% (2022), and the sample definition, read at the source. The PDF cover says 2022 guide while the file name and Collins say 2023. Cravath counts antitrust-specific triggers only (see the D12 note).

Verified earlier:
- The exhibit numbering rules in D4.2 (2026-12-28).
- Wilson Sonsini and NERA reviewed "over 700 merger agreements from 2004-2019" (2026-12-28, see D6.1).
- The 15%, 16% and 22% rates cited in Dale Collins's 2026 class notes, page 38 (2026-12-28, see D12). The Cravath source itself was read on 2026-12-29 (above).
- The D12 power table, recomputed by `scripts/power_table.py` (2026-12-28).
- Withdrawn: the kickoff's 28% rate and its power table (D12).

---

## D12. Correction: the 28% comparison rate was wrong (2026-12-28)

**Status:** APPROVED by the owner on 2026-12-28. Supersedes D6.1. The question, the five fields, H1 and the test in D6 are unchanged.

**What was wrong.**
- The kickoff (section 6) planned power around a 28% comparison rate. The owner found that this number came from MAUD labels about **how hard the buyer must try to win approval** (`effort_level`), not about **whether the buyer pays if the deal is blocked** (`buyer_pays_if_blocked`). It measured a different field.
- It also used the wrong total: 132 contracts instead of 153 rows.
- Claude's note, not confirmed by the owner: 37 / 132 = 28.0%, and 37 is the count of "No limitation + reasonable best efforts" rows in the kickoff's MAUD table. That fits the owner's explanation.

**Why it matters.** The comparison rate drives every power number. A rate taken from a different field says nothing about how often buyers pay blocked-deal fees, so the old table could not guide the sample size. The real rate for our definition is **unknown**.

**What Claude had done with 28% before the correction.**
- Reproduced the old power table and wrote it into D6.1 (step 3 of the work log).
- Concluded in D6.1 that 28% sat near the high end of a sourced range (about 11% to 29%), so the old table was "a cautious basis for planning." **That conclusion is withdrawn.** The sourced figures in D6.1 (Wilson Sonsini and NERA, A&O Shearman) are still correctly quoted, but they are background, not a default.

**Did any sample size or decision rely on 28%?**
- No sample size has been set. No config, code or test used 28%. (Before this change the repo had no code, config or tests.)
- The "stop if fewer than 25 deals qualify" rule in milestone 3 comes from the kickoff. The kickoff does not say how 25 was chosen. **If it was based on the old power table, it should be revisited.** Question for the owner below.
- The 2 comparison deals per defense deal in D5 comes from the kickoff. It is not tied to 28%, but the pilot (below) may change it.
- `PROMPT.md` (the owner's private kickoff, not in the repo) still contains 28% and the old table. Claude did not edit it, because it is the owner's file.

**What changed.**
1. 28% is no longer a fact or a default anywhere in the repo. It appears only (a) inside the superseded D6.1 and old work-log entries, which are kept as a record, and (b) as one row of the new table, labeled as an assumption showing the range.
2. **New power table** (below). It replaces the D6.1 tables.
3. **A pilot step** is added to `PLAN.md` (milestone 3b) to estimate the comparison rate from our own definition before the sample size is chosen.

**New power table.** The defense rate needed for an 80% chance of detecting a difference. Two-sided Fisher's exact test, alpha 0.05, unmatched groups. "30 vs 60" means 30 defense deals and 60 comparison deals. **The comparison rates are assumptions, not findings.**

| Assumed comparison rate | 30 vs 30 | 30 vs 60 | 50 vs 50 |
|---|---|---|---|
| 15% | 52% | 44% | 42% |
| 22% | 60% | 53% | 51% |
| 28% | 67% | 60% | 57% |
| 40% | 78% | 72% | 69% |

How to read a cell: if comparison deals have the fee 22% of the time, then with 30 defense and 60 comparison deals we have an 80% chance of detecting the difference only if the true defense rate is 53% or more. Smaller real gaps would likely be missed.

**How the table was checked.** The owner supplied this table. Claude recomputed it with `scripts/power_table.py`, which computes power exactly (no simulation): it lists every outcome Fisher's test would reject and sums their binomial probabilities. It then scans the defense rate upward in 0.1 point steps until power reaches 80%. **All 12 cells match** the owner's table when the answer is rounded up to the smallest whole percent that reaches 80% power. The exact values are: 15% row 51.1, 43.7, 41.4; 22% row 59.9, 52.7, 50.4; 28% row 66.3, 59.4, 57.0; 40% row 78.0, 71.3, 69.0. Rounding to the nearest whole percent instead would differ by 1 point in 6 cells. Rounding up is the right choice, because rounding down would name a rate that falls just short of 80% power. Tests in `tests/test_power_table.py` check the Fisher p-values against SciPy's independent implementation, check that the false alarm rate is at most 5% when there is no real difference, and check the rounding.

**Source for the 15% and 22% rows.** Verified 2026-12-28 by extracting the text of the PDF: Dale Collins, "Unit 4. Allocating Antitrust Risk in Merger Agreements," Merger Antitrust Law class notes, Georgetown University Law Center, dated August 13, 2026, page 38 (appliedantitrust.com/000_Merger_antitrust_law2026/04_hertz_dollar_thrifty/Unit04ma_allocating_risk_class_notes2026.pdf). The text: "ARTFs appeared in over 22% of deals subject to 'heightened regulatory risk' in 2022, up significantly from 16% in 2021 and 15% in 2020." (ARTF means antitrust reverse termination fee, a fee the buyer pays the seller if antitrust approval fails.)
- Collins cites Richard Hall and Maurio A. Fiore, Cravath, Swaine & Moore LLP, "U.S. Regulatory Merger Control Regimes: Negotiating with Deal Delays in Mind" (2023), page 5. **Claude has not opened the Cravath report.** The figures are verified as Collins states them, not at their original source.
- Collins's footnote defines the Cravath sample: U.S. mergers of U.S. reporting companies (excluding REITs and debt-only issuers), deal value at least $100 million at signing, an HSR filing required, and an efforts clause in the agreement. 105 public deals in 2022, 120 in 2021, 68 in 2020, 110 in 2019. These made up 85% (2022) and 75% (2021) of all public U.S. deals.
- **Why this is a good anchor for us.** Despite the label "heightened regulatory risk," the Cravath sample is close to our comparison pool: U.S. public targets, $100 million and up, mostly all public deals. It is the closest match to our population found so far.
- **Remaining differences.** It covers 2019 to 2022 only, while our deals run 2010 to 2025. It counts deals with an ARTF, which may not draw the line between antitrust triggers and other triggers exactly as D2.1 and D2.2 do. It includes defense deals, which we separate out.
- The 28% and 40% rows have no source. They only show the range.
- **Note added 2026-12-29:** agent 5 opened the Cravath source. It confirms the figures and the sample, and it counts **antitrust-specific** fee triggers only. D2.1 also counts broad triggers that cover antitrust (for example, any "Regulatory Restraint"). So, for the same deals, our comparison rate should be equal to or higher than Cravath's, not lower. The 15% and 22% rows are best read as lower anchors.

**The pilot (milestone 3b).** Decided by the owner on 2026-12-28.
- Code picks 15 comparison deals using a saved random seed.
- The owner hand-labels `buyer_pays_if_blocked` for each.
- We report the share with a 95% interval. Claude proposes the Clopper-Pearson exact interval. Why: with 15 deals the usual normal approximation is unreliable, and Clopper-Pearson never claims more precision than the data give. The cost is that it runs slightly wide. For example, 3 of 15 (20%) gives an interval of about 4% to 48%. That width is expected, so the result is a rough guide only.
- We use it to choose the sample size, and record that choice in this file before full labeling.
- The defense vs comparison test is **not** run during the pilot.

**How the pilot fits the existing freeze rules (Claude's proposal, needs owner approval).**
- D6 says the test must be frozen before any labeling. The pilot is labeling, so **D6 is frozen before the pilot starts.** This changes only when D6 is frozen, not what it says.
- D5 says matching must be frozen before any comparison deal is labeled. Proposal: freeze all of D5 before the pilot **except** the number of comparison deals per defense deal, which is set after the pilot and recorded with a reason. Why: the defense deals are a full count, not a sample, so the only lever on sample size is how many comparison deals we match to each defense deal. Setting it after seeing only the comparison rate (never the defense rate) does not let the result steer the test.
- **Pool for the draw:** comparison-eligible deals (D5's pool rules) inside the signing windows of the defense deals found in milestone 3. Why: those are the deals the matching will later draw from, so the pilot rate describes the right population.
- **Reuse of pilot deals:** proposal: if a pilot deal is later picked by the matching code, its label is reused and marked `human_blind`, with a `pilot` flag. Why: the owner labeled it without agent help, so the label is valid, and relabeling wastes time. Each such reuse is listed in the findings.

**Consequences.**
- Sample size is chosen after the pilot, not before.
- Milestone 3b adds about 15 hand labels before milestone 4.
- The README power section will show this table, name its sources, and say the rates are assumptions.

---

## D13. Harvey (commercial legal AI) is not used

**Status:** APPROVED by the owner on 2026-12-29.

**Decision.** Harvey is not used anywhere in the project: not in the pipeline, not as a labeling aid, and not as a benchmark.

**Why.**
- Harvey sells to firms through custom per-seat quotes. No individual plan or public price list was found (third-party sources, 2026-12-28, not verified with Harvey), so using it would cost money.
- It is closed. Readers could not rerun its answers, which conflicts with the project's goal of a dataset anyone can check.
- Using it to help label would break blind labeling (D7). Inside the pipeline, it would add a second model provider beside Claude (D10).
- Its terms of use would need a legal review before publishing any of its outputs.

**Alternatives considered.** Using Harvey as an optional outside benchmark on the 20 sealed deals at milestone 6. Claude suggested this as the only reasonable use, if free access appeared. The owner chose to skip it.

**Consequences.** No change to scope. The firm vs one-associate comparison (D10) stays the only model comparison.

---

## D14. Secretary choices (EDGAR search and storage)

**Status:** PROPOSED (agent 2, 2026-12-29). Code: `src/suits_of_armor/secretary/`.

**D14a. Filing windows around the signing date.** 8-K: 3 days before to 15 days after. Proxy forms: 0 to 365 days after. Tender offer (SC TO-T): 0 to 120 days after.
- Why: an Item 1.01 8-K is due within four business days of signing; the margins catch late filers. Proxies and tender offers come later.
- Alternatives: wider windows (more requests and noise) or narrower ones (more misses).
- Consequences: an agreement filed outside a window is missed. The recall test in D4.1 should catch such misses.

**D14b. More proxy-like forms in the search.** DEFM14C, PREM14A, S-4, S-4/A and 424B3, with DEFM14A still first.
- Why: stock deals and deals approved by written consent carry the agreement in these forms, not in a DEFM14A.
- Alternatives: DEFM14A only, as D4.2 literally lists.
- Consequences: more documents to check, fewer misses.

**D14c. A candidate is keyed by target CIK plus signing date.**
- Why: D3 rule 7 counts each agreement once, and one target can sign two agreements (Aerojet). The accession number cannot be the key, because it is unknown before the agreement is found and differs when the same agreement is filed twice.
- Alternatives: key by accession number.
- Consequences: if a signing date is corrected later, a new row is added and checked by hand.

**D14d. Extra candidate log columns:** `buyer_cik`, `deal_value_usd`, `defense_revenue_share`, `found_by`, `status`.
- Why: `found_by` shows which search found each deal, which is needed to measure recall. The numbers are needed for the 10% and 50% sensitivity runs.
- Alternatives: keep everything in a free-text evidence column.
- Consequences: a wider CSV.

**D14e. Stored bytes are kept once**, in `data/cache/raw/<accession>/`, and not also in the HTTP cache.
- Why: two copies of every contract waste space and can drift. The `raw_filings` table records the SHA-256 of the stored bytes, so any change is caught.
- Consequences: skipping already-stored filings relies on `raw_filings`, not on the HTTP cache.

**Must be checked live before use:** the full-text search parameters and response fields, the submissions JSON layout, and the filing index page layout were written from documentation and tested only against hand-written fakes. The first live run should be a handful of requests to confirm them.

---

## D15. Record schema, quote check and loud checks

**Status:** PROPOSED (agent 3, 2026-12-29). Code: `src/suits_of_armor/schemas.py`, `quotes.py`, `checks.py`.

**D15a. Quote normalization.** Before comparing, both texts get: whitespace runs collapsed to one space; curly quotes made straight; invisible characters removed (soft hyphen, zero-width space and joiners, word joiner, byte order mark); HTML character references decoded. Nothing else: case, punctuation, hyphens and digits must match exactly. Matches are reported as offsets into the original text.
- Why: these four differences change how the same visible text is stored, not what it says. Anything looser (lowercasing, dropping punctuation) would let wrong quotes pass.
- Alternatives: whitespace only (agent 1 used this for MAUD mapping, which worked there because both sides came from the same files). Agent-written quotes may use other quote styles, so the quote check needs the extra steps.
- Consequences: HTML must be turned into text before checking. Removing invisible characters goes slightly beyond the rules first given to the agent and needs the owner's approval.

**D15b. A word hyphenated across a line break is not rejoined.** Why: rejoining means guessing whether the hyphen is part of the word ("non-appealable"). Consequences: a quote must keep the hyphen.

**D15c. A quote must be at least 20 characters after normalization.** Why: short strings such as "Termination Fee" or "$242,534,936" appear everywhere and prove nothing. Consequences: short facts are quoted inside their sentence.

**D15d. "Nothing found" answers** (`unclear`, `silent`, `no_buyer_fee`) may have an empty quote, but then the notes must say what was searched. Why: there is usually no sentence that proves something is absent. Alternatives: always require a quote, which is impossible for many deals.

**D15e. An escalated field has no value and must have notes.** Why: escalated fields are never guessed (kickoff section 3).

**D15f. Fee columns.** `buyer_fee_other_usd` may sit beside `yes` or `conditional` (a deal can have an antitrust fee and a separate fee for other triggers) and is forbidden with `no_buyer_fee`. `yes` or `conditional` without `buyer_fee_usd` is allowed only if `buyer_fee_notes` explains why (for example, the amount is in an unfiled schedule).

**D15g. `maud_lawyer` labels are not allowed in deal records.** Why: MAUD is practice data, not part of the defense or comparison sets.

**D15h. Defense revenue rules in the schema.** A defense record needs a defense revenue share of at least 25% plus evidence. An `ambiguous_usg` record may be below 25% but never counts in a finding. A comparison record needs a share under 10% and cannot be `ambiguous_usg`. Consequences: a `defense_revenue_share` column is required, which also supports the 10% and 50% sensitivity runs.

**D15i. Money is stored as an exact decimal.** Why: amounts are kept exactly as written, cents included.

**D15j. Exceptions to two loud checks need a written reason.** A fee above 20% of deal value fails unless its accession number is listed with a reason (real fees can be higher; Collins lists one of 39.8%). A MAUD file matched by more than one row fails unless a reason is given (needed for Soliton, D8).

**D15k. Extra record columns:** `target_name`, `target_cik`, `buyer_name`, `deal_value_is_enterprise_value`, `defense_revenue_share`, `defense_evidence_accession`, `extension_terms_section`, `amendments`. Why: the duplicate check, the D3 flags and the amendment check need them.

---

## D16. Statistics and matching details

**Status:** PROPOSED (agent 4, 2026-12-29). Code: `src/suits_of_armor/scoring/stats.py`, `matching.py`. Tested on synthetic data only.

**D16a. Missing labels in the primary test.** A comparison deal with a missing label (no value, `escalated`, `unclear`, or not human-checked) is dropped from its set. A set is dropped if its defense label is missing or no comparison label is left. Kept sets may have different sizes.
- Why: D9 says only human labels count, and the D6 statistic still works with sets of different sizes.
- Alternatives: drop any set with a missing label (wastes data), or count missing as 0 (biased).
- Consequences: the output lists every dropped set and dropped comparison.

**D16b. Every matched set counts equally** in the average, whatever its size. Why: D6 says to average across sets.

**D16c. p-value = (count of permuted |statistic| at least the observed |statistic| + 1) / (permutations + 1).** Why: the observed labeling is one of the possible ones, so p is never 0 and false alarms stay at or below 5%.

**D16d. Bootstrap interval: percentile method.** Why: simple, and D6 named no method. Alternatives: BCa (corrects bias and skew, harder to explain). Consequences: coverage may run a little under 95% with few sets; simulation gave 88% or more.

**D16e. Run-once lock on the primary test.** The function requires a frozen git commit hash (written into the output), `labels_final=True`, and an output file that does not exist yet (opened in create-only mode, so a second run fails). Consequences: rerunning means deleting the output, which must be reported as a deviation.

**D16f. 18 months is 548 days** (18 x 365.25 / 12, rounded up), so it uses the same day count as D5's 365 days.

**D16g. Seeded tie-breaks** give each pool deal one random rank from the seed after sorting by ID, so the result does not depend on input order.

**D16h. Pool exclusions:** deals in the 10% to 25% gap, at 25% or more, with unknown share, flagged `ambiguous_usg`, failing other D3 rules, or with no positive deal value. A share of exactly 10% is in the gap, because D5 says "less than 10%".

**D16i.** Clopper-Pearson returns exactly 0 for 0 of n and exactly 1 for n of n. Cohen's kappa returns "undefined" (NaN) when chance agreement is 100%, because reporting 1 or 0 would mislead.

**Open points for the owner:**
- `ambiguous_usg` deals are excluded from the comparison pool. They could instead qualify as comparisons if their total U.S. government revenue is under 10%.
- If even 18 months finds fewer comparison deals than needed, the matcher takes what exists and logs the shortfall.
- Matching defense deals in signing-date order can leave later deals with worse matches. This is what D5 says, but it is worth knowing.

---

## D17. Paralegal section finder choices

**Status:** PROPOSED (agent 6, 2026-12-29). Code: `src/suits_of_armor/paralegal/`. No model is used.

**D17a. Offsets are character positions in the file exactly as stored** (byte order mark and line endings kept). Why: `text[start:end]` must equal the extract, so every quote can be traced to the source bytes. Consequences: every module reads contracts with `paralegal.text.load_text`.

**D17b. Sections come from the longest run of headings with increasing numbers**, after filtering out table-of-contents lines. Why: it works without a contents page and naturally leaves out exhibits and amendments, whose numbering restarts. Alternatives: parse the contents page first (fails when it is missing or garbled). Consequences: a missed heading makes the section before it run long.

**D17c. Article-level fallback** when fewer than 10 numbered sections are found, with ids like "7.0" and a warning. Why: one MAUD file (contract 53) lost its section numbers in conversion.

**D17d. Packet rules.** Representations are skipped. Efforts sections are scored by antitrust or approval words times efforts mentions, with a bonus for a matching title (some efforts clauses never say "efforts"). All sections with "terminat" in the title. Fee sections by fee, payment or break-up wording. Definitions followed two levels deep. Why: plain rules that can be checked. The cheap-model ranking in the kickoff was not built, because it costs money and needs approval (D10).

**D17e. Amendments** count only when the title names the merger agreement. Lowercase mentions and signature lines are rejected. Definitions inside exhibits are ignored (a rights agreement does not define the merger agreement's terms).

**D17e, changed by Claude on 2026-12-29 after the trap tests:** a **definitions annex** is part of the agreement and its definitions are now included. Why: in Cubic, the fee amount and "Investment Screening Laws" are defined in Annex I, which the original rule skipped. The page footers inside it ("Annex I-3", "Annex I-4") were also read as 15 separate attachments. An annex counts as a definitions annex only if both its heading says so ("Defined Terms", "Definitions") and the main agreement points to it ("defined in Annex I", "meanings ascribed thereto in Annex A"). Requiring both keeps a charter or partnership agreement with its own definitions from being mixed in. Result on MAUD: 34 contracts (22%) keep their definitions in such an annex; all of them were being skipped before the fix. Every annex whose heading says "definitions" is now detected. Status: PROPOSED.

**D17f. Extra fee names:** "Termination Payment" and "Break-Up Fee" (used in MAUD contracts 5, 6, 23, 37).

**Coverage on all 152 MAUD files (a development measure: found, not checked for correctness):** numbered sections 151 (plus contract 53 by article fallback), efforts 152, termination 151, fee 150, definitions 152, amendment found in 15 files. Known misses: contract 88 is cut off (no termination or fee text, see D8); contract 30 calls its fee only "the Fee"; contract 124's efforts pick is wrong.

---

## D18. Finding: the Cubic amendment changes the trap answers (2026-12-29)

**Status:** APPROVED by the owner on 2026-12-29: option 2. The amended Cubic fee goes in the other-triggers column, and only antitrust blocks count. Implemented the same day: answer key `tests/fixtures/traps/maud_trap_gold.json`, tests `tests/test_traps.py`, updated fixtures in `tests/test_schemas.py` and `tests/test_checks.py`.

**What was found.** Agent 6 noticed it, and Claude confirmed it in `contract_41.txt`:
- **Original agreement.** Section 7.02(c) pays the Parent Termination Fee when "there exists an Antitrust Failure". That definition requires (a) that Parent "enters into a definitive agreement to effect the matter set forth on Section 5.06(c) of the Parent Disclosure Letter" and (b) an Outside Date or court-order termination tied to "the Antitrust Laws set forth on Section 6.01(b)(ii)(A) of the Company Disclosure Letter". That is antitrust plus an extra event: `conditional`, as the kickoff says.
- **Amendment No. 1 (March 30, 2021), section 1.3(c).** It replaces "and there exists an Antitrust Failure" with "and there exists a Regulatory Failure". The new definition ties the fee to "the Select Regulatory Laws", and "'Select Regulatory Laws' means the Investment Screening Laws set forth on Section 7.02(c) of the Company Disclosure Letter". "Investment Screening Laws" means laws "intended to screen, prohibit or regulate foreign investments on public interest or national security grounds". The amended trigger no longer mentions antitrust, and the extra "other deal" condition is gone.
- The same amendment raises the fee to $169,479,619 (section 1.3(b)) and moves the Outside Date to July 31, 2021, with an option for the Company to extend it back to November 7, 2021 (section 1.4). So `outside_date_initial` is 2021-07-31 and `outside_date_max` is 2021-11-07.

**Why it matters.** D2.3 says the answer reflects the agreement after all amendments, and D2.1 counts antitrust blocks only. Read together, the amended Cubic fee is owed when foreign investment review blocks the deal, not antitrust review. So:
- Trap 2 (`conditional`) is right for the **original** agreement only.
- For the **amended** agreement, the answer would be `buyer_fee_other_triggers_only`, with $169,479,619 in `buyer_fee_other_usd` and `buyer_fee_usd` null.
- Trap 3 (`buyer_fee_usd` = 169,479,619) would then be wrong as stated: the amount moves to `buyer_fee_other_usd`.
- The lists of which laws count sit in unfiled disclosure letters. So we cannot see exactly which antitrust laws the original covered, or which screening laws the amendment covers.

**Options.**
1. Keep the kickoff's traps as written (Cubic `conditional`, fee 169,479,619 in `buyer_fee_usd`). This conflicts with D2.1 and D2.3.
2. **Claude recommends:** relabel the amended Cubic as `buyer_fee_other_triggers_only` with `buyer_fee_other_usd` = 169,479,619. Keep two tests: one on the original text (expects `conditional`) and one on the amended text (expects `buyer_fee_other_triggers_only`). This is a stronger trap: an extractor that ignores the amendment gets the wrong answer.
3. Treat it as `unclear`, because the law lists are unfiled. Weaker: the definitions in the filed text are clear enough on the antitrust question.

**Consequences.** The schema fixtures were updated, and the README describes Cubic as found in the text, not as the kickoff described it.

**How the traps are tested (implemented 2026-12-29).**
- An answer key lists, for each trap, the expected answer and the exact quotes that prove it, each tagged with where it must appear: the agreement body, its definitions annex, or the amendment. Think of a teacher's marked answer sheet that also shows the working, so the key itself can be checked.
- `test_trap_cubic_original_trigger_is_antitrust_plus_an_extra_event`: on the agreement as first signed, section 7.02(c) holds the Antitrust Failure trigger and the extra-deal condition. Expected: `conditional`, $113,635,760.
- `test_trap_cubic_amendment_replaces_the_antitrust_trigger`: the amendment swaps the trigger for one tied to investment screening laws, raises the fee, and the restated trigger never mentions antitrust laws. Expected: `buyer_fee_other_triggers_only`, $169,479,619 in `buyer_fee_other_usd`.
- A third test checks every quote in the key against the contract text, in the stated part. Milestone 5 will score the extraction agents against this key.
- Why build it this way: a trap test that only checks the expected label could pass even if the label were misread. Tying every label to quotes that code finds in the text means a misreading of the key itself makes the test fail.

---

## Open questions for the owner

Answered on 2026-12-29: D18 (amended Cubic goes in the other-triggers column; antitrust blocks only).

Answered on 2026-12-28: D3 wording, `ambiguous_usg` and the merger-of-equals rule (approved); D4.2 (Option C); D5 cutoff (under 10% with a gap); D6.1 (approved, then superseded by D12); D12 correction and pilot (decided by the owner); D13 Harvey not used (2026-12-29).

Still open:
1. **D5:** matching steps 1 to 5 (365-day window, closest log deal value, tie-breaks, no replacement, widen to 18 months if needed).
2. **D12 pilot:** freeze D6 before the pilot; set the comparison ratio after the pilot; draw from deals in the defense windows; reuse pilot labels; Clopper-Pearson interval.
3. **Milestone 3 stop rule:** was "stop if fewer than 25 deals qualify" based on the old power table?
4. **D8a:** grade MAUD `effort_level` on 150 agreements (Soliton once, Welbilt and Magellan dropped).
5. **D14 to D16:** the agents' proposed choices for the Secretary, the schema and quote check, and the statistics. In particular: D15a (removing invisible characters in the quote check) and the D16 question of whether `ambiguous_usg` deals can be comparison deals.
6. **D17:** the Paralegal's proposed choices, including the definitions-annex fix.
7. **Live SEC access:** set `SEC_USER_AGENT` in `.env` (a name and email) so the Secretary's formats can be checked with a handful of requests and milestone 3 can start.
8. **D1, D2.3 to D2.6, D4.1, D6, D7, D9, D10:** still PROPOSED.
