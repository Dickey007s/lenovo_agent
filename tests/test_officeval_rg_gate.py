from scripts.experiments.officeval_rg20 import reject_or_accept
from scripts.experiments.officeval_rg_audit import groups


def row(key, state, region="group", target="deck"):
    return dict(id=key, state=state, region=region, target=target)


def test_independent_package_cannot_trade_presence_for_uniqueness():
    group = [row("present", "fail"), row("unique", "fail")]
    before = [*group, row("old", "pass")]
    partial = [row("present","pass"), *before[1:]]
    assert not reject_or_accept(group,before,partial,["deck"],True)[0]
    fixed = [row(r["id"],"pass") for r in before]
    assert reject_or_accept(group,before,fixed,["deck"],True)[0]
    assert not reject_or_accept(group,before,fixed[:-1],["deck"],True)[0]
    assert not reject_or_accept(group,before,fixed,[],True)[0]


def test_ownership_reduces_only_resolvable_independent_failures():
    units = [dict(name="deck"),dict(name="book")]
    rows = [row("a","fail"),row("b","fail"),row("c","unknown","other"),row("d","pass","other"),
            row("e","fail","different"),row("f","fail",target="book")]
    assert [[x["id"] for x in g] for g in groups(rows,units,"independent")] == [["a","b"],["e"],["f"]]
    assert len(groups(rows,units,"coupled")) == 1
    assert len(groups(rows+[row("g","fail","document")],units,"single")) == 2
