"""Exact-match retrieval evaluation on local synthetic labels."""
from collections import defaultdict

from retrieval import Retriever, read_data
from triage import triage


def evaluate():
    retriever = Retriever()
    cases = read_data("eval_cases.json")
    rows = []
    for case in cases:
        expected = case["expected_id"]
        result = triage(case["query"], retriever)
        row = {
            "id": case["id"],
            "kind": case["kind"],
            "expected_id": expected,
            "expected_status": case["expected_status"],
            "actual_status": result["status"],
            "cited_ids": [c["id"] for c in result["citations"]],
            "bm25_rank": None,
            "hybrid_rank": None,
        }
        if case["kind"] != "routing":
            for mode in ("bm25", "hybrid"):
                row[mode + "_rank"] = next(
                    (rank for rank, hit in enumerate(retriever.search(case["query"], mode), 1)
                     if hit.policy.id == expected), None
                )
        row["route_and_citation_match"] = (
            row["actual_status"] == row["expected_status"]
            and row["cited_ids"] == ([expected] if expected else [])
            and result["human_gate"]["required"]
            and not result["human_gate"]["adjudicated"]
            and not result["human_gate"]["action_taken"]
        )
        rows.append(row)

    def measures(ranks):
        n = len(ranks)
        return {
            "n": n,
            "hit_at_1": round(sum(x == 1 for x in ranks) / n, 4),
            "recall_at_3": round(sum(bool(x and x <= 3) for x in ranks) / n, 4),
            "mrr": round(sum(1 / x for x in ranks if x) / n, 4),
        }

    groups = defaultdict(list)
    for row in rows:
        if row["kind"] != "routing":
            groups["overall"].append(row)
            groups[row["kind"]].append(row)
    rankings = {
        mode: {kind: measures([r[mode + "_rank"] for r in group])
               for kind, group in groups.items()}
        for mode in ("bm25", "hybrid")
    }
    challenges = []
    for case in read_data("challenge_cases.json"):
        result = triage(case["query"], retriever)
        citations = [c["id"] for c in result["citations"]]
        expected = [case["expected_id"]] if case["expected_id"] else []
        challenges.append({
            "id": case["id"],
            "note": case["note"],
            "expected_status": case["expected_status"],
            "expected_cited_ids": expected,
            "actual_status": result["status"],
            "actual_cited_ids": citations,
            "matched": case["expected_status"] == result["status"] and expected == citations,
        })
    return {
        "dataset": "author-written synthetic cases; not a held-out benchmark",
        "corpus_passages": len(retriever.docs),
        "ranking": rankings,
        "route_and_citation": {
            "matched": sum(r["route_and_citation_match"] for r in rows),
            "total": len(rows),
            "routing_only_matched": sum(r["route_and_citation_match"] for r in rows
                                        if r["kind"] == "routing"),
            "routing_only_total": sum(r["kind"] == "routing" for r in rows),
        },
        "cases": rows,
        "challenge_suite": {
            "matched": sum(c["matched"] for c in challenges),
            "total": len(challenges),
            "cases": challenges,
        },
    }
