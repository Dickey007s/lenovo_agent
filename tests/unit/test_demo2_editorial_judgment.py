from scripts.experiments.demo2_editorial_judgment import CASES, grade, numeric_cards


def result(**overrides):
    return dict(action="retain_with_caveat",boundary="not_a_general_ban",
                tradeoff="Hold the local example with caveat; remove to reduce ambiguity.",
                scope_refs=["S1"],tradeoff_refs=["S2","S3"],boundary_refs=["S2"]) | overrides


def test_alternative_allowed_without_matching_historical_decision():
    verdict=grade(result(),CASES["swipe"],{"S1","S2","S3"})
    assert verdict["valid"] and verdict["scope"] and verdict["both_sides"] and verdict["boundary"]
    assert not verdict["release_match"]


def test_correct_subject_does_not_excuse_overreach():
    verdict=grade(result(boundary="general_ban"),CASES["swipe"],{"S1","S2","S3"})
    assert verdict["scope"] and verdict["overreach"] and not verdict["boundary"]


def test_only_known_numeric_ids_are_normalized_and_no_boolean_coercion():
    data,specs=numeric_cards({"swipe":{"passages":{"S1":"a","S2":"b","S3":"c"}}})
    keys=data["swipe"]["passages"]
    assert grade(result(scope_refs=["1"],tradeoff_refs=[2,"3"],boundary_refs=[2]),specs["swipe"],keys,True)["valid"]
    for bad in (True,4,"S1","01","１"):
        assert not grade(result(scope_refs=[bad],tradeoff_refs=[2,3],boundary_refs=[2]),specs["swipe"],keys,True)["valid"]
