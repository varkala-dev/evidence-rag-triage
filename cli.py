"""Run with python cli.py; no packages or secrets to install."""

import argparse
import json
from pathlib import Path

from evaluation import evaluate
from retrieval import read_data
from triage import triage


def main():
    parser = argparse.ArgumentParser(description="Evidence-grounded triage of fictional dispute reports")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("triage", help="triage a fictional case")
    intake = command.add_mutually_exclusive_group(required=True)
    intake.add_argument("--case", choices=[c["id"] for c in read_data("demo_cases.json")])
    intake.add_argument("--query", help="fictional case only; never enter private/payment data")
    command = sub.add_parser("eval", help="compare BM25 and hybrid retrieval")
    command.add_argument("--json", type=Path, help="save the full reproducible evaluation report")
    command = sub.add_parser("export-demo", help="regenerate the standalone browser demo")
    command.add_argument("--out", type=Path, default=Path("index.html"))
    args = parser.parse_args()
    if args.command == "triage":
        case = args.query if args.case is None else next(
            c["query"] for c in read_data("demo_cases.json") if c["id"] == args.case
        )
        print(json.dumps(triage(case), indent=2))
    elif args.command == "eval":
        report = evaluate()
        if args.json:
            args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("Synthetic retrieval benchmark; scores are not production estimates.\n")
        print(f"{'Mode':<10} {'Cases':>5} {'Hit@1':>9} {'Recall@3':>10} {'MRR':>8}")
        for mode, groups in report["ranking"].items():
            result = groups["overall"]
            print(f"{mode:<10} {result['n']:>5} {result['hit_at_1']:>9.2%} "
                  f"{result['recall_at_3']:>10.2%} {result['mrr']:>8.4f}")
        match = report["route_and_citation"]
        print(f"\nRoute/citation regression: {match['matched']}/{match['total']} "
              f"(routing-only: {match['routing_only_matched']}/{match['routing_only_total']}).")
        misses = [c["id"] for c in report["cases"] if not c["route_and_citation_match"]]
        if misses:
            print("Routing mismatches: " + ", ".join(misses))
        challenges = report["challenge_suite"]
        print(f"Long-tail challenge cases: {challenges['matched']}/{challenges['total']} "
              "(intentional failure coverage; see JSON).")
    else:
        from demo import render_demo
        args.out.write_text(render_demo(), encoding="utf-8")
        print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
