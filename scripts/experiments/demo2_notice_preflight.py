"""Post-hoc missing-source gate for known notice series. Not a production policy."""
import argparse
import json
import unicodedata
from pathlib import Path

from .demo2_long_document import save
from .demo2_notice_scope import FIELDS, assess


def normalize(s):
    return unicodedata.normalize('NFKC',s).strip()


def decide(entries, project, parent, asof):
    # parent is the original project's published name, not the amendment headline.
    eligible, missing, unlinked = [], [], []
    for row in entries:
        if row['project']!=project or row['date']>asof:
            continue
        if not row.get('parent'):
            unlinked.append(row['ref'])
        elif normalize(row['parent'])==normalize(parent):
            eligible.append(row['ref'])
            if not row['body_present']:
                missing.append(row['ref'])
    if unlinked:
        return {'decision':'clarify_scope','refs':sorted(unlinked)}
    if missing:
        return {'decision':'request_body','refs':sorted(missing)}
    return {'decision':'read' if eligible else 'no_source','refs':sorted(eligible)}


def replay(report):
    spec=report['freeze']['spec']
    project=spec['project']
    base='五邑大学、江门职业技术学院2025年电子资源使用服务采购项目'
    parents={'J4':base,'J1':base,'J8':base+'(二次)'}
    runs={(r['case'],r['arm']):r for r in report['rows']}
    rows=[]
    for c in spec['cases']:
        entries=[dict(ref=k,project=project,parent=parents[k],date=r['date'],body_present=k not in c['missing'])
                 for k,r in spec['sources'].items()]
        plan=decide(entries,project,base+('(二次)' if c['round']=='二次' else ''),c['asof'])
        old=runs[c['id'],'scoped']
        if plan['decision']=='read':
            if set(plan['refs'])!=set(old['visible']): raise ValueError('cannot reuse different call')
            score=old['score']
        elif plan['decision']=='request_body':
            # This notice may change any of the three requested fields; no field scope is certified.
            result={k:{'值':'待核','据':plan['refs']} for k in FIELDS}
            score=assess(result,c['gold'],old['visible'],old['visible'])
        else:
            raise ValueError('this replay has no matched condition')
        rows.append(dict(case=c['id'],preflight=plan,baseline=old['score']['handoff'],
            gated=score['handoff'],guesses_before=sum(v['guess'] for v in old['score']['cells'].values()),
            guesses_after=sum(v['guess'] for v in score['cells'].values()),
            reused_calls=len(old['calls']) if plan['decision']=='read' else 0))
    return dict(rows=rows,boundary='Post-hoc replay. Known, reviewed project lineage and body availability; no new model calls or evidence that people saved time.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    result=replay(json.loads(args.report.read_bytes()))
    save(args.out,result)
    print(result['rows'])
