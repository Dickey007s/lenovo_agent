"""No scores: source, archived deliverables and deliberately changed copies."""

import json
from pathlib import Path
import tempfile
import unittest

from officeval_rg_slides import Presentation, _lanes, evaluate


HERE = Path(__file__).resolve().parent
OUTPUTS = HERE.parents[1] / "outputs"
KEY = "officeval_058"
INPUT = OUTPUTS / "ov-full-data/task_files" / KEY
UNITS = json.loads((HERE / "officeval_wo02_contracts.json").read_text(encoding="utf8"))[KEY]["units"]
NAME = UNITS[0]["name"]


def groups(path):
    return [r for r in evaluate(KEY, INPUT, path, UNITS) if r["id"].startswith("group-")]


@unittest.skipUnless((INPUT / NAME).exists(), "frozen public inputs not staged")
class TestHeadingRows(unittest.TestCase):
    def test_original_four_independent_missing_groups(self):
        rows = groups(INPUT)
        self.assertEqual(["fail"]*4, [r["state"] for r in rows])
        self.assertEqual(4, len({r["region"] for r in rows}))
        self.assertNotIn("document", {r["region"] for r in rows})

    def test_archived_first_and_final(self):
        for folder, count in [("officeval-pa20-firstcomplete-20261124", 1),
                              ("officeval-pa20-20261124-final", 2)]:
            path = OUTPUTS / folder / "PA" / KEY / "delivery"
            if not (path / NAME).exists():
                self.skipTest("archived PA data not staged")
            rows = groups(path)
            self.assertEqual(["fail"]*4, [r["state"] for r in rows])
            self.assertEqual([r["region"] for r in groups(INPUT)], [r["region"] for r in rows])
            evidence = {r["id"]:r for r in evaluate(KEY, INPUT, path, UNITS)}
            for i in (1,3,4):
                self.assertEqual("pass",evidence[f"presence-{i}"]["state"])
                self.assertEqual("pass" if count==1 else "fail",evidence[f"multiplicity-{i}"]["state"])
            self.assertEqual("fail",evidence["presence-2"]["state"])
            for index in [0,2,3]:
                self.assertIn(f"occurrences={[count]*3}", rows[index]["observed"])
                self.assertIn("inside=False", rows[index]["observed"])
            self.assertIn("occurrences=[0, 0, 0]", rows[1]["observed"])

    def test_correct_then_wrong_lane_duplicate_and_ambiguous_heading(self):
        deck = Presentation(INPUT / NAME)
        slide = deck.slides[1]
        specs = [line.split("：") for line in UNITS[0]["goal"].splitlines()[1:]]
        lanes = _lanes(deck,slide,[h for h,_ in specs])
        boxes = []
        for h, labels in specs:
            l,t,r,b = lanes[h]
            for i, label in enumerate(labels.split("、")):
                s = slide.shapes.add_textbox(l+i*((r-l)//3),t,(r-l)//4,(b-t)//2)
                s.text = label
                boxes.append(s)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            deck.save(path / NAME)
            self.assertEqual(["pass"]*4, [r["state"] for r in groups(path)])
            boxes[0].top = boxes[3].top
            boxes[4].text += boxes[4].text
            deck.save(path / NAME)
            self.assertEqual(["fail","fail","pass","pass"], [r["state"] for r in groups(path)])
            self.assertNotEqual("document", groups(path)[0]["region"])
            self.assertEqual("document", groups(path)[1]["region"])
            slide.shapes.add_textbox(0,0,1000,1000).text = specs[0][0]
            deck.save(path / NAME)
            self.assertEqual(["unknown"]*4, [r["state"] for r in groups(path)])


if __name__ == "__main__":
    unittest.main()
