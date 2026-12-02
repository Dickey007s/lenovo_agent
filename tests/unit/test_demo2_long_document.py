import pytest

from scripts.experiments.demo2_long_document import assess, retrieve


CASE = dict(sources={'P001':'a', 'P002':'b', 'P003':'c'}, answer='no',
            alternatives=[['P002'], ['P001','P003']])


def test_accept_alternate_annotation_as_a_set():
    assert assess(dict(answer='no', refs=['P003','P001']),CASE)['handoff']


def test_correct_answer_with_extra_paragraph_is_not_exact_but_covers():
    s=assess(dict(answer='no', refs=['P001','P002']),CASE)
    assert s['answer_correct'] and s['complete_reference'] and not s['handoff']
    assert s['best_paragraph_f1']==pytest.approx(2/3)


def test_correct_evidence_does_not_rescue_wrong_answer():
    s=assess(dict(answer='yes', refs=['P002']),CASE)
    assert s['citation_exact'] and not s['handoff']


@pytest.mark.parametrize('output',[None,{'answer':'no','refs':['P004']},{'answer':'no','refs':['P002','P002']},
                                    {'answer':'no','refs':[{'bad':True}]}])
def test_invalid_outputs_remain_in_denominator(output):
    s=assess(output,CASE)
    assert not s['schema'] and not s['handoff']


def test_retrieval_reads_the_question_not_gold_and_breaks_ties_stably():
    sources={'P003':'rate factor','P002':'rate factor','P001':'other'}
    assert list(retrieve('factor',sources,1))==['P002']
    assert list(retrieve('other',sources,1))==['P001']
