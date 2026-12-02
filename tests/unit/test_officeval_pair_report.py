import json

from scripts.experiments.officeval_compare_pairs import compare


def row(root, i, score):
    key = f"officeval_{i:03d}"
    (root / "grader").mkdir(parents=True, exist_ok=True)
    (root / key).mkdir()
    (root / key / "result.json").write_text(json.dumps({"route": "self"}))
    (root / "grader" / (key + ".json")).write_text(json.dumps(
        {"normalized": score, "execution": "no_submission" if score == 0 else "submitted"}))


def test_ungraded_not_counted_as_a_loss(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    row(a, 1, 0)
    row(b, 1, .5)
    row(a, 2, .3)
    row(b, 2, None)
    info, pairs = compare(a, b)
    assert len(pairs) == 1 and info["wins"] == 1 and info["delta_pp"] == 50
    assert not info["full_score_available"] and len(info["missing"]) == 99


def test_full_tie_counts_all_hundred(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for i in range(1, 101):
        row(a, i, 0)
        row(b, i, 0)
    info, _ = compare(a, b)
    assert info["full_score_available"] and info["ties"] == 100
    assert info["paired_bootstrap_95pp"] == [0, 0]
