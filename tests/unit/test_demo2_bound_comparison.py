from scripts.experiments import demo2_bound_comparison as study
from scripts.experiments.demo2_bound_revision import grade, signature


def test_missing_evidence_does_not_become_another_reader():
    assert study.missing({"needs":["measurement:rk3568-NewIP"]},["official:Mbassador"]) == [
        "measurement:rk3568-NewIP"]


def test_cross_document_evidence_and_unknown_with_evidence_rejected():
    ds = {"M":{"M84":"async"}}
    res = {"cells":{"M.async":{"value":"yes","refs":["E84"]},
                    "M.prepend":{"value":"unknown","refs":["M84"]},
                    "M.priority":{"value":"unknown","refs":[]}}}
    assert list(study.matrix(res,ds)) == ["M.priority"]
    assert study.matrix({"cells":{}},ds) == {}


def test_negative_claim_requires_both_halves_of_the_line():
    cell = {"E.prepend":{"value":"no","refs":["E18"]}}
    assert not study.score(cell,set())["E.prepend"]
    cell["E.prepend"]["refs"].append("E19")
    assert study.score(cell,set())["E.prepend"]
    assert not study.score(cell,study.MASK["without-denial"])["E.prepend"]
    assert not grade(cell)["E.prepend"]


def test_documented_positive_is_not_generic_order_control():
    c = {"E.prepend":{"value":"yes","refs":["E351"]},
         "E.priority":{"value":"yes","refs":["E351"]}}
    scores = grade(c)
    assert scores["E.prepend"] and not scores["E.priority"]


def test_cache_depends_on_every_input_to_unary_decision():
    def key(model="A", text="old", dim="append", name="library"):
        return signature(model,[{"role":"user","content":[text,dim,name]}])
    assert len({key(),key("B"),key(text="new"),key(dim="prepend"),key(name="other")}) == 5
    assert not all(grade({}).values())
