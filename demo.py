"""Generate a standalone, no-network replay of exact CLI outputs."""
import json
from pathlib import Path

from evaluation import evaluate
from retrieval import Retriever, read_data
from triage import triage


def demo_payload():
    retriever = Retriever()
    data = [{**case, "result": triage(case["query"], retriever)}
            for case in read_data("demo_cases.json")]
    report = evaluate()
    challenges = report["challenge_suite"]
    return {
        "cases": data,
        "ranking": report["ranking"],
        "challenge": {"matched": challenges["matched"], "total": challenges["total"]},
    }


def render_demo():
    template = Path(__file__).with_name("demo-template.html").read_text(encoding="utf-8")
    payload = json.dumps(demo_payload(), ensure_ascii=True, separators=(",", ":"))
    # This JSON lives in an inert script tag; do not allow a closing script in data.
    return template.replace("{{DEMO_DATA}}", payload.replace("<", "\\u003c"))
