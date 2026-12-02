"""The harness contrast must not silently give the fresh writer different evidence."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/experiments"))
from officeval_fix20_generate03 import messages
from officeval_fix20_pair_attribution import summarize


def test_arms_expose_identical_words_but_distinct_context_roles():
    packet = {
        "instruction": "REPLACE_ONE_TITLE", "units": [{"name": "office.pptx"}],
        "starting_C_files": {}, "input_files": {"source.pptx": "hash"},
        "protected_item_rule": "PRESERVE_OTHER_SLIDES",
        "fix20_01_observation": "INSPECTOR_SAW_TITLE",
        "fix20_01_observation_sha256": "digest",
        "bounded_pre_edit_observation": {"shapes": "SHAPE_FROM_INSPECTION"},
    }
    c, d = (messages(packet, arm) for arm in ("C", "D"))
    words = lambda seq: "\n".join(m["content"] for m in seq)
    assert words(c) == words(d)
    assert c[0] == d[0] and c[-1] == d[-1]
    for marker in ("INSPECTOR_SAW_TITLE", "SHAPE_FROM_INSPECTION"):
        assert [m["role"] for m in c if marker in m["content"]] == ["assistant"]
        assert [m["role"] for m in d if marker in m["content"]] == ["user"]
    assert words(c).count("REPLACE_ONE_TITLE") == 1
    assert words(d).count("PRESERVE_OTHER_SLIDES") == 1


def test_rejecting_a_harmful_edit_is_not_an_improvement_over_the_seed():
    rows = [
        {"task":"a","B":40,"PC":10,"PD":40,"WC":40,"WD":40},
        {"task":"b","B":20,"PC":20,"PD":30,"WC":20,"WD":30},
        {"task":"c","B":None,"PC":60,"PD":80,"WC":60,"WD":80},
    ]
    result = summarize(rows)
    assert result["excluded"] == ["c"]
    assert result["paired_effects"] == {
        "raw_difference":20, "differential_selection":-15,
        "final_difference":5, "D_complement_oracle":5,
    }
    assert result["W_D_minus_C_leave_one_out_range"] == [0,10]
