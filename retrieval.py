"""BM25 plus a separately ranked, traceable domain-concept signal."""

from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
import json
from math import log
import re
import unicodedata


def read_data(filename):
    return json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))


def tokens(text):
    normal = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", normal, re.UNICODE)


@dataclass(frozen=True)
class Policy:
    id: str
    topic: str
    version: str
    title: str
    passage: str
    next_step: str

    def citation(self):
        return {k: v for k, v in asdict(self).items() if k != "next_step"}


@dataclass(frozen=True)
class Hit:
    policy: Policy
    score: float
    lexical_rank: int | None
    concept_rank: int | None


@lru_cache(maxsize=1)
def policies():
    return {p["id"]: Policy(**p) for p in read_data("policies.json")}


class Retriever:
    def __init__(self):
        self.docs = tuple(policies().values())
        self.counts = {p.id: Counter(tokens(f"{p.title} {p.passage}")) for p in self.docs}
        self.lengths = {k: sum(v.values()) for k, v in self.counts.items()}
        self.average_length = sum(self.lengths.values()) / len(self.docs)
        self.df = Counter(term for counts in self.counts.values() for term in counts)
        self.glossary = read_data("signals.json")

    def concepts(self, query):
        normalized = " " + " ".join(tokens(query)) + " "
        return {
            topic: tuple(
                alias for alias in aliases
                if " " + " ".join(tokens(alias)) + " " in normalized
            )
            for topic, aliases in self.glossary.items()
        }

    def lexical_scores(self, query):
        terms = set(tokens(query)) - {
            "i", "a", "an", "and", "the", "it", "my", "was", "is", "it", "of",
            "to", "for", "but", "with", "this", "on", "he", "we", "me", "has",
            "have", "had", "that", "in", "which", "can", "you", "do", "then",
        }
        k, b = 1.2, 0.75
        n = len(self.docs)
        weights = {
            t: log(1.0 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
            for t in sorted(terms) if self.df[t]
        }
        scores = {}
        for p in self.docs:
            normalizer = k * (1 - b + b * self.lengths[p.id] / self.average_length)
            counts = self.counts[p.id]
            value = sum(w * counts[t] * (k + 1) / (counts[t] + normalizer)
                        for t, w in weights.items() if counts[t])
            if value > 0:
                scores[p.id] = value
        return scores

    @staticmethod
    def ranks(scores):
        return {
            pid: i for i, pid in enumerate(
                sorted(scores, key=lambda pid: (-scores[pid], pid)), start=1
            )
        }

    def search(self, query, mode="hybrid"):
        if mode not in {"bm25", "hybrid"}:
            raise ValueError(f"Unsupported retrieval mode: {mode}")
        lexical = self.lexical_scores(query)
        lexical_positions = self.ranks(lexical)
        if mode == "bm25":
            return [Hit(policies()[k], lexical[k], i, None)
                    for k, i in lexical_positions.items()]
        concepts = self.concepts(query)
        topical = self.ranks({
            p.id: len(concepts[p.topic]) for p in self.docs if concepts.get(p.topic)
        })
        # Weighted reciprocal rank fusion. Scores order candidates, not probability.
        all_ids = lexical_positions.keys() | topical.keys()
        fusion = {
            pid: ((1 / (10 + lexical_positions[pid]) if pid in lexical_positions else 0)
                  + (1.15 / (10 + topical[pid]) if pid in topical else 0))
            for pid in all_ids
        }
        return [Hit(policies()[k], fusion[k], lexical_positions.get(k), topical.get(k))
                for k in self.ranks(fusion)]
