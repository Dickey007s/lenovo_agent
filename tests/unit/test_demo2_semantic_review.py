import json

import pytest

from scripts.experiments.demo2_semantic_review import CASES, projection, score


@pytest.mark.parametrize("path", [CASES, CASES.with_name("demo2_semantic_holdout.json")])
def test_contrastive_pairs_and_scoring_controls(path):
    spec = json.loads(path.read_bytes())
    for case in spec["pairs"]:
        valid_refs = set(case["sources"]) | {"S3"} | set(case.get("tail", {}))
        first, second = case["variants"]
        assert first["answer"] != second["answer"]
        for v in (first, second):
            assert v["answer"] in case["choices"]
            assert set(v["required"]) <= set(v["allowed"]) <= valid_refs
            target = {"answer": v["answer"], "refs": v["required"]}
            assert all(score(target, v).values())
            assert not score(dict(target, refs=v["required"][:-1]), v)["evidence"]
            assert not score(dict(target, refs=v["required"] + ["out-of-scope"]), v)["evidence"]
            assert not score(dict(target, refs=v["required"] * 2), v)["evidence"]
            assert not score(None, v)["decision"]
            assert not score(dict(target, answer="其他"), v)["decision"]


def test_projection_discards_unrecognized_content():
    assert projection({"answer": "raw", "refs": ["S1", "unknown", {}]}, ["允许查看"], {"S1": "证据"}) == {
        "option": None, "source_ids": ["S1"]}
