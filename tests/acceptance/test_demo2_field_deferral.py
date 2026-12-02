from scripts.experiments.demo2_field_deferral import action,envelope,grade,learn,outcome,parse,state
from scripts.experiments.demo2_reply_prior import reply
from scripts.experiments.demo2_reply_veto import nominate,vote
from scripts.experiments.demo2_field_addresses import clauses,decode


def test_invalid_is_not_absence_and_offsets_must_be_unique_and_ordered():
    source={1:"It is not fixed, it is preliminary.",2:"Two channels."}
    assert parse([[1,"fixed"],[2,"Two"]],source)==[[1,10,15],[2,0,3]]
    assert parse([[1,"is"]],source) is None
    assert parse([[True,"fixed"]],source) is None
    assert parse([[2,"Two"],[1,"fixed"]],source) is None
    assert envelope({"fields":{"A":[],"B":[]}},["A"])=={}
    assert state([])=="empty" and state(None)=="invalid"
    assert grade(None,source,[])["f1"]==0 and grade([],source,[])["f1"]==1
    assert grade([[2,0,3]],source,[])["false_fill"]==1


def fake(s,base,review):
    def g(v):
        return dict(f1=v,exact=int(v==1),miss=0,invalid=0,false_fill=0)
    return {"state":{"A":s,"B":"one"},"grade":{
        "A":{"base":g(base),"self":g(base),"blind":g(review)},
        "B":{"base":g(1),"self":g(1),"blind":g(1)}}}


def test_learning_requires_more_than_one_lucky_meeting_and_preserves_other_field():
    r=fake("empty",0,1)
    neutral=fake("empty",0,0)
    assert learn([r,neutral,neutral],["blind"])[0][0]=="base"
    policy,_=learn([r,r,neutral],["self","blind"])
    chosen=action(r["state"],policy)
    assert chosen==("A","blind")
    assert outcome(r,chosen)["handoff"]==1
    assert action({"A":"invalid","B":"empty"},policy)==("B","blind")
    r["grade"]["A"]["blind"]["false_fill"]=1
    assert learn([r,r,neutral],["blind"])[0][0]=="base"


def test_same_turn_answer_is_possible_but_next_question_is_not_a_reply():
    r={"question":"Is it final?","context":"Speaker 0: Is it final? No.\nSpeaker 1: Will it change?\nSpeaker 2: Yes."}
    spans,kind=reply(r)
    assert kind=="same_turn" and spans==[[0,13,16]]
    v,b=clauses(r)
    assert decode(["0.1"],b)==spans and decode(["0.1","0.1"],b) is None
    assert v["speech"][0][0]=="Speaker 0"
    r["context"]=r["context"].replace(" No.","")
    assert reply(r)==([],"next_question")


def test_never_nominate_without_a_real_proposal_or_valid_initial_vote():
    assert nominate({"A":[],"B":[1]},{"A":False,"B":True})==("B","kept")
    assert nominate({"A":[1],"B":[2]},{"A":True,"B":False})==("B","held")
    assert nominate({"A":[],"B":[]},None)==(None,"invalid")
    assert vote({"votes":{"A":"false"}},["A"]) is None
