# suits-of-armor

Law-firm-style AI agents read defense merger agreements to answer one question: if the government objects to the deal, what must the buyer do, and who pays if it dies? Open dataset with hand-checked labels.

> **The question:** When antitrust regulators object to a defense merger, what does the contract make the buyer do, and who pays if the deal falls apart?

**Status (2026-12-29):** milestones 1 (plan) and 2 (MAUD mapping) are done. The core pipeline code is built and tested (245 tests, all passing). The defense deal count (milestone 3) starts next. **The headline finding is not yet available.** Nothing below is presented as a finding until it is one.

---

## Contents

1. [Where the idea came from](#1-where-the-idea-came-from)
2. [The problem](#2-the-problem)
3. [The investigative question](#3-the-investigative-question)
4. [The data](#4-the-data)
5. [Methods](#5-methods)
6. [The solution: a law firm made of code](#6-the-solution-a-law-firm-made-of-code)
7. [Limitations](#7-limitations)
8. [Results so far](#8-results-so-far)
9. [Quickstart](#9-quickstart)
10. [License, citation and related work](#10-license-citation-and-related-work)

---

## 1. Where the idea came from

I have been watching *Suits* lately. It became my current TV obsession, and I wanted to turn that into a fun data project with a law firm's structure: associates who read, partners who challenge, and one person who signs off.

The show is why I looked at merger agreements. It is not why the project exists. Merger review really is split between people who read and people who check, the documents really are long, and in defense the cost of a blocked deal is real. If the theme were removed, the question would still be worth answering.

The name: *suits* (lawyers), *armor* (defense), and a contract is the seller's armor if a deal falls apart.

This project is not affiliated with or endorsed by the show or its owners.

---

## 2. The problem

**When one company agrees to buy another, the government can object, and the deal can die.** Review can take a year or more. The company being sold carries most of the damage: distracted staff, nervous customers, and a public failure.

The merger agreement decides in advance how that risk is shared. Think of it as a **prenup for companies**: it is signed before anything goes wrong, and it says who owes what if the marriage never happens. Two clauses matter most:

- **How hard the buyer must fight for approval** (the "efforts" clause). At one extreme, the buyer must do whatever regulators demand, even sell off parts of itself. This is called "hell or high water." At the other extreme, the buyer can walk away rather than give up anything.
- **Whether the buyer pays if the deal is blocked** (a "reverse termination fee"). It works like a **forfeited deposit**: if the buyer cannot get the deal approved, it pays the seller for the trouble.

**Why defense?** There are few suppliers, and the government is both the regulator and the main customer. A blocked defense deal can leave a key supplier weakened and alone.

**Why is this hard to answer?** The answers are public but buried. In MAUD, a public set of 152 merger agreements, the median agreement is **52,093 words** (measured in this project), about the length of a short novel. The answer is usually split across an efforts section, a termination section, a definitions annex, and sometimes a later amendment that changes everything.

### A real example: one company, sold twice

Aerojet Rocketdyne, a rocket engine maker, agreed to be sold twice. Every figure below was checked against the filed agreements ([fact checks](docs/fact_checks.md)).

| | Lockheed Martin, December 2020 | L3Harris, December 2022 |
|---|---|---|
| Fee the seller could owe the buyer | $150,000,000 (section 8.3(b)) | $95.6 million (section 7.3(a)) |
| Fee the buyer owes if antitrust approval fails | **None** | **$406.3 million** (section 7.3(b)) |
| What happened | The FTC sued in late January 2022. Lockheed terminated on February 13, 2022. | Completed on July 28, 2023. |

Same company, two deals, very different protection. The filings do not say the first failure caused the second fee, so this project does not claim it did. The example shows *why the question matters*, not the answer.

---

## 3. The investigative question

> **When antitrust regulators object to a defense merger, what does the contract make the buyer do, and who pays if the deal falls apart?**

It is answered through five fields per agreement. **Every answer needs a section number and an exact quote. No quote, no answer.**

| Field | Plain question | Allowed answers |
|---|---|---|
| `buyer_pays_if_blocked` (**primary**) | Does the buyer owe the seller a fee if antitrust review blocks the deal? | `yes`, `conditional` (only if something else also happens), `buyer_fee_other_triggers_only` (a fee exists, but not for a block), `no_buyer_fee` |
| `buyer_fee_usd` | How much, after all amendments? | a number, or empty |
| `effort_level` | How far must the buyer go to win approval? | `whatever_it_takes`, `best_efforts_no_cap`, `capped`, `no_duty_to_divest`, `unclear` |
| `must_litigate` | Must the buyer fight the government in court? | `yes`, `no`, `buyer_decides`, `silent` |
| `deadline` | When can either side walk away, and can it be extended? | dates plus the extension terms |

**Why antitrust only?** Defense deals can also face national security review of foreign buyers (CFIUS). We deliberately count only antitrust blocks, because (1) MAUD's lawyer-made labels are about antitrust, so our labels can be graded against theirs, and (2) published studies of these fees are about antitrust, so our numbers can be compared with theirs. Counting everything would make the data harder to compare with anything. This choice is listed as a limitation.

### What this project can and cannot prove

- **Level 1, a counted fact (the headline).** We try to collect *every* defense deal that meets a frozen rule, not a sample, and hand-check each one. Then "X of N defense deals made the buyer pay if antitrust review blocked the deal" is a fact about those deals, like a census rather than a poll.
- **Level 2, one tested difference.** Do defense sellers get this protection more or less often than similar non-defense sellers? There is exactly one pre-registered test (below).
- **Level 3, not provable here.** We cannot show that being in defense *causes* different terms, or that a clause changed whether a deal survived. The data can show patterns, not causes.

---

## 4. The data

### Source 1: MAUD (practice and grading)

[MAUD](https://github.com/TheAtticusProject/maud) (Wang et al., [arXiv 2301.00876](https://arxiv.org/abs/2301.00876), CC BY 4.0) has 152 merger agreements labeled by experienced lawyers. The deals closed in 2021 and are over $200 million.

- **What we use it for:** practice, and grading `effort_level` against lawyer labels.
- **Why not use it as the comparison group?** Its deals cluster around 2020 and 2021, and contract terms change over time. Comparing 2010 defense deals with 2021 deals would mix "defense vs. not" with "2010 vs. 2021."
- **What it cannot grade:** MAUD has no label for whether the buyer pays if the deal is blocked. That field is hand-checked.

### Source 2: SEC EDGAR (the defense dataset, our contribution)

Public companies must file their merger agreements with the SEC, in the public EDGAR database. The new dataset, **`defense-merger-terms`**, is built from those filings.

**What counts as a defense deal** (approved and to be frozen before collection):

1. The target is a U.S. public company (files a 10-K, listed on NYSE, Nasdaq or NYSE American).
2. The whole company is acquired (not a division).
3. Signed from 2010-01-01 to 2025-12-31.
4. Deal value of at least $100 million.
5. The target's last 10-K before signing says at least 25% of revenue came from defense customers (the Department of Defense, primes building for it, and foreign military sales).
6. No SPAC mergers (shell companies built to buy a business).
7. Every agreement counts once, including deals that died.

**Why collect every deal instead of a sample?** A complete count turns the headline into a fact rather than an estimate. **Why keep failed deals?** They are exactly the cases where these clauses mattered. Dropping them would be like studying car safety using only cars that never crashed.

**Why not a commercial deal database?** It is paid, and readers could not rebuild the dataset. Everything here can be checked with a free browser.

**Comparison deals.** For each defense deal, code picks two non-defense deals (under 10% defense revenue) signed within a year and closest in deal size. Code picks them, not a person, so nobody can choose convenient ones. Deals between 10% and 25% defense revenue are left out of both groups, so the two groups are clearly different. Think of comparing a runner's time with other runners in the same race, not with a race ten years earlier.

**What gets published:** links, accession numbers and short quotes. Never full contract text.

---

## 5. Methods

### 5.1 Every answer must be provable

Each answer carries an exact quote, and **code, not a model, checks that the quote appears word for word in the contract.** It is like Ctrl+F with no fuzzy matching: if the sentence is not there, the answer is rejected. Only differences in how the same visible text is stored (line breaks, curly vs. straight quotes) are ignored.

**Why not let one AI model read the contract and answer?** Models can state things confidently that the text does not say. A quote that code can find is proof. A fluent answer is not.

**Why not plain keyword search?** It fails on real contracts. One MAUD agreement (Perspecta) has a buyer fee of $242,534,936, but it is owed only if the buyer breaches or fails to close, not if regulators block the deal. Finding the words "Parent Termination Fee" is not enough. The trigger has to be read.

### 5.2 Labels are checked like exam answers

- **Blind labels first.** For 20 randomly chosen defense deals, I label all five fields *before* any agent sees them. This is the sealed test set. Its fingerprint (a SHA-256 hash) is committed first, so it cannot be changed later, like a sealed exam envelope opened once.
- **Two readers who cannot see each other.** Associates A and B answer separately, like two graders marking the same exam independently. Disagreements go to the senior partner.
- **Never guess.** A field the senior partner cannot settle is marked `escalated`, not filled in.
- **Self-check and second reader.** I relabel 10 deals a week later, and a law student or lawyer labels 10. Agreement is reported with Cohen's kappa (agreement beyond chance).
- **Only human-checked labels count** in any finding.

### 5.3 One test, decided in advance

- **Hypothesis H1:** the share of deals where the buyer pays if blocked (`yes` or `conditional`) differs between defense and comparison deals.
- **Test:** a permutation test within matched sets, run once, alpha 0.05, with a 95% interval. A permutation test asks: "if the defense label were meaningless, how often would shuffling labels within each matched set produce a gap this big?"
- **Written down before labeling,** like calling your shot in pool before you take it. Everything else is labeled exploratory.
- **The code enforces this:** the test refuses to run unless the decisions are frozen and the labels are final, and it can only run once.

**Why not a t-test or chi-square test?** The groups are small and matched. A permutation test makes no assumption about the shape of the data and respects the matching.

**Why not just collect more deals?** We cannot: we take all of them. So we plan honestly around the number we get.

### 5.4 Knowing the limits of the sample before starting

Detecting a difference with a small sample is like hearing a whisper in a loud room: you will only hear a shout. This table shows the defense rate needed for an 80% chance of detecting a difference (Fisher's exact test, unmatched groups, recomputed by [`scripts/power_table.py`](scripts/power_table.py)). **The comparison rates are assumptions, not findings.**

| Assumed comparison rate | 30 vs 30 deals | 30 vs 60 | 50 vs 50 |
|---|---|---|---|
| 15% | 52% | 44% | 42% |
| 22% | 60% | 53% | 51% |
| 28% | 67% | 60% | 57% |
| 40% | 78% | 72% | 69% |

The 15% and 22% rows come from a Cravath study of U.S. public deals of $100 million or more in 2020 and 2022, cited in Dale Collins's 2026 merger antitrust class notes and checked at the source. The other rows only show the range. A small **pilot** (15 comparison deals, labeled by hand) will estimate the real rate before the sample size is chosen. If the final result is not significant, it will say "no difference detected with this sample," never "there is no difference."

---

## 6. The solution: a law firm made of code

```mermaid
flowchart LR
    E[(SEC EDGAR)] --> S[Secretary<br/>plain code]
    S --> P[Paralegal<br/>plain code]
    P --> A[Associate A<br/>AI model]
    P --> B[Associate B<br/>AI model]
    A --> SP[Senior partner<br/>AI model]
    B --> SP
    SP --> Q{Quote check<br/>plain code}
    Q --> MP[Managing partner<br/>human]
    MP --> R[(defense-merger-terms)]
```

| Role | What it is | What it does | Status |
|---|---|---|---|
| Secretary | Plain code | Finds filings on EDGAR, stores each one untouched with a fingerprint, skips duplicates, logs every candidate (kept or rejected, with the reason) | Built, tested offline |
| Paralegal | Plain code | Splits a contract into sections, finds the efforts, termination, fee, definition and amendment text, with exact positions | Built, tested on all 152 MAUD contracts |
| Associates A and B | AI model (Claude) | Fill in the five fields separately, each with quotes | Next (milestone 5) |
| Senior partner | AI model (Claude) | Checks each quote against its answer, settles disagreements, or escalates | Next (milestone 5) |
| Managing partner | Me | Reviews escalations and approves every record before release | Ongoing |

**Why build a "firm" instead of one big prompt?** Each step does one job that can be checked. The Secretary and Paralegal are plain code, so they cost nothing and behave the same every time. AI is used only where reading is needed, and every AI answer is checked by code and then by a person.

**Will the firm actually beat one associate working alone?** That is tested, not assumed. The project reports accuracy and cost for both. If the firm does not win, this README will say so plainly.

**Cost control:** model responses are cached so reruns are free, there is a hard cost cap, and any run expected to cost more than $5 needs my approval.

**Why not a commercial legal AI tool?** We considered Harvey. It is paid and closed, so readers could not rerun its answers, which defeats the point of an open dataset. ([decision D13](docs/decisions.md))

---

## 7. Limitations

These are stated up front because they limit what any result can mean.

- **Public companies only.** Private deals, which may be most defense deals, are not filed and are not covered.
- **Unfiled schedules.** Some terms sit in confidential schedules. In Cubic, the lists of which laws trigger the fee are in unfiled disclosure letters.
- **Antitrust blocks only.** A fee owed only when national security review blocks a deal is recorded, but not counted as protection against a block.
- **The labels are mine.** I am not a lawyer, and this is not legal advice. A second labeler is planned but not guaranteed.
- **The 25% defense cutoff is a choice.** The headline will be rerun at 10% and 50%.
- **Companies that report only "U.S. government" revenue** without a defense breakdown are logged separately and not counted as defense.
- **Models may have seen MAUD or these filings in training,** so MAUD scores may be inflated. The sealed test set is the fairer check, though not perfect.
- **Contract terms, not outcomes.** The dataset describes what the contract says, not what was finally paid or negotiated.
- **Intended users, not confirmed ones.** This is built for defense company lawyers and advisers, merger analysts and investors, and researchers who study defense consolidation. Nobody has used it yet.

---

## 8. Results so far

**The headline finding is not yet available.** What follows are development results: they show the pipeline works and that the data needs this much care. They are not findings about defense deals.

**1. The MAUD dataset has a trap that silently mislabels every contract, and it is now handled.** MAUD's label file numbers its contracts differently from its text files. **For all 152 rows that have a file, the numbers do not match.** Joining on them would give every contract the wrong label, like matching students to grades by seat number after the seats were shuffled. We matched each row to its contract by long passages of text instead, with a test that the mapping is one to one.

**2. The 153 labels vs. 152 contracts puzzle is solved.** One deal (Soliton and AbbVie) was labeled twice, one deal (Welbilt) has no contract file, and two files are identical copies of one agreement. One file (Magellan Health) is cut off partway, so it cannot be graded.

**3. Checking our own specification caught three errors in it, before any of them could reach a result.**
- The planning rate in the original plan (28%) came from the wrong MAUD label (effort level, not buyer fees) and the wrong total. It was replaced with sourced figures and a pilot ([D12](docs/decisions.md)).
- **The Cubic trap turned out to be deeper than expected.** As first signed, Cubic's buyer fee ($113,635,760) was tied to an antitrust block plus an extra condition. A later amendment raised the fee to $169,479,619 *and* swapped the trigger to foreign investment review, with no mention of antitrust. So after the amendment, Cubic offers **no** antitrust protection. An extractor that skips the amendment gets both the amount and the answer wrong. This is now a pair of tests ([D18](docs/decisions.md)).
- One fact pointer in the plan was wrong: the 2022 Aerojet efforts clause is section 5.7, not 5.9.

**4. A trap test found a bug that affected 22% of contracts.** Many agreements keep their definitions in an annex ("Annex I Defined Terms"). The section finder was treating those annexes as side documents and skipping them, so it missed definitions like the fee amount. In MAUD, **34 of 152 contracts** keep their definitions this way. The bug is fixed and tested.

**5. The section finder works across all 152 MAUD contracts.** It found an efforts section in 152, a termination section in 151 and a fee section in 150. The misses have known causes: a truncated file, and a fee called only "the Fee." These are counts of *found* sections, not yet checked for correctness.

**6. Facts were checked at their sources.** The Aerojet fees and outcome, the FTC timeline, the MAUD license and size, the related studies, and the planning rates were all checked against primary sources ([fact checks](docs/fact_checks.md)). No existing open, defense-specific dataset of merger terms was found as of 2026-12-29.

**Engineering quality:** 245 automated tests, run on every push by GitHub Actions; a type check with zero errors; every choice and every step logged with its reasoning in [`docs/decisions.md`](docs/decisions.md) and [`docs/worklog.md`](docs/worklog.md), including mistakes.

---

## 9. Quickstart

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/BK5102/suits-of-armor
cd suits-of-armor
uv sync --all-groups
uv run pytest -q                          # tests that need no downloads

uv run python scripts/power_table.py      # reproduce the power table
```

To run the MAUD checks, download `data.zip` from the [MAUD repository](https://github.com/TheAtticusProject/maud), unzip it into `data/external/maud/` (gitignored), then:

```bash
export MAUD_DATA_DIR=data/external/maud/data
uv run pytest -q                                            # now includes real-text tests
uv run python -m suits_of_armor.maud.mapping --maud-dir $MAUD_DATA_DIR --out maud_mapping.csv
uv run python -m suits_of_armor.paralegal.coverage $MAUD_DATA_DIR/contracts
```

To query SEC EDGAR, copy `.env.example` to `.env` and set `SEC_USER_AGENT` to a name and email. The SEC asks every automated client to identify itself this way. The client stays at or under 5 requests per second, half the SEC's limit.

**Where things are:** [`PLAN.md`](PLAN.md) (milestones), [`docs/decisions.md`](docs/decisions.md) (every choice and why), [`docs/worklog.md`](docs/worklog.md) (every step), [`data/derived/maud_mapping.csv`](data/derived/maud_mapping.csv) (MAUD row-to-file mapping with labels), [`tests/fixtures/traps/maud_trap_gold.json`](tests/fixtures/traps/maud_trap_gold.json) (trap answer key with quotes).

**The dataset** will be published on Hugging Face as `defense-merger-terms` with two configurations, `defense` and `comparison`, once labels are verified.

---

## 10. License, citation and related work

- **Code:** MIT. **Data:** CC BY 4.0. License files will be added with the first data release.
- **Citation:** a `CITATION.cff` will be added at release. Until then, cite this repository.

**Related work, and what is different here.**
- **MAUD** (Wang et al., 2023): 152 agreements with lawyer labels on many clause types. We use it for practice and grading.
- **Lin and Ricks, "How Deals Die"** (University of Chicago Law Review): 5,058 merger agreements with U.S. public targets, 1996 to 2020.
- **Wilson Sonsini and NERA:** over 700 merger agreements from 2004 to 2019 on antitrust risk-shifting terms.

Our claim is narrower: an **open, defense-specific, quote-backed** dataset, where every label can be traced to a sentence in a public filing, plus a pipeline that anyone can rerun.
