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

**Status:** APPROVED by the owner on 2026-12-28 (wording and the `ambiguous_usg` handling). The merger-of-equals rule below is still PROPOSED. The whole entry becomes FROZEN at the start of milestone 3, before any candidate is collected, by recording the commit hash here.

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
- **Merger of equals.** Still PROPOSED. Proposal: the target is the company whose shareholders own less than 50% of the combined company, or whose stock is cancelled. If unclear, log both and decide by hand.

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

**Status:** APPROVED by the owner on 2026-12-28 (treat 28% as a guess, search for a published rate, report power across a range).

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

**Conclusion for planning.** Under our definition, the comparison rate is plausibly **between about 11% and about 29%**. Power is lowest at the high end. The kickoff's 28% sits near that high end, so the kickoff's table is a cautious basis for planning. We still label 28% as unsourced, and we report power across the range.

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

None of these go into the README until checked against the source.

- Aerojet 2020 deal: $150,000,000 seller fee, no buyer antitrust fee, sections 5.9, 8.1, 8.3.
- Aerojet 2022 deal: $95.6 million seller fee, $406.3 million buyer fee, and the outcome.
- FTC suit in January 2022 and Lockheed termination in February 2022.
- MAUD: 152 agreements, median about 52,000 words, the label counts, 153 rows.
- Perspecta (`contract_110.txt`, 8.4(d) and (e)), $242,534,936 buyer fee.
- Cubic (`contract_41.txt`, 7.02(c)), the Antitrust Failure definition, the amendment from $113,635,760 to $169,479,619, and Cubic as `contract_79.pdf` in the CSV.
- Lin and Ricks, 5,058 agreements.
- EDGAR full-text search coverage from 2001.
- GitHub pausing scheduled workflows in inactive public repos.
- The 28% comparison rate (see D6.1).

Verified so far:
- The exhibit numbering rules in D4.2 (2026-12-28).
- Wilson Sonsini and NERA reviewed "over 700 merger agreements from 2004-2019" (2026-12-28, see D6.1).
- The kickoff's power table follows from a 28% rate under Fisher's exact test (2026-12-28). The 28% itself is still unsourced.

---

## Open questions for the owner

Answered on 2026-12-28: D3 wording and `ambiguous_usg` (approved), D4.2 (Option C), D5 cutoff (under 10% with a gap), D6.1 (approved).

Still open:
1. **D3:** the merger-of-equals rule (target = side whose shareholders get under 50%, or whose stock is cancelled).
2. **D5:** matching steps 1 to 5 (365-day window, closest log deal value, tie-breaks, no replacement, widen to 18 months if needed).
3. **D1, D2.3 to D2.6, D4.1, D6, D7 to D10:** still PROPOSED. D6 must be frozen before milestone 4.
