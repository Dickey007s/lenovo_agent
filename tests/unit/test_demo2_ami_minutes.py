import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts.experiments.score_demo2_ami_minutes import audit


EVIDENCE = Path(__file__).resolve().parents[2] / "docs/evidence"


@pytest.fixture()
def receipts(tmp_path):
    roots = {}
    with ZipFile(EVIDENCE / "DEMO2-AMI-MINUTES-RECEIPTS-20261122.zip") as bundle:
        for key, stage in (("holdout", "holdout"), ("minutes", "development")):
            root = tmp_path / stage
            root.mkdir()
            for name in bundle.namelist():
                if f"demo2-ami-{key}-" in name and name.endswith(".json"):
                    (root / Path(name).name).write_bytes(bundle.read(name))
            roots[stage] = root
    return roots


def test_replay_matches_published_cells(receipts):
    report = json.loads((EVIDENCE / "DEMO2-AMI-ACTION-COVERAGE-20261122.json").read_bytes())
    for stage, root in receipts.items():
        assert audit(root) == report[stage]
    for row in report["holdout"]["rows"]:
        for route, expected in (("product", 0), ("candidate", 3)):
            cells = row["results"][route]["cells"].values()
            assert len(cells) == 4
            assert sum(x["available"] for x in cells) == 3
            assert sum(x["preserved"] for x in cells) == expected
            assert row["results"][route]["todo_count"] == 0


def test_reject_different_input(receipts):
    root = receipts["holdout"]
    path = root / "freeze.json"
    frozen = json.loads(path.read_bytes())
    frozen["minutes"]["ES2006b"]["pm"] += " unrelated"
    path.write_text(json.dumps(frozen), encoding="utf8")
    with pytest.raises(ValueError, match="different or missing input"):
        audit(root)
