# Evidence Desk | Dispute Triage Copilot

An offline portfolio prototype that retrieves fictional dispute policies, explains why it recommends a route or abstains, and ends at a human decision gate. It cannot determine fraud, approve a dispute, refund a payment, or change an account. No employer material, customer records, or real policy is used.

**[Open the standalone demo file](docs/index.html)** · **[Inspect the evaluation report](artifacts/evaluation.json)**

The browser demo replays six exact CLI results. If GitHub shows the HTML source, download `docs/index.html` and open it locally, or use the local server command below. Pick **Tracking says delivered** and expand **Inspect the evidence trail** to see the hybrid result, then choose **Two possible routes** to see an abstention.

## Quickstart

Clone or download the repository and run these commands from its root. Use Python 3.10+. No dependencies, API keys, or model downloads.

```sh
python3 -m evidence_rag triage --case DEMO-02
python3 -m evidence_rag triage --query "I returned it and my refund never posted."
python3 -m evidence_rag eval
python3 -m unittest discover -s tests -v
```

For the demo, open `docs/index.html` in a browser. Alternatively:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Then open `http://127.0.0.1:8000`. The demo uses only the six bundled cases; use the CLI to try other **fictional** cases. Run `node tests/demo_ui_smoke.cjs` for an optional JavaScript event-handler test with no Node packages. This smoke test does not verify browser layout.

## How it works

```text
Fictional report
  -> Validate length and basic input hygiene
  -> Check a small list of priority account-safety phrases
  |    If matched: cite OPS-09 and flag priority human review
  |
  -> BM25(title + passage) + domain glossary/topic matches
  -> Weighted reciprocal rank fusion
  -> Require one supported topic and a top hit with that topic
  |    If missing or conflicting: abstain and request clarification
  |    If supported: quote the canonical passage and recommend next evidence
  |
  -> Human review gate (no adjudication or external action in any route)
```

- **Two retrieval signals.** BM25 ranks policy text by term overlap. The glossary independently maps approved phrases such as “porch was empty” to policy topics. Weighted reciprocal rank fusion uses `1/(10 + bm25_rank) + 1.15/(10 + concept_rank)`; missing ranks contribute zero, and ties resolve by policy ID. The scores are not probabilities.
- **Grounded output.** Citations include policy ID, version, title, and the unchanged passage. The next-step text comes from the same policy record. The ranked candidate list is diagnostic, not a list of cited evidence.
- **Auditable route.** The output records which checks ran, whether priority handling bypassed retrieval, and why the policy was cited or withheld. The final gate is a hard output boundary; there is no approval endpoint, downstream connector, or payment integration.
- **Deterministic by design.** This is a retrieval-augmented triage prototype with policy-authored output, not an LLM, embedding search, or trained classifier. Input is used for matching; it is not sent to a model or executed.

## Retrieval evaluation

Reproduce the checked-in report with:

```sh
python3 -m evidence_rag eval --json artifacts/evaluation.json
python3 -m evidence_rag export-demo
```

On the same 24 synthetic single-label cases over 10 policy passages:

| Retrieval | Hit@1 | Recall@3 | MRR |
| --- | ---: | ---: | ---: |
| BM25 only | 41.67% | 58.33% | 0.5028 |
| BM25 + curated concept matches | 100.00% | 100.00% | 1.0000 |

Both methods use the same query, corpus, and expected passage. Hit@1 asks whether that passage ranks first, Recall@3 whether it is in the first three, and MRR averages its reciprocal rank (zero when unreturned). The report separates direct, paraphrased, and distractor-heavy queries. The hybrid pipeline matched the expected status and exact citation IDs on **32/32** core cases, including **8/8** routing-only cases excluded from the ranking metrics.

**Don't interpret 100% as generalization.** The author wrote the core cases and curated the same vocabulary the system uses. Neither evaluation set is independently annotated, and some distractors intentionally favor irrelevant lexical overlap. On **10 deliberately difficult challenge cases**, the system matched the intended route and citation in **3/10**. It can miss novel paraphrases, mishandle negation (e.g. “not an unknown merchant”), and miss priority reports outside its known phrasing. These failures, including wrong citations on two cases, are visible in the report. The phrase list is not suitable for screening real account-safety cases.

## Source map

| Path | Purpose |
| --- | --- |
| `evidence_rag/retrieval.py` | Tokenization, BM25, topic matching and rank fusion |
| `evidence_rag/triage.py` | Intake, priority check, abstention and human gate |
| `evidence_rag/data/` | Versioned fictional passages, glossary, cases and demo template |
| `evidence_rag/evaluation.py` | Ranking metrics, routing regression and challenge failures |
| `docs/index.html` | Generated, self-contained browser replay |
| `tests/` | Policy, routing, CLI and generated-artifact regression tests |
| `.github/workflows/ci.yml` | Proposed GitHub Actions verification on Python 3.10 and 3.12 |

The CLI does not echo the raw case description or write it to a file. Rejection of email-like strings and long identifiers is a coarse check, not privacy protection; command-line values can remain in local shell history. Use synthetic input only. A production extension would first need separately collected, reviewed labels, robust access-risk detection and adjudication boundaries owned by the operations team.
