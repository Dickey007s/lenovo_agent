"""Recompute the paired outcomes from QASPER annotations and compact call receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

from .demo2_long_document import ARMS, assess, retrieve, save, select
from .replay_demo2_manifest_v2 import digest

NAMES = ('direct', *ARMS, 'retrieved')


def audit(archive, root):
    published = json.loads(root.read_bytes()) if root.is_file() else None
    freeze = published if published is not None else json.loads((root/'freeze.json').read_bytes())
    if hashlib.sha256(archive.read_bytes()).hexdigest() != freeze['archive_sha256']:
        raise ValueError('changed archive')
    with tarfile.open(archive) as tar:
        cases = select(json.load(tar.extractfile('qasper-dev-v0.3.json')))
    if published is None and cases != freeze['cases']:
        raise ValueError('changed cases')
    index = {} if published is None else {(r['paper'],r['arm']):r for r in published['rows']}
    if published is not None and (len(index)!=len(cases)*len(NAMES) or len(index)!=len(published['rows'])):
        raise ValueError('missing or duplicate receipt')
    reports, rows = [], []
    for i,c in enumerate(cases):
        retrieved = retrieve(c['question'],c['sources'])
        reports.append(dict(paper=c['paper'],qid=c['qid'],chars=sum(map(len,c['sources'].values())),
           paragraphs=len(c['sources']), source_digest=digest(c['sources']), answer=c['answer'],
           alternatives=c['alternatives'], lexical_top_six=list(retrieved)))
        for name in NAMES:
            row=index[c['paper'],name] if published is not None else json.loads((root/f'{i}-{name}.json').read_bytes())
            if (row['arm'],row['paper'],row['qid'])!=(name,c['paper'],c['qid']):
                raise ValueError('wrong receipt')
            output=row['response']
            if name=='retrieved' and row['sources']!=list(retrieved):
                raise ValueError('wrong retrieval window')
            score=assess(output,c)
            if name=='retrieved' and score['schema'] and not set(output['refs'])<=retrieved.keys():
                score=assess(None,c)
            if row['score']!=score:
                raise ValueError('score drift')
            rows.append(row)
        direct,full=rows[-5],next(r for r in rows[-5:] if r['arm']=='full_history')
        if direct['calls'] != full['calls'][:1]:
            raise ValueError('direct answer must reuse the first call')
    totals={}
    for name in NAMES:
        rs=[r for r in rows if r['arm']==name]
        calls=[call for r in rs for call in r['calls']]
        totals[name]={k:sum(r['score'][k] for r in rs) for k in ('schema','answer_correct','citation_exact','complete_reference','handoff')}
        totals[name].update(answer_and_covered=sum(r['score']['answer_correct'] and r['score']['complete_reference'] for r in rs),
            mean_f1=sum(r['score']['best_paragraph_f1'] for r in rs)/len(rs),calls=len(calls),
            tokens=sum(call['tokens'] for call in calls) if all(type(call.get('tokens')) is int for call in calls) else None)
    by={(r['paper'],r['arm']):r['score'] for r in rows}
    pairs={}
    for name in NAMES:
        if name=='isolated': continue
        pairs[name]={}
        for criterion in ('handoff','answer_correct','answer_and_covered'):
            def passed(row):
                return row['answer_correct'] and row['complete_reference'] if criterion=='answer_and_covered' else row[criterion]
            diffs=[(c['paper'],passed(by[c['paper'],'isolated']),passed(by[c['paper'],name])) for c in cases]
            pairs[name][criterion]=dict(rescued=[p for p,a,b in diffs if a and not b],harmed=[p for p,a,b in diffs if b and not a])
    result = dict(archive_sha256=freeze['archive_sha256'],model=freeze['model'],cases=reports,rows=rows,
                totals=totals,pairs=pairs,calls_excluding_nested=sum(totals[n]['calls'] for n in NAMES if n!='direct'))
    if published is not None and published!=result:
        raise ValueError('published summary does not match recomputation')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','root','out'): p.add_argument(name,type=Path)
    a=p.parse_args()
    report=audit(a.archive,a.root)
    save(a.out,report)
    print(json.dumps(report['totals'],indent=2))
