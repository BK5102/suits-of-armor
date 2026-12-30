# Plan

This plan follows the eight milestones in the kickoff. Work stops for the owner's approval at the end of each one. Choices that could change a result live in `docs/decisions.md`. Every action and its reason is logged in `docs/worklog.md`.

## The question

When the government objects to a defense merger, what does the contract make the buyer do, and who pays if the deal falls apart?

## What we will build

1. **`defense-merger-terms`**: an open dataset of every qualifying defense merger agreement from 2010 to 2025, plus matched comparison deals. Each answer has a section number and an exact quote, and a label source.
2. **The firm**: an agent pipeline that drafts those answers, so the owner checks quotes instead of reading 50,000-word contracts from scratch.
3. **Two findings**: a counted fact (X of N defense deals) and one pre-registered test against matched deals.

The dataset is the contribution. The agents are a tool for building it. If the full firm does not beat one associate alone, we say so.

## Milestones

### 1. Plan (this milestone)

Deliverables: `PLAN.md`, `CLAUDE.md`, `docs/decisions.md`, `docs/worklog.md`, `.gitignore`, `.env.example`. No pipeline code.

Done when: the owner has answered the open questions at the end of `docs/decisions.md`.

### 2. MAUD mapping

- Download MAUD `data.zip` from GitHub into `data/external/maud/` (not committed).
- Load `data/raw/main.csv` and the contract text files.
- Map each CSV row to one contract file by long clause text, with company names as a second check (decision D8). Never join on the `Filename (anon)` number.
- Find out why there are 153 rows for 152 contracts, and record the answer in D8.
- Check the kickoff's label counts against the CSV.
- Tests: the mapping is one to one and covers every file; Cubic maps to `contract_41.txt`; no row maps to more than one file.

Done when: the one-to-one test passes and the 153 vs 152 gap is explained.

### 3. Can this work? (count the defense deals)

- Owner freezes D3 (defense rule) first.
- Build the Secretary: EDGAR client with User-Agent from env, rate limit, cache, and an incremental store keyed by accession number.
- Run the wide search in D4.1 and log every candidate, kept or rejected, with the reason.
- For each qualifying deal, locate the agreement wherever it was filed (D4.2, Option C: target 8-K exhibit 2.x, buyer 8-K, exhibit 10.x or 99.x, proxy Annex A, tender offer exhibit), keep one copy, and record `source_form` and `exhibit_number`.
- Test recall against a hand list of known defense deals. Each miss is investigated.
- Owner confirms every defense revenue decision from the 10-K sentence.
- Do not rerun power yet. Power waits for the pilot (milestone 3b), because the comparison rate is unknown (D12).
- **If fewer than 25 deals qualify, stop.** The owner decides whether to widen the dates or the revenue rule, and the reason is written in `docs/decisions.md` before any labeling.

Done when: we have a frozen count N and a full candidate log.

### 3b. Pilot: estimate the comparison rate (added 2026-12-28, see D12)

Why: the real share of comparison deals where the buyer pays if antitrust review blocks the deal is unknown. The 28% in the kickoff was wrong (D12). Sample size should rest on our own definition, measured on a small pilot.

- Before the pilot: owner freezes D6 (the primary test) and D5 except the number of comparison deals per defense deal (D12 explains why).
- Code builds the comparison-eligible pool (D5 pool rules) inside the signing windows of the defense deals from milestone 3.
- Code picks 15 comparison deals from that pool using a saved random seed. The seed is committed before the draw.
- Owner hand-labels `buyer_pays_if_blocked` for each one, with quote and section, without agent help.
- Report the share with a 95% interval (Clopper-Pearson exact, proposed in D12). With 15 deals it will be wide (3 of 15 gives about 4% to 48%), so treat it as a rough guide.
- Rerun power with `scripts/power_table.py` using the pilot rate and its interval ends, then by simulation for the real matched design.
- Choose the sample size (the number of comparison deals per defense deal) and record the choice and the reason in `docs/decisions.md` before full labeling.
- Do not run the defense vs comparison test during the pilot.

Done when: the pilot rate, its interval and the sample size choice are recorded.

### 4. Blind labels

- Owner freezes the rest of D5 if anything is still open. D6 is already frozen (milestone 3b).
- Code draws the 20 sealed deals with a committed seed (D7).
- Build the review tool: a command-line tool that shows one field at a time with its source link, saves the answer, and in blind mode never shows an agent answer.
- Write `docs/hand_check_guide.md` (search terms, fee tracing, proof rules, self-check, second labeler).
- Owner labels the 20 sealed deals. Commit the SHA-256 hash of the label file.

Done when: 20 sealed labels exist and their hash is committed.

### 5. The firm

- **Paralegal**: keyword and section search to pull efforts, termination, fees, definitions and amendments. A cheap model only to rank or trim sections.
- **Associates A and B**: each fills the five fields separately. Neither sees the other.
- **Senior partner**: reads both answers and their quotes, challenges weak ones, settles disagreements, or marks the field `escalated`.
- **Quote check in code**: every quote must appear word for word in the source after whitespace normalization. A failed check is a hard error.
- Every step is logged so any answer can be traced back to the contract text.
- Develop and score only on MAUD (for `effort_level`) and the three trap cases (Perspecta, Cubic trigger, Cubic amendment). Never on sealed deals.
- Measure accuracy and cost for the full firm and for one associate alone.

Done when: the trap tests pass and MAUD scores are recorded as development results, not findings.

### 6. Sealed run

- Lock the code at a tagged commit.
- Run the firm and one associate alone on the 20 sealed deals, once.
- Score against the blind labels. Write the result in `docs/findings.md`, including if the firm loses.

### 7. Full labels

- Run the Secretary to collect all defense deals and code-matched comparison deals (D5).
- Agents draft all five fields. Owner verifies every record against its quote (`human_verified`).
- Reuse pilot labels for any pilot deal the matching code picks (marked `human_blind` with a `pilot` flag, D12).
- Owner relabels 10 sealed deals at least a week later (Cohen's kappa). Ask a law student or lawyer to label 10. If nobody does, list it as a limit.

### 8. Finding and release

- Run the primary test once (D6). Write `docs/findings.md` and the README finding.
- Run sensitivity checks (10% and 50% cutoffs, antitrust only) labeled as exploratory.
- Write `docs/data_card.md`. Publish `defense-merger-terms` on Hugging Face with `defense` and `comparison` configs.
- Verify every fact in the README against its source (list in D11).

## Architecture

- Python 3.12, `uv`, DuckDB, Pydantic, pytest, GitHub Actions.
- **Data layers** (DuckDB tables): `raw_filings` (untouched, with accession number and SHA-256), `sections`, `agent_answers`, `human_labels`, `release`.
- **Incremental**: any accession number already in `raw_filings` is skipped.
- **Loud checks** (each one fails the run): missing quote, quote not in source, unmapped MAUD contract, duplicate deal, fee above 20% of deal value, amendment found but not read.
- **Weekly job**: a scheduled GitHub Action looks for new agreements and opens a pull request with candidates. Nothing is released without the owner's approval. GitHub disables scheduled workflows in public repos after a period of no activity, so this needs a check.
- **Models**: Claude through the Anthropic API. Model names in config. Responses cached so reruns are free. Hard cost cap. Ask before any run expected to cost more than $5.

```
README.md  LICENSE (MIT, code)  LICENSE-DATA (CC BY 4.0)  CITATION.cff
CLAUDE.md  PLAN.md  .env.example
docs/      decisions.md, hand_check_guide.md, findings.md, data_card.md
src/suits_of_armor/   secretary, paralegal, associates, partner, review, scoring
scripts/  power_table.py (planning power table, D12)
data/      candidates/, labels/, release/   (no full contract text)
tests/
```

## Named test cases (from the kickoff, to be verified first)

1. **Perspecta, buyer fee with no block trigger** (`contract_110.txt`, 8.4(d) and (e)): expect `buyer_fee_other_triggers_only`.
2. **Cubic, narrow trigger** (`contract_41.txt`, 7.02(c)): expect `conditional`.
3. **Cubic, amendment** (same file): expect `buyer_fee_usd` of 169,479,619, not 113,635,760.

## Risks

- **Too few deals.** The whole project depends on N. Milestone 3 counts before any agent or label work.
- **Unknown comparison rate.** Power depends on it, and the kickoff's 28% was wrong (D12). The pilot (milestone 3b) estimates it, but 15 deals give only a rough guide.
- **Defense revenue is hard to measure.** Many 10-Ks report "U.S. government" revenue with no defense split. See D3.
- **The comparison pool is large to build.** D5 limits it to each defense deal's window.
- **The defense revenue check is slow.** It needs a human to confirm each 10-K sentence.
- **Model memory.** Models may have seen MAUD or these filings in training. The sealed set is the fairer check.
- **One labeler.** The labels are the owner's. A second labeler is planned but not guaranteed.

## Related work to check before writing the README

- MAUD (Wang et al., arXiv 2301.00876).
- Lin and Ricks, "How Deals Die" (University of Chicago Law Review).
- Wilson Sonsini and NERA, antitrust risk-shifting terms.
- Search for any existing open, defense-specific merger terms dataset before claiming to be first.

## Out of scope

A PyPI package and a web app.
