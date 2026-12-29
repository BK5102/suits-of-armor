# CLAUDE.md

Instructions for Claude Code working in this repo. The project plan is `PLAN.md`. Every choice that could change a result is in `docs/decisions.md`. Every action taken is in `docs/worklog.md`.

## What this project is

An open dataset (`defense-merger-terms`) and an agent pipeline. The question: when the government objects to a defense merger, what does the contract make the buyer do, and who pays if the deal falls apart?

## Roles

- **Owner (managing partner)**: a human. Approves each milestone, freezes decisions, labels and verifies records, approves every release.
- **Claude**: plans, writes code and tests, drafts docs. Stops for approval at the end of each milestone.
- **Grok**: reviews only, and only when the owner types `/attack` or asks. Grok never edits files and never reads keys, tokens or `.env` files. A Grok finding is a claim until a failing test proves it.

## Hard rules

1. **Never invent** a number, clause, quote, citation, date or deal. If something is not verified, mark it `UNVERIFIED` and tell the owner.
2. **No quote, no answer.** Every extracted field needs a section number and an exact quote. Code, not a model, checks that the quote appears word for word in the source.
3. **Never guess.** A field the senior partner cannot settle is `escalated`.
4. **Never join MAUD on `Filename (anon)`.** Those numbers do not match the files in `data/contracts/`. Use the text-based mapping and its one-to-one test (D8).
5. **Sealed deals are off limits.** Never develop, debug or tune on the 20 sealed accession numbers. Only the one scored run touches them.
6. **Development results are not findings.** MAUD scores and trap-case results go in dev notes, never in the README finding.
7. **Frozen means frozen.** If a FROZEN decision has to change, stop and ask. Any change is logged and reported as a deviation.
8. **Cost.** Ask the owner before any model run expected to cost more than $5. The hard cap in config must stay on.
9. **No secrets in the repo.** Keys come from `.env` (gitignored). `.env.example` lists the names only.
10. **No full contract text** in committed files. Commit links, accession numbers and short quotes.
11. **SEC access**: User-Agent from `SEC_USER_AGENT`. Stay at or under 5 requests per second.
12. **No show material.** No character names, firm names, logos, images or quotes from the TV show anywhere in the repo.
13. **Write down the reasoning for everything.** Log every action in `docs/worklog.md` with what was done, why, and what happened (including failures and mistakes). Every entry in `docs/decisions.md` states the decision, why, the alternatives considered, and the consequences. Say where each number or rule came from (the kickoff, the owner, a cited source, or Claude's own judgment). Update both files in the same commit as the work they describe.

## Writing style

Plain words and short sentences. No em dashes. No emojis. Specific claims with sources. Define each term the first time it appears. A reader with no law or defense background should follow the README's first screen.

## Git

Small commits with clear messages. Ask before any destructive git operation (force push, reset of shared history, branch deletion). Ask before pushing.

## Stack

Python 3.12, `uv`, DuckDB, Pydantic, pytest, GitHub Actions. Run tests with `uv run pytest`.
