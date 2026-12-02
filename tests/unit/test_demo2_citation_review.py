import json

from scripts.experiments.audit_demo2_citations import fact_support
from scripts.experiments.review_demo2_citations import QUEUE, review, table_anchors
from scripts.experiments.run_demo2_manifest_pilot import source_contexts


def test_shared_field_or_number_does_not_prove_support():
    match = fact_support("期末余额为999999", "期末余额为1700000")
    assert match["lexical_overlap"]
    assert not match["supported"]
    assert not fact_support("金额999999元", "金额1500000元")["supported"]


def test_exact_fact_is_supported():
    assert fact_support("不开通研发权限", "特殊备注：不开通研发权限")["supported"]


def test_table_preserves_duplicate_direction_columns():
    source = source_contexts()["forte-8691e8a3837debd3"]
    anchors = table_anchors(source)
    directions = [anchor for anchor in anchors if anchor["field"] == "方向"]
    assert [a["column_1based"] for a in directions] == [3, 9]
    assert [a["value"] for a in directions] == ["借", "借"]
    assert all(a["row_number"] == 3 for a in anchors)


def test_review_is_complete_and_never_impersonates_human():
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    sources = source_contexts()
    reviewed = [review(record, sources) for record in queue["records"]]
    assert len(reviewed) == 73
    assert sum(r["citation_verdict"] == "rejected" for r in reviewed) == 70
    assert sum(r["citation_verdict"] == "ambiguous" for r in reviewed) == 3
    for result in reviewed:
        assert result["human_review_status"] == "pending"
        assert result["runtime_adopted"] is False
        for anchor in result["replacement_evidence"]:
            if "line_1based" in anchor:
                source = sources[result["source_ref"]]
                assert source.splitlines()[anchor["line_1based"] - 1] == anchor["quote"]


def test_unresolved_is_not_equivalent_to_false_fact():
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    sources = source_contexts()
    unresolved = [review(r, sources) for r in queue["records"] if r["anchor_strength"] == "unresolved"]
    assert len(unresolved) == 7
    assert all(r["fact_verdict"] == "source_supported_summary" for r in unresolved)
    assert all(r["failure_kind"] == "locator_false_negative" for r in unresolved)
