"""Command line for the Secretary: python -m suits_of_armor.secretary <command>

Commands that contact SEC EDGAR refuse to run unless SEC_USER_AGENT is set.
Milestone 3 collection (search, locate at scale) must also wait until D3 is
frozen (docs/decisions.md); this stub does not check that, the owner does.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date

from suits_of_armor import config

SEC_COMMANDS = {"search", "fetch", "locate"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m suits_of_armor.secretary",
        description="Find filings, store them untouched, and keep the candidate log.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", help="EDGAR full-text search (contacts SEC).")
    s.add_argument("query")
    s.add_argument("--start", type=date.fromisoformat)
    s.add_argument("--end", type=date.fromisoformat)
    s.add_argument("--forms", default="", help="comma-separated, e.g. 8-K,DEFM14A")
    s.add_argument("--max-pages", type=int, default=1)

    f = sub.add_parser("fetch", help="Fetch one document into raw_filings (contacts SEC).")
    f.add_argument("accession_number")
    f.add_argument("url")

    loc = sub.add_parser("locate", help="Find a deal's merger agreement, D4.2 order (contacts SEC).")
    loc.add_argument("target_cik")
    loc.add_argument("signing_date", type=date.fromisoformat)
    loc.add_argument("--buyer-cik")

    sub.add_parser("log-summary", help="Count candidates by status in the candidate log (offline).")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command in SEC_COMMANDS and not os.environ.get(config.SEC_USER_AGENT_ENV, "").strip():
        print(
            f"Refusing to contact SEC EDGAR: set {config.SEC_USER_AGENT_ENV} first "
            "(see .env.example).",
            file=sys.stderr,
        )
        return 2

    if args.command == "log-summary":
        from suits_of_armor.secretary.candidates import CandidateLog, summarize

        log = CandidateLog()
        latest = log.latest()
        print(f"{log.path}: {len(latest)} candidates", summarize(latest.values()))
        for key, accessions in log.conflicts():
            print(f"check: {key} logged with several accession numbers: {accessions}")
        return 0

    from suits_of_armor import store
    from suits_of_armor.secretary import edgar
    from suits_of_armor.secretary.http import SecClient

    with SecClient() as client:
        if args.command == "search":
            forms = [x for x in args.forms.split(",") if x]
            for hit in edgar.full_text_search(client, args.query, args.start, args.end, forms,
                                              max_pages=args.max_pages):
                print(hit.filed_date, hit.form, hit.file_type, hit.accession_number,
                      "|".join(hit.display_names), hit.url, sep="\t")
        elif args.command == "fetch":
            from suits_of_armor.secretary.fetch import fetch_and_store

            con = store.connect()
            rec = fetch_and_store(client, con, args.accession_number, args.url)
            if rec is None:
                print("already stored, skipped")
            else:
                print(f"stored {rec.local_path} sha256={rec.sha256}")
        elif args.command == "locate":
            from suits_of_armor.secretary.locator import Deal, locate_agreement

            result = locate_agreement(client, Deal(args.target_cik, args.signing_date, args.buyer_cik))
            for doc, kind, reason in result.checked:
                print(doc.tier, doc.role, doc.form, doc.doc_type, kind.value, reason, doc.url, sep="\t")
            print("agreement:", result.agreement.url if result.agreement else "not found")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
