"""Score deterministic evidence locators on the official QMSum test split."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean
from urllib.request import urlopen


REVISION = "83d7768c1f2b4dfeb091385d3dc7e239b8e5bb7e"
SOURCE = f"https://raw.githubusercontent.com/Yale-LILY/QMSum/{REVISION}/data/ALL/jsonl/test.jsonl"
TEST_SHA256 = "6bcd428211260ad2efae3af76cbaf6a7f5ae4bb5e1e59c45a4b8e89539cb9208"
WORD = re.compile(r"[^\W_]+")
CUTOFFS = (10, 20, 40)


def tokenize(value: str) -> list[str]:
    return WORD.findall(value.casefold())


def score_corpus(data: bytes) -> dict:
    digest = hashlib.sha256(data).hexdigest()
    if digest != TEST_SHA256:
        raise ValueError("Input bytes do not match the pinned official QMSum test split")
    meetings = [json.loads(line) for line in data.splitlines() if line.strip()]
    rows = {name: [] for name in ("head", "bm25")}
    counts = Counter()
    for meeting in meetings:
        docs = [Counter(tokenize(turn["content"])) for turn in meeting["meeting_transcripts"]]
        lengths = [doc.total() for doc in docs]
        avg_len = mean(lengths) or 1
        df = Counter(term for doc in docs for term in doc)
        for query in meeting["specific_query_list"]:
            spans = [range(int(first), int(last) + 1) for first, last in query["relevant_text_span"]]
            if not spans or any(not span or span.start < 0 or span.stop > len(docs) for span in spans):
                raise ValueError("Missing or invalid specific-query gold span")
            gold = set().union(*spans)
            counts["multi_span_questions"] += len(spans) > 1
            terms = set(tokenize(query["query"]))
            idf = {
                term: math.log1p((len(docs) - df[term] + 0.5) / (df[term] + 0.5))
                for term in terms
            }
            weights = []
            for doc, length in zip(docs, lengths):
                norm = 1.2 * (0.25 + 0.75 * length / avg_len)
                weights.append(sum(idf[t] * doc[t] * 2.2 / (doc[t] + norm) for t in sorted(terms)))
            ranks = {"head": range(len(docs)), "bm25": sorted(range(len(docs)), key=lambda i: (-weights[i], i))}
            for method, rank in ranks.items():
                row = {}
                for k in CUTOFFS:
                    predicted = set(rank[:k])
                    hit_count = len(predicted & gold)
                    row[f"turn_recall@{k}"] = hit_count / len(gold)
                    row[f"turn_f1@{k}"] = 2 * hit_count / (len(predicted) + len(gold))
                    if len(spans) > 1:
                        row[f"multi_span_all_seen@{k}"] = all(not predicted.isdisjoint(span) for span in spans)
                rows[method].append(row)
    return {
        "official_split": "data/ALL/jsonl/test.jsonl",
        "upstream_revision": REVISION,
        "sha256": digest,
        "meetings": len(meetings),
        "specific_questions": len(rows["head"]),
        **counts,
        "methods": {
            name: {
                metric: round(mean(row[metric] for row in measures if metric in row), 6)
                for metric in sorted(set().union(*measures))
            }
            for name, measures in rows.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-test-jsonl", type=Path)
    args = parser.parse_args()
    if args.local_test_jsonl is not None:
        data = args.local_test_jsonl.read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            data = response.read()
    print(json.dumps(score_corpus(data), indent=2))


if __name__ == "__main__":
    main()
