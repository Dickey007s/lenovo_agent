"""Two source-only worksheets. No model drafts, expected answers or author identities."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from .demo2_notice_scope import FIELDS, SPEC, public


def worksheet(project, case, docs):
    lines=['历史档案核对', '',
           f"请为组会整理项目 {project} 的{case['round']}排期。归档时点：{case['asof']}。",
           '请独立根据包内材料填表，不查外网。不能确定的字段请说明应核对哪份材料。无需填写姓名。',
           '', '字段 | 给同事的结论 | 依据材料编号 | 有无需要补查的内容',
           *(f'{k} |  |  | ' for k in FIELDS),
           '', '你认为仅凭这些材料，交接时最容易出错的是：', '', '归档资料（据公开公告摘编）']
    for ref,r in docs.items():
        lines.extend(['',ref+'  '+r['发布日期']+'  '+r['标题'],r['内容']])
    return '\n'.join(lines)+'\n'


def build(out):
    spec=json.loads(SPEC.read_bytes())
    cases={c['id']:c for c in spec['cases']}
    with ZipFile(out,'x') as z:
        for id,name in [('corrected','H4'),('missing','K7')]:
            c=cases[id]
            z.writestr(name+'.txt',worksheet(spec['project'],c,public(spec,c)).encode('utf-8-sig'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    build(p.parse_args().out)
