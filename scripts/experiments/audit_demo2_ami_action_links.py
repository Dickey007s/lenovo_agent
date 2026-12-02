"""Inventory the original AMI action-summary evidence; do not create new gold labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NITE = "{http://nite.sourceforge.net/}"
ANNOTATION = re.compile(r"([^#]+)#id\(([^)]+)\)")


def audit(path: Path) -> dict:
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    totals = defaultdict(int)
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        for name in sorted(names):
            if not (name.startswith("abstractive/") and name.endswith(".abssumm.xml")):
                continue
            totals["summary_files"] += 1
            meeting = Path(name).name.removesuffix(".abssumm.xml")
            actions = ET.fromstring(archive.read(name)).find("actions")
            action_ids = {child.attrib[NITE + "id"] for child in list(actions)} if actions is not None else set()
            if not action_ids:
                continue
            totals["meetings_with_actions"] += 1
            totals["action_entries"] += len(action_ids)
            link_file = f"extractive/{meeting}.summlink.xml"
            if link_file not in names:
                continue
            acts: dict[str, set[str]] = {}
            linked: dict[str, set[tuple[str, str]]] = defaultdict(set)
            for link in ET.fromstring(archive.read(link_file)):
                refs = {p.get("role"): ANNOTATION.fullmatch(p.get("href", "")) for p in link}
                target = refs.get("abstractive")
                source = refs.get("extractive")
                if target is None or target.group(2) not in action_ids or source is None:
                    continue
                filename, act_id = source.groups()
                if filename not in acts:
                    member = f"dialogueActs/{filename}"
                    acts[filename] = (
                        {node.get(NITE + "id") for node in ET.fromstring(archive.read(member)).iter()}
                        if member in names else set()
                    )
                if act_id in acts[filename]:
                    linked[target.group(2)].add((filename, act_id))
                else:
                    totals["unresolved_links_to_actions"] += 1
            totals["actions_with_resolved_links"] += len(linked)
            totals["actions_with_multiple_resolved_acts"] += sum(len(refs) > 1 for refs in linked.values())
            totals["meetings_with_resolved_action_links"] += bool(linked)
    return {"archive_sha256": digest, **dict(totals)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(audit(parser.parse_args().archive), indent=2))
