import pytest
from scripts.experiments.demo2_transition_pairs import choose, packet, score
from scripts.experiments.demo2_transition_guard import trace


def test_only_same_subject_can_link_dates():
    a=packet("## 2024-09-04\n- Proposed [Alpha](https://unused)\n## 2024-09-05\n- Not selected", "2024-09-04")
    b=packet("## 2024-10-04\n- Released Beta\n- Released Alphabet", "2024-10-04")
    assert list(a["rows"])==["09:1","09:2"]
    assert choose(["Alpha","Beta"],[a,b])=={"graph":"CC","witnesses":[]}
    b["rows"]["10:4"]="- Released Alpha"
    assert choose(["Alpha"],[a,b])["witnesses"]==[{"term":"Alpha","older":["09:2"],"newer":["10:4"]}]
    with pytest.raises(ValueError):
        choose(["Alpha"],[b,a])


def test_harm_is_not_hidden_by_a_bad_wrapper():
    t=dict(fields={"x":["a","b"]},gold=[["a",["ref"],[]]],critical=[["x","b"]])
    cell={"x":{"value":"b","refs":["ref"]}}
    assert score(cell,t,{"ref":"text"})["critical"] is None
    assert score({"items":cell},t,{"ref":"text"})["critical"] is True


def test_trace_names_affected_field_but_never_certifies_a_value():
    plan={"witnesses":[{"older":["a"],"newer":["b"]}]}
    answer={"items":{"old":{"value":"deliberately false","refs":["a"]},"new":{"value":"any","refs":["b"]}}}
    assert trace(plan,answer,["old","new"])=={"status":"anchors_match_only"}
    answer["items"]["new"]["refs"]=["a","b"]
    assert trace(plan,answer,["old","new"])=={"status":"check_fields","fields":["new"]}
    assert trace({"witnesses":[]},answer,["old","new"])["status"]=="not_applicable"
