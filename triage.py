"""Deterministic case routing; deliberately no payment or case-action API."""

import re

from retrieval import Retriever, policies, tokens

MAX_CHARS = 1200
SAFETY_TERMS = (
    "lost access", "locked out of my account", "my card was stolen", "card is missing",
    "charges keep appearing", "additional charges are appearing", "ongoing unrecognized activity",
)
POTENTIAL_PRIVATE_DATA = re.compile(
    r"\b(?:\d[ -]?){12,19}\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}", flags=re.IGNORECASE
)


def triage(query, retriever=None):
    result = {
        "status": "needs_clarification",
        "reason": "",
        "next_step": "",
        "citations": [],
        "candidates": [],
        "trace": [],
        "human_gate": {
            "required": True,
            "adjudicated": False,
            "action_taken": False,
            "message": "A human must verify the case facts and choose any next action.",
        },
    }

    def record(step, detail):
        result["trace"].append({"step": step, "detail": detail})

    def finish(status, reason, next_step, citations=()):
        result.update(status=status, reason=reason, next_step=next_step,
                      citations=[p.citation() for p in citations])
        record("Route", reason)
        record("Human review gate", "No decision or external action was taken.")
        return result

    if not query.strip() or len(query) > MAX_CHARS or POTENTIAL_PRIVATE_DATA.search(query):
        reason = ("No case description provided." if not query.strip() else
                  "Input was too long." if len(query) > MAX_CHARS else
                  "Input may contain an email address or a long identifier.")
        record("Validate intake", reason)
        return finish("needs_clarification", reason,
                      "Use a short fictional case with no personal or payment details.")

    record("Validate intake", "Accepted short text for fictional policy lookup; claims are unverified.")
    normalized = " " + " ".join(tokens(query)) + " "
    if any(" " + term + " " in normalized for term in SAFETY_TERMS):
        record("Check for ongoing access risk", "Priority phrase matched; ordinary ranking skipped.")
        p = policies()["OPS-09"]
        return finish("priority_review", "The report may describe a continuing account-access issue.",
                      p.next_step, [p])
    record("Check for ongoing access risk", "No phrase in the limited demo rule matched.")

    retriever = retriever or Retriever()
    hits = retriever.search(query)[:3]
    result["candidates"] = [
        {"id": h.policy.id, "title": h.policy.title, "score": round(h.score, 5),
         "bm25_rank": h.lexical_rank, "concept_rank": h.concept_rank}
        for h in hits
    ]
    record("Retrieve policies", "Fused BM25 and domain-concept ranks. Candidate scores are not confidence.")
    concepts = {topic: list(aliases) for topic, aliases in retriever.concepts(query).items() if aliases}
    if not concepts:
        record("Check evidence support", "No approved topic phrasing matched.")
        return finish("needs_clarification", "The description does not support a specific dispute route.",
                      "Ask for the reported issue and the transaction state; no policy was cited.")
    if len(concepts) > 1:
        record("Check evidence support", "Multiple topics matched: " + ", ".join(sorted(concepts)) + ".")
        return finish("needs_clarification", "Multiple dispute topics are present; routing one could omit another.",
                      "Ask the human reviewer to separate and verify the reported issues.")
    topic, aliases = next(iter(concepts.items()))
    record("Check evidence support", "One topic matched: " + topic + " (" + ", ".join(aliases) + ").")
    if not hits or hits[0].policy.topic != topic:
        return finish("needs_clarification", "The strongest retrieved passage did not support the proposed route.",
                      "Ask the reviewer to verify the relevant policy manually.")
    p = hits[0].policy
    return finish("review_required", "The report matches one fictional policy topic; no facts have been verified.",
                  p.next_step, [p])
