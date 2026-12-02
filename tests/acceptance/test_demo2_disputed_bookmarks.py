from scripts.experiments.demo2_disputed_bookmarks import candidates, judge_candidates, measure, parse
from scripts.experiments.demo2_common_bookmarks import merge


def test_exact_handoff_is_not_overlap_or_number_of_bookmarks():
    ranges=[(2,4),(10,10)]
    assert measure([4,10],ranges)["pass"]
    assert measure([3,4],ranges)==dict(miss=1,stray=0,invalid=0,**{"pass":False})
    assert measure([4,8],ranges)["stray"]==1
    assert measure(None,ranges)["invalid"]==1


def test_only_two_real_distinct_addresses_and_anonymous_resolution():
    assert parse({"ids":[10,4]},[4,10])==[4,10]
    for ids in ([True],[3,3],[1,2,3],[5],[]):
        assert parse({"ids":ids},[1,2,3]) is None
    assert judge_candidates([4,10],[2,4])==judge_candidates([2,4],[4,10])==[2,4,10]


def test_query_and_source_alone_determine_cards_and_no_zero_signal_trigger():
    ids,gate,top=candidates(["unrelated"]*20,"What did they discuss?")
    assert ids==list(range(12)) and not gate and top==[0,0]


def test_agreement_is_locked_but_unavailable_reviewer_is_not_an_agreement():
    assert merge([7,107],[7],[107])==[7]
    assert merge([8,10],[6],[6])==[6]
    assert merge([8,10],None,[8]) is None
    assert merge([8,10],[6],None) is None
