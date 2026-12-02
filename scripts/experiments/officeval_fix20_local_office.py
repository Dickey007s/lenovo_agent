"""Narrow, source-grounded native edits for explicit DOCX/PPTX requirements."""

from __future__ import annotations

import copy
import posixpath
import re
import zipfile
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from lxml import etree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
ET.register_namespace("w", W)
ET.register_namespace("p", P)

_BORDER_ID = "docx.table.explicit_borders"
_TRANSITION_ID = "pptx.slide.transitions"
_W = lambda name: f"{{{W}}}{name}"
_P = lambda name: f"{{{P}}}{name}"
_EDGES = ("top", "left", "bottom", "right", "insideH", "insideV")
_KNOWN_EFFECTS = (
    ("fade", ()),
    ("push", (("dir", "l"),)),
    ("push", (("dir", "r"),)),
    ("push", (("dir", "u"),)),
    ("push", (("dir", "d"),)),
    ("wipe", (("dir", "l"),)),
    ("wipe", (("dir", "r"),)),
    ("wipe", (("dir", "u"),)),
    ("wipe", (("dir", "d"),)),
    ("split", (("dir", "in"), ("orient", "vert"))),
    ("split", (("dir", "out"), ("orient", "vert"))),
    ("split", (("dir", "in"), ("orient", "horz"))),
    ("split", (("dir", "out"), ("orient", "horz"))),
    ("wheel", (("spokes", "4"),)),
    ("cover", (("dir", "u"),)),
    ("uncover", (("dir", "d"),)),
)


def _local(tag: str) -> str:
    return ET.QName(tag).localname


def _kind(instruction: str, path: Path) -> str | None:
    text = instruction.casefold()
    suffix = path.suffix.casefold()
    if suffix == ".docx" and re.search(r"所有\s*表格\s*补齐\s*边框", text):
        return _BORDER_ID
    if suffix == ".pptx" and re.search(
        r"每页\s*设置\s*不同的?\s*切换动画.*开头.*结尾.*一样", text
    ):
        return _TRANSITION_ID
    return None


def _parse(xml: bytes) -> ET.Element:
    return ET.fromstring(xml)


def _border_state(root: ET.Element) -> tuple[str, str]:
    tables = root.findall(".//" + _W("tbl"))
    if not tables:
        return "unknown", "No native tables were found."
    missing = []
    for index, table in enumerate(tables, 1):
        props = table.find(_W("tblPr"))
        borders = props.find(_W("tblBorders")) if props is not None else None
        if table.find(".//" + _W("gridSpan")) is not None or table.find(".//" + _W("vMerge")) is not None:
            return "unknown", f"Table {index} has merged-cell structure requiring visual border judgment."
        if props is not None and props.find(_W("tblStyle")) is not None:
            return "unknown", f"Table {index} uses a style whose effective border rules are not resolved."
        if table.find(".//" + _W("tcBorders")) is not None:
            return "unknown", f"Table {index} contains cell-level border overrides."
        present = {_local(child.tag): child for child in borders} if borders is not None else {}
        for edge in _EDGES:
            node = present.get(edge)
            if node is None:
                missing.append(f"table {index}: {edge}")
            elif node.get(_W("val"), "").casefold() in {"nil", "none"}:
                return "unknown", f"Table {index} explicitly suppresses its {edge} border."
            elif not node.get(_W("val")):
                return "unknown", f"Table {index} has an ambiguous {edge} border definition."
    if missing:
        return "missing", "Missing explicit borders: " + ", ".join(missing)
    return "met", f"All {len(tables)} table(s) have explicit non-none border definitions."


def _transition_signature(transition: ET.Element) -> tuple | None:
    if any(_local(child.tag) not in {"fade", "push", "wipe", "split", "wheel", "cover", "uncover"}
           for child in transition):
        return None
    effects = list(transition)
    if len(effects) != 1:
        return None
    effect = effects[0]
    if len(effect):
        return None
    name = _local(effect.tag)
    attrs = tuple(sorted((k, v) for k, v in effect.attrib.items()))
    signature = (name, attrs)
    return signature if signature in _KNOWN_EFFECTS else None


def _slide_transition(root: ET.Element) -> tuple[str, tuple | None]:
    transitions = root.findall(_P("transition"))
    if len(transitions) > 1:
        return "unknown", None
    if not transitions:
        return "missing", None
    sig = _transition_signature(transitions[0])
    if sig is None:
        return "unknown", None
    if sig[0] not in {name for name, _ in _KNOWN_EFFECTS}:
        return "unknown", sig
    return "met", sig


def _pptx_roots(archive: zipfile.ZipFile) -> list[tuple[str, ET.Element]]:
    presentation = _parse(archive.read("ppt/presentation.xml"))
    rels = _parse(archive.read("ppt/_rels/presentation.xml.rels"))
    relationship_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    rel_targets = {rel.get("Id"): rel.get("Target") for rel in rels.findall(f"{{{relationship_ns}}}Relationship")}
    order = []
    rid_attr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for slide_id in presentation.findall(f".//{_P('sldId')}"):
        target = rel_targets.get(slide_id.get(rid_attr))
        if not target:
            raise ValueError("Presentation slide relationship is missing.")
        member = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                    else posixpath.join("ppt", target))
        if not member.startswith("ppt/slides/") or member not in archive.namelist():
            raise ValueError("Presentation slide relationship target is not a slide part.")
        order.append(member)
    if not order or len(set(order)) != len(order):
        raise ValueError("Presentation slide order is empty or ambiguous.")
    return [(name, _parse(archive.read(name))) for name in order]


def _ppt_state(roots: list[tuple[str, ET.Element]]) -> tuple[str, str]:
    if len(roots) < 2:
        return "unknown", "At least two native slides are required to compare opening and closing transitions."
    states = [_slide_transition(root) for _, root in roots]
    unknown = [str(i + 1) for i, (state, _) in enumerate(states) if state == "unknown"]
    signatures = [sig for _, sig in states]
    if signatures[0] is not None and signatures[-1] is not None and signatures[0] != signatures[-1]:
        return "unknown", "Opening/closing signatures conflict and are preserved; no safe endpoint edit is available."
    endpoint = signatures[0] or signatures[-1]
    seen = {endpoint} if endpoint is not None else set()
    actionable = []
    for i in range(1, len(signatures) - 1):
        sig = signatures[i]
        if sig is None:
            if states[i][0] == "missing":
                actionable.append(f"slide {i + 1}: missing transition")
            continue
        if sig in seen:
            actionable.append(f"slide {i + 1}: repeated transition signature")
        else:
            seen.add(sig)
    if signatures[0] is None or signatures[-1] is None:
        actionable.append("opening/closing transition missing")
    if actionable:
        suffix = f"; unknown slide positions retained: {', '.join(unknown)}" if unknown else ""
        return "missing", "; ".join(actionable) + suffix
    if unknown:
        return "unknown", "Unsupported/extended transition definitions retained at slides " + ", ".join(unknown)
    if all(sig is not None for sig in signatures):
        return "met", "Explicit supported effect signatures are unique on interior slides and endpoints match."
    return "unknown", "Transition layout cannot be fully assessed."


def inspect(instruction: str, path: Path) -> list[dict]:
    """Inspect only a recognized explicit requirement and native Office content."""
    requirement = _kind(instruction, Path(path))
    if requirement is None:
        return []
    try:
        with zipfile.ZipFile(path) as archive:
            if requirement == _BORDER_ID:
                root = _parse(archive.read("word/document.xml"))
                state, evidence = _border_state(root)
            else:
                state, evidence = _ppt_state(_pptx_roots(archive))
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
        state, evidence = "unknown", f"Native Office structure could not be inspected ({type(exc).__name__})."
    return [{"id": requirement, "state": state, "evidence": evidence}]


def _add_borders(root: ET.Element) -> bool:
    tables = root.findall(".//" + _W("tbl"))
    if not tables:
        return False
    for table in tables:
        props = table.find(_W("tblPr"))
        if props is None:
            props = ET.Element(_W("tblPr"))
            table.insert(0, props)
        borders = props.find(_W("tblBorders"))
        if borders is None:
            borders = ET.SubElement(props, _W("tblBorders"))
        present = {ET.QName(child.tag).localname: child for child in borders}
        for edge in _EDGES:
            node = present.get(edge)
            if node is None:
                node = ET.SubElement(borders, _W(edge))
                node.set(_W("val"), "single")
                node.set(_W("sz"), "4")
                node.set(_W("space"), "0")
                node.set(_W("color"), "auto")
    return True


def _assign_transitions(roots: list[tuple[str, ET.Element]]) -> bool:
    if len(roots) < 2:
        return False
    n = len(roots)
    states = [_slide_transition(root) for _, root in roots]
    signatures = [sig for _, sig in states]
    existing_end = signatures[0] or signatures[-1]
    if signatures[0] is not None and signatures[-1] is not None and signatures[0] != signatures[-1]:
        return False
    endpoint = existing_end
    if endpoint is None:
        endpoint = _KNOWN_EFFECTS[0]
        if endpoint is None:
            return False
    for i in (0, n - 1):
        if states[i][0] == "missing":
            signatures[i] = endpoint

    used = {endpoint}
    # Keep the first occurrence of each supported interior signature. Replace only later repeats.
    for i in range(1, n - 1):
        if states[i][0] == "unknown":
            continue
        sig = signatures[i]
        if states[i][0] == "met" and sig not in used:
            used.add(sig)
            continue
        replacement = next((candidate for candidate in _KNOWN_EFFECTS if candidate not in used), None)
        if replacement is None:
            return False
        signatures[i] = replacement
        used.add(replacement)

    for (name, root), signature in zip(roots, signatures):
        state, current = _slide_transition(root)
        if state == "unknown":
            continue
        if state == "met" and current == signature:
            continue
        old_transition = root.find(_P("transition"))
        if old_transition is not None:
            root.remove(old_transition)
        transition = ET.Element(_P("transition"), {"spd": "med"})
        effect_name, attrs = signature
        ET.SubElement(transition, _P(effect_name), dict(attrs))
        # p:transition follows p:clrMapOvr in the slide schema.
        clr = root.find(_P("clrMapOvr"))
        root.insert(list(root).index(clr) + 1 if clr is not None else len(root), transition)
    return True


def _rewrite_members(src: Path, dst: Path, replacements: dict[str, bytes]) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dst.parent, suffix=dst.suffix, delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        with zipfile.ZipFile(src) as source, zipfile.ZipFile(temp_path, "w") as target:
            for info in source.infolist():
                data = replacements.get(info.filename, source.read(info.filename))
                target.writestr(copy.copy(info), data)
        temp_path.replace(dst)
    finally:
        temp_path.unlink(missing_ok=True)


def apply(instruction: str, src: Path, dst: Path, ids: list[str]) -> list[str]:
    """Apply only selected, currently missing recognized requirements."""
    source, target = Path(src), Path(dst)
    if source.resolve() == target.resolve():
        return []
    accepted = {item["id"] for item in inspect(instruction, source) if item["state"] == "missing"}
    selected = sorted(set(ids) & accepted)
    if not selected:
        return []
    replacements: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(source) as archive:
            requirement = selected[0]
            if requirement == _BORDER_ID:
                member = "word/document.xml"
                root = _parse(archive.read(member))
                if not _add_borders(root):
                    return []
                replacements[member] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            elif requirement == _TRANSITION_ID:
                roots = _pptx_roots(archive)
                original = {name: (_slide_transition(root)[0], _slide_transition(root)[1])
                            for name, root in roots}
                if not _assign_transitions(roots):
                    return []
                replacements = {name: ET.tostring(root, encoding="utf-8", xml_declaration=True)
                                for name, root in roots
                                if original[name] != (_slide_transition(root)[0], _slide_transition(root)[1])}
            else:
                return []
        _rewrite_members(source, target, replacements)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError):
        return []
    return selected


def verify(instruction: str, src: Path, dst: Path, ids: list[str]) -> bool:
    """Require the target property and prove every non-target ZIP member is preserved."""
    source, target = Path(src), Path(dst)
    selected = set(ids) & {_kind(instruction, source)}
    if not selected or not target.is_file() or source.resolve() == target.resolve():
        return False
    try:
        before = inspect(instruction, source)
        after = inspect(instruction, target)
        if not before or not after or before[0]["state"] != "missing" or after[0]["state"] != "met":
            return False
        with TemporaryDirectory() as temp:
            replay = Path(temp) / target.name
            if apply(instruction, source, replay, list(selected)) != list(selected):
                return False
            with zipfile.ZipFile(replay) as expected, zipfile.ZipFile(target) as actual:
                if set(expected.namelist()) != set(actual.namelist()):
                    return False
                if any(expected.read(name) != actual.read(name) for name in expected.namelist()):
                    return False
            return True
    except (OSError, zipfile.BadZipFile):
        return False
