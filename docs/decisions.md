# Decisions

This file records every choice that could change a result. Each entry has a status:

- **PROPOSED**: written by Claude, waiting for the managing partner (the project owner).
- **APPROVED**: the owner agreed. It can still change, but the change is logged here with a date and a reason.
- **FROZEN**: locked before the data it governs was collected or labeled. Changing it after freezing must be reported in the README as a deviation.

Dates are written as YYYY-MM-DD. Nothing in this file is a finding.

---

## D1. Sources and licenses

Status: PROPOSED

- **MAUD** (Wang et al., arXiv 2301.00876), CC BY 4.0. Used only for practice and to grade `effort_level`. Files come from the GitHub copy (`data.zip`), because the label we need is in `data/raw/main.csv`.
- **SEC EDGAR** filings are U.S. government records. We publish links, accession numbers and short quotes, not full contract text.
- **Our code** is MIT. **Our dataset** (`defense-merger-terms`) is CC BY 4.0.
- EDGAR requests send a User-Agent built from the env var `SEC_USER_AGENT`. The client limits itself to 5 requests per second, half the SEC limit of 10.

## D2. What the five fields mean

Status: PROPOSED

Every non-null answer needs an exact quote and a section number. If no sentence supports an answer, the answer is `unclear` (or `silent` for `must_litigate`).

### D2.1 What "the government blocks the deal" means

This decides the primary field, so it needs a firm rule.

**Proposal:** a deal is "blocked" when the agreement can be terminated because a required government approval was not obtained or a government order stops the deal. This covers:

- antitrust review (HSR Act waiting period, FTC, DOJ, foreign competition authorities), and
- national security and foreign investment review (CFIUS and foreign equivalents), and
- any other government approval the agreement lists as a closing condition.

We record which approval types the fee covers in an extra column, `block_regimes` (for example `antitrust`, `cfius`, `other`). The headline counts all regimes. A sensitivity check counts antitrust only.

**Why:** in defense, a foreign buyer may face CFIUS review, which can matter as much as antitrust. Counting antitrust only would miss that.

**Open question for the owner:** keep all regimes in the headline, or antitrust only?

### D2.2 `buyer_pays_if_blocked`: where `yes` ends and `conditional` starts

- `yes`: the buyer owes a fee when the deal is terminated because of a block (D2.1), and the only extra requirements are **standard qualifiers**. Standard qualifiers are: the seller did not cause the failure by its own breach, and the other closing conditions were met or could have been met.
- `conditional`: the fee also needs some **additional event** that is not a standard qualifier. Examples: the buyer must also have signed a specific other deal (Cubic, trap 2), the block must come from one named agency only, or the block must involve a specific remedy.
- `buyer_fee_other_triggers_only`: a buyer fee exists, but no trigger is a block. Example: Perspecta (trap 1), where the triggers are buyer breach and failure to close.
- `no_buyer_fee`: no fee is payable by the buyer to the seller.

A deal can have both a block trigger and other triggers. The block trigger decides the value.

### D2.3 `buyer_fee_usd`

- The fee payable on the block trigger, in U.S. dollars, after all amendments filed before closing or termination.
- If the fee has tiers (for example, it rises over time), record the highest tier in this column and describe the tiers in `buyer_fee_notes`.
- `null` when `buyer_pays_if_blocked` is `no_buyer_fee`. When it is `buyer_fee_other_triggers_only`, record the other-trigger fee in `buyer_fee_other_usd` and leave `buyer_fee_usd` null.

### D2.4 `effort_level`

| Value | Meaning |
|---|---|
| `whatever_it_takes` | The buyer must accept any divestiture or condition the government demands ("hell or high water"). |
| `best_efforts_no_cap` | A best or reasonable best efforts duty with no stated limit on remedies. |
| `capped` | The buyer must offer remedies only up to a stated limit (dollars, a materiality test, a list of assets, a material adverse effect). |
| `no_duty_to_divest` | The buyer has no obligation to divest or accept conditions. |
| `unclear` | The limit is in an unfiled schedule, or the text cannot be classified. |

### D2.5 `must_litigate`

`yes` (must contest a government suit or order), `no` (expressly not required), `buyer_decides` (the buyer controls whether to litigate), `silent` (the agreement says nothing).

### D2.6 `deadline`

Stored as separate columns: `outside_date_initial`, `extension_terms` (quote), `outside_date_max` (latest possible date after all extensions), `extension_needs_regulatory_pending` (true or false). A date written as "12 months after the date of this Agreement" is converted to a calendar date, and the conversion is logged.

## D3. What counts as a defense deal

Status: PROPOSED. Must be FROZEN before milestone 3 collection starts.

**Proposed wording:**

> A deal is in the defense set if all of the following hold.
>
> 1. **Public U.S. target.** On the signing date, the target files annual reports on Form 10-K with the SEC and its common stock is listed on the NYSE, Nasdaq or NYSE American.
> 2. **Whole company.** The agreement is for the acquisition of the whole target company (by merger, tender offer followed by a merger, or a merger of equals). Sales of a division or a group of assets are excluded.
> 3. **Signing date.** The agreement is dated from 2010-01-01 to 2025-12-31, inclusive. If an agreement is amended and restated, the date of the original agreement counts.
> 4. **Deal value.** The deal value is at least $100 million in nominal dollars. Deal value is the equity value stated in the announcement press release or the 8-K. If only an enterprise value is stated, that is used and flagged.
> 5. **Defense revenue.** The target's last Form 10-K filed before the signing date states that at least 25% of its revenue for that fiscal year came from defense customers. Defense customers are: the U.S. Department of Defense and its military departments and agencies; prime contractors or higher-tier subcontractors, where the 10-K says the end customer is the Department of Defense; and foreign military sales made through the U.S. government. NASA, the Department of Homeland Security, the Department of Energy and the intelligence community count only when the 10-K groups them inside a defense figure it reports.
> 6. **Not a SPAC.** Mergers where either party is a special purpose acquisition company are excluded.
> 7. **Every agreement counts once.** Terminated deals stay in. If the same target signed two separate agreements (as Aerojet Rocketdyne did in 2020 and 2022), each agreement is its own record.

**Edge cases that need an owner decision:**

- **"U.S. government" without a breakdown.** Many contractors report "U.S. government" revenue and do not split out defense. Proposal: these fail rule 5 but are logged as `ambiguous_usg` with the reported share. We report how the headline changes if they are included.
- **Merger of equals** (for example, two defense firms combine). Proposal: the target is the company whose shareholders end up with less than 50% of the combined company, or whose stock is cancelled. If that is unclear, log both and decide by hand.
- **Exhibit number.** The kickoff says exhibit 2.1. Some agreements are filed as exhibit 2.2, 10.1, or as an annex to the proxy statement (DEFM14A). Proposal: search 2.1 first, then accept these, and log which exhibit was used.

**Sensitivity runs (not the headline):** defense revenue cutoff at 10% and 50%.

## D4. How candidates are found and logged

Status: PROPOSED

The goal is every qualifying deal, not a sample. Search is wide first, then filtered by rules in D3.

1. **Wide search** (any of these makes a candidate):
   - EDGAR full-text search for merger agreement exhibits from 2010 to 2025, filed by companies in defense-related SIC codes (for example 3721, 3724, 3728, 3760, 3761, 3812, 3795, 3489, 3663, 7373, 8711).
   - EDGAR full-text search of 10-K filings for phrases such as "Department of Defense" near "% of our revenue", then a check for a merger agreement filed by that company within the period.
   - A hand list of known defense deals (from press coverage) used only to **test recall** of the search. Any hand-list deal the search misses is a bug to fix, and the miss is logged.
2. **Filter** each candidate against D3, rule by rule, with code where possible.
3. **Log** every candidate in `data/candidates/candidates_log.csv` with: target name and CIK, buyer, signing date, accession number, each rule's pass or fail, the evidence for the decision, and a rejection reason. Rejected candidates are never deleted.

The defense revenue rule (D3.5) needs reading a 10-K. The plan is: code finds candidate sentences with a percentage near defense terms, and the owner confirms each one. No model decides inclusion on its own.

## D5. How comparison deals are matched

Status: PROPOSED. Must be FROZEN before any comparison deal is labeled.

> For each defense deal, code picks two comparison deals from the pool of deals that meet D3 rules 1, 2, 4, 6 and 7, and whose target's last 10-K shows **less than 10%** of revenue from defense customers.
>
> 1. The comparison deal's signing date is within 365 days of the defense deal's signing date (before or after).
> 2. Among those, pick the two whose deal value is closest to the defense deal's value on a log scale.
> 3. Ties are broken by the closer signing date, then by a fixed random seed (`MATCH_SEED`, stored in config).
> 4. Matching is without replacement. Defense deals are processed from earliest signing date to latest.
> 5. If fewer than two deals qualify, the window widens to 18 months and the widening is logged.

**Why the gap from 10% to 25%:** a target with 15% defense revenue is not clearly either kind. Leaving that band out keeps the two groups distinct. These deals are logged but not used in the primary test.

**Practical issue:** this needs a pool of non-defense public deals with known deal values. Building that pool for 16 years is large. The plan is to build it only within each defense deal's window, which keeps it small.

## D6. The one primary test (pre-registered)

Status: PROPOSED. Must be FROZEN before any labeling (milestone 4).

- **H1:** the share of deals with `buyer_pays_if_blocked` equal to `yes` or `conditional` differs between defense deals and comparison deals.
- **Unit:** one agreement. Only records whose primary field is `human_blind` or `human_verified` count.
- **Statistic:** the defense share minus the comparison share, computed within matched sets and averaged across sets.
- **Test:** two-sided permutation test that shuffles the defense or comparison label **within each matched set**. 100,000 permutations, fixed seed. Alpha 0.05. Run once, after all labels are final.
- **Interval:** 95% interval from a bootstrap that resamples whole matched sets (10,000 resamples).
- **Wording rule:** if p is 0.05 or more, write "no difference detected with this sample", never "there is no difference".
- **Everything else is exploratory** and is labeled that way: other fields, fee size, the 10% and 50% cutoffs, antitrust-only blocks.

**Headline (Level 1):** "X of N defense deals made the buyer pay if the government blocked the deal." We report `yes` and `conditional` separately and combined.

### D6.1 Power

The kickoff gave a power table assuming a 28% comparison rate. On 2026-12-28 Claude reproduced it exactly with **Fisher's exact test** (two-sided, alpha 0.05, unmatched groups):

| True defense rate | 30 vs 30 | 30 vs 60 | 50 vs 50 |
|---|---|---|---|
| 45% | 19% | 32% | 35% |
| 60% | 63% | 82% | 88% |
| 70% | 88% | 97% | 99% |

A two-proportion z-test gives higher numbers (for example 27% instead of 19% in the top left). Fisher's test is the more cautious one, so we keep its numbers for planning.

The real design is matched sets of 1 defense and 2 comparison deals with a permutation test. After milestone 3 gives the real count, power is rerun by simulation for that exact design. **The 28% comparison rate is an assumption with no source yet.** It should be replaced by a cited figure (for example from the Wilson Sonsini and NERA study) or marked as a guess.

## D7. Sealed test set

Status: PROPOSED

- After milestone 3, code picks 20 defense deals with a fixed seed (`SEALED_SEED`, committed before the draw).
- The owner labels them blind (milestone 4) before any agent runs on them.
- Before the scored run, we commit a SHA-256 hash of the sealed label file. The file is checked against this hash at scoring time.
- Agents are never developed or tuned on these 20 deals. The code refuses to run on sealed accession numbers unless the `--sealed-run` flag is set, and that flag can be used once.

## D8. MAUD mapping

Status: PROPOSED

- The `Filename (anon)` numbers in `data/raw/main.csv` do not match the files in `data/contracts/` (the kickoff reports 0 of 153 matched). We never join on that number.
- We join by long clause text: for each CSV row, take its longest quoted text spans and find the single contract file that contains them word for word after whitespace normalization. Company names are a second check.
- A test asserts that the mapping is one to one and covers every contract file. Any row with zero or several matches fails the test.
- The 153 rows for 152 contracts gap is investigated in milestone 2, and the answer is written here.

MAUD can grade only `effort_level`. The kickoff's mapping table from MAUD labels to our values is used as written, pending a check of the row counts in milestone 2.

## D9. Label sources

Status: PROPOSED

Each field has `<field>_label_source`, one of:

- `human_blind`: the owner labeled it without seeing any agent answer.
- `human_verified`: the owner checked an agent answer against its quote in the source and accepted or corrected it.
- `agent_only`: no human has checked it. Never counts in a finding.
- `maud_lawyer`: from MAUD's labels.

## D10. Models and cost

Status: PROPOSED

- Model names live in config, not in code.
- Every model request and response is cached on disk, keyed by a hash of the request, so reruns are free.
- A hard cost cap stops the run. Default cap is $5 per run. Any run expected to cost more needs the owner's approval first.
- The project reports whether the full firm beats one associate working alone, on accuracy and cost. If it does not, the README says so.

## D11. Facts from the kickoff that are not yet verified

None of these go into the README until checked against the source:

- Aerojet 2020 deal: $150,000,000 seller fee, no buyer antitrust fee, sections 5.9, 8.1, 8.3.
- Aerojet 2022 deal: $95.6 million seller fee, $406.3 million buyer fee. Outcome of the L3Harris deal.
- FTC suit in January 2022 and Lockheed termination in February 2022.
- MAUD: 152 agreements, median length about 52,000 words, label counts in D8, 153 rows.
- Perspecta (`contract_110.txt`, 8.4(d) and (e)), $242,534,936 buyer fee.
- Cubic (`contract_41.txt`, 7.02(c)), Antitrust Failure definition, amendment from $113,635,760 to $169,479,619. Cubic as `contract_79.pdf` in the CSV.
- Lin and Ricks, "How Deals Die", 5,058 agreements. Wilson Sonsini and NERA study, over 700 agreements.
- EDGAR full-text search coverage from 2001.
- GitHub pauses scheduled workflows in inactive public repos.

## Open questions for the owner

1. D2.1: should the headline count CFIUS and other approvals, or antitrust only?
2. D2.2: do you accept the "standard qualifiers" rule for `yes` vs `conditional`?
3. D3: do you approve the defense rule wording, including the `ambiguous_usg` handling and the merger-of-equals rule?
4. D3: may we accept exhibits other than 2.1 (2.2, 10.1, proxy annex)?
5. D5: do you approve the comparison pool cutoff of under 10% defense revenue?
6. D6.1: is there a source for the 28% comparison rate?
