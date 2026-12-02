from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/experiments"))
from officeval_fix20_id_replay import resolve


def test_accept_unique_identifier_in_either_vocabulary_only_once():
    rows=[dict(key="U001", id="chart-a", state="missing",eligible=True),
          dict(key="U002", id="chart-b", state="missing",eligible=True)]
    assert resolve(rows,["chart-a","U002"])==["U001","U002"]
    for bad in (["chart-a","U001"],["chart"],[],["U003"],[None]):
        assert resolve(rows,bad) is None


def test_reject_cross_file_ambiguity_and_nonwritable_ids():
    rows=[dict(key="U001",id="chart",state="missing",eligible=True),
          dict(key="U002",id="chart",state="met",eligible=False),
          dict(key="U003",id="ambiguous",state="unknown",eligible=False)]
    assert resolve(rows,["chart"]) is None
    assert resolve(rows,["U003"]) is None
    assert resolve(rows,["U002"]) is None
    assert resolve(rows,["U001"])==["U001"]
