import pytest
from scripts.experiments.demo2_minutes_obligations import candidates, formed, residual, score, UNKNOWN

FIELDS={"讨论":{"needs":[{"speaker":"A"},{"speaker":"B"}],"answers":["同意"]},
        "决议":{"needs":[{"formal":"议案"}],"answers":["已采纳"]}}
ROWS={"1":{"speaker":"A","formal":False,"text":"问题"},"2":{"speaker":"B","formal":False,"text":"同意"},
      "3":{"speaker":"","formal":True,"text":"议案已采纳"},"4":{"speaker":"","formal":True,"text":"议案已采纳"}}
SPEC={"fields":FIELDS,"truth":{"讨论":[0,[["1","2"]]],"决议":[0,[["3"],["4"]]]}}
OK={"讨论":{"值":"同意","据":["1","2"]},"决议":{"值":"已采纳","据":["4"]}}


def test_group_conjunction_equivalent_resolutions_and_no_reader_when_supported():
    assert score(SPEC,ROWS,OK)["whole"]
    assert residual(FIELDS,ROWS,OK)==(OK,[])
    missing={**OK,"讨论":{"值":"同意","据":["2"]}}
    assert not score(SPEC,ROWS,missing)["whole"]
    assert residual(FIELDS,ROWS,missing)[1]==["讨论"]


def test_only_suppress_unavailable_fact_and_retain_supported_work():
    rows={k:v for k,v in ROWS.items() if k!="2"}
    work,targets=residual(FIELDS,rows,OK)
    assert work["决议"]==OK["决议"] and targets==[]
    assert work["讨论"]=={"值":UNKNOWN,"据":[]}
    assert score(SPEC,rows,work)["whole"]
    assert score(SPEC,rows,OK)["checks"]["讨论"]["unsupported"]


def test_speaker_presence_is_not_entailment():
    decoy={**ROWS,"9":{"speaker":"B","formal":False,"text":"别的问题"}}
    out={**OK,"讨论":{"值":"同意","据":["1","9"]}}
    assert residual(FIELDS,decoy,out)[1]==[]
    assert not score(SPEC,decoy,out)["whole"]


@pytest.mark.parametrize("cell",[None,{},{"值":UNKNOWN,"据":["1"]},{"值":"同意","据":[]},
                                 {"值":"同意","据":["2","2"]},{"值":"同意","据":[{}]}])
def test_reject_bad_receipts(cell):
    assert not formed(cell,FIELDS["讨论"],ROWS)


def test_proposal_not_a_vote():
    rows={"t":{"speaker":"","formal":False,"text":"PROPOSED: 议案"}}
    assert candidates(FIELDS["决议"],rows)==[set()]
