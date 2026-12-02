import json

import pytest

from scripts.experiments.demo2_notice_preflight import decide, replay
from scripts.experiments.demo2_notice_scope import SPEC, assess, ceilings, public, scope


def test_only_latest_same_round_still_loses_the_unchanged_clause():
    spec=json.loads(SPEC.read_bytes())
    c=next(c for c in spec['cases'] if c['id']=='corrected')
    all_docs=public(spec,c)
    selected=scope(all_docs,c['round'],c['asof'])
    limit=ceilings(all_docs,selected,c)
    assert limit['asof_latest']==[]
    assert limit['scoped_latest']==['领文件末日','开标时间']
    assert len(limit['scoped_all'])==3


@pytest.mark.parametrize('refs,passes',[(['a'],False),(['b'],False),(['a','b'],True),
                                         (['a','b','c'],False),(['a','b','b'],False)])
def test_retained_field_requires_two_current_receipts(refs,passes):
    s=assess({'渠道':{'值':'远程','据':refs}},{'渠道':['远程',['a','b']]},['a','b','c'],['a','b'])
    assert s['handoff']==passes


def test_missing_is_local_to_project_round_and_time():
    entry=dict(project='X',parent='服务（二次）',ref='d',date='2025-06-10',body_present=False)
    assert decide([entry],'X','服务(二次)','2025-06-10')==dict(decision='request_body',refs=['d'])
    for project,parent,date in [('Y','服务(二次)','2025-06-10'),('X','服务','2025-06-10'),('X','服务(二次)','2025-06-09')]:
        assert decide([entry],project,parent,date)['decision']=='no_source'
    entry['parent']=None
    assert decide([entry],'X','服务','2025-06-10')['decision']=='clarify_scope'


def test_second_amendment_is_not_itself_a_second_tender():
    # University procurement pages identify the target project separately from the amendment title.
    row=dict(project='GPCGD241156HG288J',ref='GD',parent='广东工业大学高性能多核EDA服务器集群采购项目',
             title='广东工业大学高性能多核EDA服务器集群采购项目采购更正公告（第二次）',date='2024-11-22',body_present=False)
    assert decide([row],row['project'],row['parent'],row['date'])['decision']=='request_body'
    assert decide([row],row['project'],row['parent']+'(二次)',row['date'])['decision']=='no_source'


def test_posthoc_gate_changes_only_the_withheld_case():
    from pathlib import Path
    report=Path(__file__).resolve().parents[2]/'docs/evidence/DEMO2-NOTICE-SCOPE-20261122.json'
    rows=replay(json.loads(report.read_bytes()))['rows']
    changed=[r for r in rows if r['baseline']!=r['gated']]
    assert len(changed)==1 and changed[0]['case']=='missing' and changed[0]['gated']
    assert changed[0]['guesses_before']==3 and changed[0]['guesses_after']==0
    assert changed[0]['reused_calls']==0


def test_source_only_packet_omits_withheld_body_and_all_drafts(tmp_path):
    from zipfile import ZipFile
    from scripts.experiments.demo2_notice_blind_packet import build
    target=tmp_path/'forms.zip'
    build(target)
    with ZipFile(target) as z:
        assert set(z.namelist())=={'H4.txt','K7.txt'}
        full=z.read('H4.txt').decode('utf-8-sig')
        partial=z.read('K7.txt').decode('utf-8-sig')
    assert '6月11日9点' in full and '6月11日9点' not in partial
    for text in (full,partial):
        assert '隔离' not in text and '主控' not in text and '标准答案' not in text
        assert text.count(' |  |  | ')==3
