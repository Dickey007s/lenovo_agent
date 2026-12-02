from officeval_hg_run import guard


def row(i, state, progress):
    return {"id":i, "state":state, "progress":progress, "target":"demo.xlsx"}


def test_verified_progress_is_not_the_same_as_completion():
    package=row("package.1","pass",1)
    todo=row("cells","fail",0.2)
    near=row("cells","fail",0.9)
    ans=guard([package,todo], [package,near], [todo], ["demo.xlsx"])
    assert ans=={"accepted":True,"improved":["cells"],"regressed":[]}


def test_unknown_is_not_evidence_to_overwrite():
    p=row("package.1","pass",1)
    old=row("a","fail",0.2)
    other=row("b","pass",1)
    assert not guard([p], [p], [], ["demo.xlsx"])["accepted"]
    assert not guard([p,old,other],[p,row("a","pass",1),row("b","unknown",0)], [old], ["demo.xlsx"])["accepted"]
