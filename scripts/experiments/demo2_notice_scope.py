"""Paired historical Chinese office handoff, using public, paraphrased notices only."""
import argparse
import asyncio
from itertools import permutations
import json
from pathlib import Path

import httpx

from .demo2_equal_calls import ARMS, messages, run_arm
from .demo2_long_document import save
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import digest


SPEC = Path(__file__).with_name('demo2_notice_scope_cases.json')
FIELDS = ('领文件末日','开标时间','参与方式')
FINAL = ('你核对历史归档，不办理投标。只输出 JSON，顶层为领文件末日、开标时间、参与方式；'
         '每栏是 {"值":"...","据":["文号"]}。日期 YYYY-MM-DD，时间 YYYY-MM-DD HH:MM；参与方式用远程或现场。'
         '不能从给的材料确定则填待核，指出要查的公告文号。只引适用材料；沿用原条款须同时引原公告和保留该条款的更正。'
         '只看到已发更正的目录而不知道改了什么，不要当旧值仍有效。平台名称本身不能证明供应商如何参加。')
READ = '核对你拿到的档案片段与任务要求。记录事实、适用边界、未确定项及资料编号。只返回简短 JSON。'
ABSENT = '仅见该公告目录，正文未随归档提供。'
METHODS = ('direct', *ARMS, 'scoped')


def public(spec, case):
    return {key:dict(标题=r['title'],发布日期=r['date'],内容=ABSENT if key in case['missing'] else r['body'])
            for key,r in spec['sources'].items()}


def scope(docs, target_round, asof):
    if target_round not in ('首轮','二次'):
        raise ValueError('unsupported round')
    return {key:r for key,r in docs.items() if r['发布日期']<=asof and
            ('二次' if '二次' in r['标题'] else '首轮')==target_round}


def assess(output, gold, visible, allowed):
    cells={}
    for key,(value,required) in gold.items():
        cell=output.get(key) if isinstance(output,dict) else None
        raw=cell.get('值') if isinstance(cell,dict) else None
        refs=cell.get('据') if isinstance(cell,dict) else None
        valid=isinstance(cell,dict) and set(cell)=={'值','据'} and isinstance(raw,str) and isinstance(refs,list) and all(
            isinstance(ref,str) and ref in visible for ref in refs) and len(set(refs))==len(refs)
        cells[key]=dict(value=raw==value, references=bool(valid and set(required)<=set(refs)<=set(allowed)),
            foreign=sorted(set(refs)-set(allowed)) if valid else None, invalid=not valid,
            guess=bool(valid and value=='待核' and raw!='待核'), false_stop=bool(valid and value!='待核' and raw=='待核'))
    return dict(cells=cells, handoff=isinstance(output,dict) and set(output)==set(gold) and
                all(c['value'] and c['references'] for c in cells.values()))


def ceilings(docs, relevant, case):
    available={k:r for k,r in docs.items() if r['发布日期']<=case['asof']}
    def latest(d):
        return {max(d, key=lambda k:d[k]['发布日期'])} if d else set()
    methods={'asof_latest':latest(available),'scoped_latest':latest(relevant),'scoped_all':set(relevant)}
    return {m:[k for k,(_,required) in case['gold'].items() if set(required)<=retained] for m,retained in methods.items()}


async def run(root):
    spec=json.loads(SPEC.read_bytes())
    cfg=load_env()
    root.mkdir(parents=True,exist_ok=False)
    orders=list(permutations(ARMS))[:len(spec['cases'])]
    save(root/'freeze.json',dict(spec=spec,model=cfg['LLM_MODEL'],prompts=[FINAL,READ],orders=orders,
         code=digest(Path(__file__).read_text(encoding='utf8'))))
    async with httpx.AsyncClient(base_url=cfg['LLM_BASE_URL'].rstrip('/')+'/',timeout=75,trust_env=False,
                                 headers={'Authorization':'Bearer '+cfg['LLM_API_KEY']}) as client:
        async def call(msg):
            return await invoke(client,cfg['LLM_MODEL'],msg)
        for case,order in zip(spec['cases'],orders,strict=True):
            docs=public(spec,case)
            allowed=scope(docs,case['round'],case['asof'])
            task={'待办':f"请核对项目 {spec['project']} {case['round']}截至{case['asof']}按公告记载的历史安排，交一张三栏表。"}
            def record(name,result,calls,visible):
                score=assess(result,case['gold'],visible,allowed)
                save(root/f"{case['id']}-{name}.json",dict(case=case['id'],arm=name,visible=list(visible),
                     output=result,calls=calls,score=score))
                print(case['id'],name,score['handoff'],flush=True)
            _,out,rc=await call(messages(FINAL,dict(task,sources=dict(sorted(allowed.items())))))
            record('scoped',out,[rc],allowed)
            left={key:docs[key] for key in ('J4','J8')}
            right={'J1':docs['J1']}
            for arm in order:
                result,calls,first=await run_arm(call,arm,task,left,right,final_prompt=FINAL,reader_prompt=READ)
                record(arm,result,calls,docs)
                if first: record('direct',*first,docs)


def audit(root):
    freeze=json.loads((root/'freeze.json').read_bytes())
    spec=freeze['spec']
    if spec!=json.loads(SPEC.read_bytes()): raise ValueError('source fixture changed')
    rows,limits=[],{}
    for case in spec['cases']:
        docs=public(spec,case)
        allowed=scope(docs,case['round'],case['asof'])
        limits[case['id']]=ceilings(docs,allowed,case)
        indexed={}
        for arm in METHODS:
            row=json.loads((root/f"{case['id']}-{arm}.json").read_bytes())
            visible=allowed if arm=='scoped' else docs
            if (row['case'],row['arm'],set(row['visible']))!=(case['id'],arm,set(visible)) or (
                    assess(row['output'],case['gold'],visible,allowed)!=row['score']):
                raise ValueError('incomparable or changed receipt')
            indexed[arm]=row
            rows.append(row)
        if indexed['direct']['calls']!=indexed['full_history']['calls'][:1]: raise ValueError('duplicate first draft')
    totals={}
    for arm in METHODS:
        items=[r for r in rows if r['arm']==arm]
        cells=[c for r in items for c in r['score']['cells'].values()]
        calls=[c for r in items for c in r['calls']]
        totals[arm]=dict(delivered=sum(r['score']['handoff'] for r in items),correct_values=sum(c['value'] for c in cells),
            cites=sum(c['references'] for c in cells),guesses=sum(c['guess'] for c in cells),false_stops=sum(c['false_stop'] for c in cells),
            calls=len(calls),tokens=sum(c['tokens'] for c in calls) if all(isinstance(c.get('tokens'),int) for c in calls) else None)
    return dict(freeze=freeze,rows=rows,source_coverage=limits,totals=totals)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--audit',type=Path)
    a=p.parse_args()
    if a.audit:
        result=audit(a.root)
        save(a.audit,result)
        print(result['totals'])
    else:
        asyncio.run(run(a.root))
