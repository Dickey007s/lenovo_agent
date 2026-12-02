from itertools import product
from math import exp

from scripts.experiments.demo2_public_graph_holdout import Minutes, pack, passing
from scripts.experiments.demo2_sequential_gain import log_e, sensitivity, support


def test_complete_meeting_but_not_duplicate_summary():
    p=Minutes()
    p.feed('<p id="outside">metadata</p><main id="meeting"><h2>Topic</h2><p id="a">A<br>B</p><p id="b">C</p></main><p id="r">repeated resolution</p>')
    a,b=pack(p)
    assert a["paragraphs"]=={"a":"A B"} and b["paragraphs"]=={"b":"C"}
    assert b["headings"]==[{"before":"b","title":"Topic"}]


def test_router_budget_is_not_free():
    good={"passed":True}
    assert passing(good,[{"tokens":90}],100)["passed"]
    assert not passing(good,[{"tokens":11},{"tokens":90}],100)["passed"]
    assert not passing(good,[{}],100)["within"]
    assert not passing(good,[{"tokens":1}]*5)["within"]


def test_e_value_and_explicit_harms():
    # A fixed prior mixture of fair bets has expected capital one under a fair sign null.
    paths=list(product((-1,1),repeat=8))
    assert abs(sum(exp(log_e(p)) for p in paths)/len(paths)-1)<1e-10
    assert log_e([1,0,-1])==log_e([1,-1])
    assert not support({"cards":[0]*20,"serial":[1]*20},tests=6)
    assert support({"cards":[1]*20,"serial":[1]*20},tests=6)
    assert log_e([1]*8,margin=.1)<log_e([1]*8,margin=0)
    assert sensitivity()[2]["first"]=={"hoeffding":None,"betting":None}
