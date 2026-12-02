"""Post-selection case study, not a grader: read the task-067 transition XML in slide order."""
from collections import Counter
import json
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn

from officeval_fix20_generate03 import OUT, CS04, sha


def inspect(path):
    slides = Presentation(str(path)).slides
    signatures = []
    for slide in slides:
        nodes = slide._element.findall(qn("p:transition"))
        effects = [x for n in nodes for x in n if isinstance(x.tag,str)
                   and x.tag not in (qn("p:sndAc"),qn("p:extLst"))]
        if len(nodes) == 1 and len(effects) == 1 and len(effects[0]) == 0:
            item = effects[0]
            signatures.append((item.tag,tuple(sorted(item.attrib.items()))))
        else:
            signatures.append(None)
    inner = [x for x in signatures[1:-1] if x is not None]
    first = signatures[0] if signatures else None
    return {"sha256":sha(path), "slides":len(slides), "flat_explicit_effects":sum(x is not None for x in signatures),
            "interior_readable":len(inner), "interior_distinct_xml_signatures":len(Counter(inner)),
            "first_and_last_xml_equal":first == signatures[-1] if first and signatures[-1] else None,
            "interior_pages_matching_first":[i for i,x in enumerate(signatures[1:-1],2) if first and x==first]}


def main():
    if not (OUT/"formal-v2"/"score-table.json").exists():
        raise RuntimeError("case study is read-only and runs only after grading")
    t = "officeval_067"
    roots = {"B":CS04/t}
    roots.update({a:OUT/a/"tasks"/t for a in ("C","D")})
    result = {}
    for arm, root in roots.items():
        receipt = json.loads((root/"result.json").read_text(encoding="utf8"))
        ppt = [k for k in receipt["files"] if k.endswith(".pptx")]
        if not ppt:
            result[arm] = {"no_candidate":True}
            continue
        if len(ppt)!=1:
            raise ValueError("expected one presentation")
        info = inspect(root/"delivery"/ppt[0])
        if info["sha256"] != receipt["files"][ppt[0]]:
            raise ValueError("unbound presentation")
        result[arm] = info
    with (OUT/"067-transition-readback.json").open("x",encoding="utf8") as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
