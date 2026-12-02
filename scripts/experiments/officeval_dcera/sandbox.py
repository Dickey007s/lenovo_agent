"""Isolated Docker sandbox, OOXML integrity checker, and LibreOffice visual renderer.

Zero task-ID hardcoding. Supports .docx, .xlsx, .xlsm, .pptx, and .pdf deliverables.
All untrusted file parsing and code execution run inside the read-only-root Docker container
`officeval-lab:noble-v1` (invoked via WSL on Windows).
"""

from __future__ import annotations

import atexit
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

ALLOWED_DELIVERY_EXTS = {".docx", ".xlsx", ".xlsm", ".pptx", ".pdf"}
OOXML_ROOTS = {
    ".docx": ("word/document.xml", "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document"),
    ".xlsx": ("xl/workbook.xml", "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbook"),
    ".xlsm": ("xl/workbook.xml", "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbook"),
    ".pptx": ("ppt/presentation.xml", "{http://schemas.openxmlformats.org/presentationml/2006/main}presentation"),
}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
WSL_DISTRO = "OfficeVal-Ubuntu-24.04"
DEFAULT_IMAGE = "officeval-lab:noble-v1"
V2_IMAGE = "officeval-lab:noble-v2"
DOCKER_LIMITS = (
    "--network", "none",
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--user=65534:65534",
    "--memory=2048m",
    "--cpus=2.0",
    "--pids-limit=256",
    "--ulimit", "fsize=134217728:134217728",
    "--log-driver=none",
)

_WSL_KEEPALIVE_LOCK = threading.Lock()
_WSL_KEEPALIVE_PROC: subprocess.Popen[bytes] | None = None


def _ensure_wsl_keepalive() -> None:
    """Keep the WSL2 distro & dockerd awake during long LLM thinking calls (prevents 8s idle Exit 255)."""
    global _WSL_KEEPALIVE_PROC
    if os.name != "nt":
        return
    with _WSL_KEEPALIVE_LOCK:
        if _WSL_KEEPALIVE_PROC is not None and _WSL_KEEPALIVE_PROC.poll() is None:
            return
        _WSL_KEEPALIVE_PROC = subprocess.Popen(
            ["wsl", "-d", WSL_DISTRO, "-u", "root", "--", "sleep", "7200"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


def _cleanup_wsl_keepalive() -> None:
    global _WSL_KEEPALIVE_PROC
    with _WSL_KEEPALIVE_LOCK:
        if _WSL_KEEPALIVE_PROC is not None and _WSL_KEEPALIVE_PROC.poll() is None:
            try:
                _WSL_KEEPALIVE_PROC.terminate()
            except Exception:
                pass
        _WSL_KEEPALIVE_PROC = None


atexit.register(_cleanup_wsl_keepalive)


def to_wsl_path(path: Path) -> str:
    resolved = path.resolve()
    if os.name != "nt":
        return str(resolved)
    drive = resolved.drive
    if not re.fullmatch(r"[A-Za-z]:", drive):
        raise ValueError(f"Expected local drive path, got: {resolved}")
    rest = "/".join(resolved.parts[1:])
    return f"/mnt/{drive[0].lower()}/{rest}"


def run_docker(args: list[str], *, data: bytes | None = None, timeout: int = 120) -> subprocess.CompletedProcess[bytes]:
    if os.name == "nt":
        _ensure_wsl_keepalive()
        cmd = ["wsl", "-d", WSL_DISTRO, "-u", "root", "--", "docker", *args]
    else:
        cmd = ["docker", *args]
    return subprocess.run(cmd, input=data, capture_output=True, timeout=timeout)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_ooxml_integrity(path: Path) -> tuple[bool, list[str]]:
    """Deterministic structural & relationship check for Office files and PDFs.

    Catches broken ZIPs, wrong root tags, missing XML parts, and dangling rId
    references (the exact class of bug that causes OfficeVal grader crashes on 076).
    """
    issues: list[str] = []
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_DELIVERY_EXTS:
        return False, [f"unsupported_extension:{suffix}"]
    if not path.is_file() or path.stat().st_size == 0:
        return False, ["empty_or_missing_file"]
    if suffix == ".pdf":
        head = path.read_bytes()[:16]
        if not head.startswith(b"%PDF-"):
            return False, ["invalid_pdf_header"]
        return True, []
    try:
        with ZipFile(path) as zf:
            names = zf.namelist()
            name_set = set(names)
            if len(names) != len(name_set):
                issues.append("duplicate_zip_members")
            entry, expected_tag = OOXML_ROOTS[suffix]
            if entry not in name_set:
                return False, [f"missing_root_part:{entry}"]
            try:
                root = ET.fromstring(zf.read(entry))
            except ET.ParseError as exc:
                return False, [f"xml_parse_error:{entry}:{exc}"]
            if root.tag != expected_tag:
                issues.append(f"unexpected_root_tag:{root.tag}")
            # Verify all core XML parts parse cleanly and have valid _rels rIds.
            for part in sorted(name_set):
                if not part.endswith(".xml") or part.startswith("_rels/") or "/_rels/" in part:
                    continue
                if not re.match(r"^(word|ppt|xl)/", part):
                    continue
                try:
                    part_root = ET.fromstring(zf.read(part))
                except ET.ParseError as exc:
                    issues.append(f"xml_parse_error:{part}:{exc}")
                    continue
                p = PurePosixPath(part)
                rel_part = (p.parent / "_rels" / f"{p.name}.rels").as_posix()
                rel_ids: set[str] = set()
                if rel_part in name_set:
                    try:
                        rel_root = ET.fromstring(zf.read(rel_part))
                        rel_ids = {e.get("Id", "") for e in rel_root if e.get("Id")}
                    except ET.ParseError as exc:
                        issues.append(f"rels_parse_error:{rel_part}:{exc}")
                        continue
                for elem in part_root.iter():
                    for k, v in elem.attrib.items():
                        if k.startswith(REL_NS) and v and v not in rel_ids:
                            issues.append(f"dangling_rel:{part}:{v}")
                            break
                    if len(issues) >= 12:
                        break
                if len(issues) >= 12:
                    break
    except (BadZipFile, OSError) as exc:
        return False, [f"zip_open_error:{type(exc).__name__}:{exc}"]
    return len(issues) == 0, issues


def compute_ooxml_fingerprint(path: Path) -> dict[str, Any]:
    """Deterministic zero-LLM structural fingerprint for Preservation-Propagation tracking."""
    ext = path.suffix.lower()
    fp: dict[str, Any] = {"name": path.name, "ext": ext, "bytes": path.stat().st_size if path.is_file() else 0}
    if not path.is_file() or ext not in ALLOWED_DELIVERY_EXTS:
        return fp
    if ext == ".pdf":
        raw = path.read_bytes()
        fp["pdf_pages"] = len(re.findall(rb"/Type\s*/Page\b", raw))
        return fp
    try:
        with ZipFile(path) as zf:
            names = zf.namelist()
            if ext in (".xlsx", ".xlsm"):
                wb = ET.fromstring(zf.read("xl/workbook.xml"))
                fp["sheets"] = [s.get("name", "") for s in wb.findall(".//{*}sheet")]
                fp["charts"] = sum(1 for n in names if n.startswith("xl/charts/chart") and n.endswith(".xml"))
                fp["media_count"] = sum(1 for n in names if n.startswith("xl/media/"))
                fp["has_vba"] = "xl/vbaProject.bin" in names
                formula_count = 0
                merged_count = 0
                for n in names:
                    if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                        try:
                            sroot = ET.fromstring(zf.read(n))
                            formula_count += len(sroot.findall(".//{*}f"))
                            merged_count += len(sroot.findall(".//{*}mergeCell"))
                        except ET.ParseError:
                            pass
                fp["formula_count"] = formula_count
                fp["merged_cells"] = merged_count
            elif ext == ".pptx":
                slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
                fp["slides"] = len(slides)
                fp["media_count"] = sum(1 for n in names if n.startswith("ppt/media/"))
                transitions = 0
                shapes = 0
                for n in slides:
                    try:
                        sroot = ET.fromstring(zf.read(n))
                        if sroot.find(".//{*}transition") is not None:
                            transitions += 1
                        shapes += len(sroot.findall(".//{*}sp")) + len(sroot.findall(".//{*}pic"))
                    except ET.ParseError:
                        pass
                fp["transitions"] = transitions
                fp["shapes"] = shapes
            elif ext == ".docx":
                doc = ET.fromstring(zf.read("word/document.xml"))
                fp["paragraphs"] = len(doc.findall(".//{*}p"))
                fp["tables"] = len(doc.findall(".//{*}tbl"))
                fp["headers_footers"] = sum(
                    1 for n in names if re.fullmatch(r"word/(?:header|footer)\d+\.xml", n)
                )
                fp["media_count"] = sum(1 for n in names if n.startswith("word/media/"))
                pg_sizes = [
                    (e.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}w"),
                     e.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}h"))
                    for e in doc.findall(".//{*}pgSz")
                ]
                if pg_sizes:
                    fp["page_sizes"] = pg_sizes[:3]
    except Exception as exc:
        fp["fingerprint_error"] = type(exc).__name__
    return fp


def compute_structural_diff(input_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Compare /input Office files against /out deliverables and flag preservation alarms."""
    in_office = {
        p.name: compute_ooxml_fingerprint(p)
        for p in sorted(input_dir.iterdir())
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS
    }
    out_office = (
        {
            p.name: compute_ooxml_fingerprint(p)
            for p in sorted(out_dir.iterdir())
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS
        }
        if out_dir.is_dir()
        else {}
    )
    alarms: list[str] = []
    comparisons: list[dict[str, Any]] = []

    if not out_office:
        alarms.append("empty_output_directory")
        return {"input_files": sorted(in_office), "out_files": [], "comparisons": [], "alarms": alarms}

    if len(in_office) >= 2 and len(out_office) < len(in_office):
        in_exts = {fp["ext"] for fp in in_office.values()}
        if len(in_exts) == 1:
            alarms.append(f"missing_deliverables:in={len(in_office)},out={len(out_office)}")

    for out_name, ofp in out_office.items():
        # Match by exact name first, otherwise unique same-extension input file
        ifp = in_office.get(out_name)
        if ifp is None:
            same_ext = [v for v in in_office.values() if v["ext"] == ofp["ext"]]
            if len(same_ext) == 1:
                ifp = same_ext[0]
        entry: dict[str, Any] = {"out_file": out_name, "matched_input": ifp["name"] if ifp else None, "out": ofp}
        if ifp:
            ext = ofp["ext"]
            if ext in (".xlsx", ".xlsm"):
                f_in, f_out = int(ifp.get("formula_count", 0)), int(ofp.get("formula_count", 0))
                if f_in >= 3 and f_out < int(f_in * 0.75):
                    alarms.append(f"formula_drop:{out_name}:{f_in}->{f_out}")
                if ifp.get("has_vba") and not ofp.get("has_vba"):
                    alarms.append(f"macro_dropped:{out_name}")
                c_in, c_out = int(ifp.get("charts", 0)), int(ofp.get("charts", 0))
                if c_in > 0 and c_out < c_in:
                    alarms.append(f"chart_drop:{out_name}:{c_in}->{c_out}")
                m_in, m_out = int(ifp.get("media_count", 0)), int(ofp.get("media_count", 0))
                if m_in > 0 and m_out < m_in:
                    alarms.append(f"media_drop:{out_name}:{m_in}->{m_out}")
                entry["delta"] = {
                    "sheets_in": ifp.get("sheets"),
                    "sheets_out": ofp.get("sheets"),
                    "formulas": f"{f_in}->{f_out}",
                    "charts": f"{c_in}->{c_out}",
                }
            elif ext == ".pptx":
                s_in, s_out = int(ifp.get("slides", 0)), int(ofp.get("slides", 0))
                t_in, t_out = int(ifp.get("transitions", 0)), int(ofp.get("transitions", 0))
                m_in, m_out = int(ifp.get("media_count", 0)), int(ofp.get("media_count", 0))
                if s_in >= 3 and s_out < int(s_in * 0.6):
                    alarms.append(f"slide_count_drop:{out_name}:{s_in}->{s_out}")
                if t_in > 0 and t_out == 0:
                    alarms.append(f"transition_drop:{out_name}:{t_in}->{t_out}")
                if m_in > 0 and m_out < int(m_in * 0.5):
                    alarms.append(f"media_drop:{out_name}:{m_in}->{m_out}")
                entry["delta"] = {
                    "slides": f"{s_in}->{s_out}",
                    "transitions": f"{t_in}->{t_out}",
                    "shapes": f"{ifp.get('shapes', 0)}->{ofp.get('shapes', 0)}",
                }
            elif ext == ".docx":
                p_in, p_out = int(ifp.get("paragraphs", 0)), int(ofp.get("paragraphs", 0))
                tb_in, tb_out = int(ifp.get("tables", 0)), int(ofp.get("tables", 0))
                hf_in, hf_out = int(ifp.get("headers_footers", 0)), int(ofp.get("headers_footers", 0))
                m_in, m_out = int(ifp.get("media_count", 0)), int(ofp.get("media_count", 0))
                if p_in >= 15 and p_out < int(p_in * 0.45):
                    alarms.append(f"paragraph_collapse:{out_name}:{p_in}->{p_out}")
                if tb_in > 0 and tb_out < tb_in:
                    alarms.append(f"table_drop:{out_name}:{tb_in}->{tb_out}")
                if hf_in > 0 and hf_out == 0:
                    alarms.append(f"header_footer_drop:{out_name}:{hf_in}->{hf_out}")
                if m_in > 0 and m_out < m_in:
                    alarms.append(f"media_drop:{out_name}:{m_in}->{m_out}")
                entry["delta"] = {
                    "paragraphs": f"{p_in}->{p_out}",
                    "tables": f"{tb_in}->{tb_out}",
                    "headers_footers": f"{hf_in}->{hf_out}",
                    "media": f"{m_in}->{m_out}",
                }
        comparisons.append(entry)

    return {
        "input_files": sorted(in_office),
        "out_files": sorted(out_office),
        "comparisons": comparisons,
        "alarms": alarms,
    }


def encode_image_data_url(path: Path, max_bytes: int = 900_000) -> str | None:
    """Encode an image file to a base64 data URL for multimodal LLM calls."""
    if not path.is_file():
        return None
    suffix = path.suffix.lower()
    mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    mime = mime_map.get(suffix)
    if not mime:
        return None
    raw = path.read_bytes()
    if len(raw) > max_bytes:
        # Downscale gently inside host if PIL is available, else send if under 2.5MB.
        try:
            from io import BytesIO
            from PIL import Image

            with Image.open(BytesIO(raw)) as img:
                img = img.convert("RGB")
                img.thumbnail((1400, 1400))
                out = BytesIO()
                img.save(out, format="JPEG", quality=82)
                raw = out.getvalue()
                mime = "image/jpeg"
        except Exception:
            if len(raw) > 2_500_000:
                return None
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


@dataclass
class ExecResult:
    returncode: int
    output: str
    out_files: dict[str, str] = field(default_factory=dict)
    integrity: dict[str, list[str]] = field(default_factory=dict)


class OfficeSandbox:
    """Persistent container session per arm/task with host-mounted /out and /render dirs."""

    def __init__(
        self,
        *,
        input_dir: Path,
        work_root: Path,
        image: str = DEFAULT_IMAGE,
        read_only_out: Path | None = None,
    ) -> None:
        self.input_dir = input_dir.resolve()
        self.work_root = work_root.resolve()
        self.out_dir = self.work_root / "out"
        self.render_dir = self.work_root / "renders"
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.render_dir.mkdir(parents=True, exist_ok=True)
        self.read_only_out = read_only_out.resolve() if read_only_out else None
        self.image = image
        self.container_name = "ov-dcera-" + uuid.uuid4().hex[:16]
        self._started = False

    def __enter__(self) -> "OfficeSandbox":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()

    def start(self) -> None:
        # Use writable bind mounts (world-writable tmp subdir inside WSL/Windows) so
        # we can inspect deliverables cleanly without procfs pause hacks.
        args = [
            "run", "-d", "--name", self.container_name,
            *DOCKER_LIMITS,
            "--mount", f"type=bind,src={to_wsl_path(self.input_dir)},dst=/input,readonly",
        ]
        if self.read_only_out is not None:
            args += [
                "--mount", f"type=bind,src={to_wsl_path(self.read_only_out)},dst=/candidate,readonly",
                "--tmpfs", "/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
            ]
        else:
            args += ["--mount", f"type=bind,src={to_wsl_path(self.out_dir)},dst=/out"]
        args += [
            "--mount", f"type=bind,src={to_wsl_path(self.render_dir)},dst=/renders",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=384m,mode=1777",
            "-e", "HOME=/tmp",
            "-e", "LANG=C.UTF-8",
            "-e", "PYTHONUNBUFFERED=1",
            "-w", "/tmp",
            self.image, "sleep", "3600",
        ]
        res = run_docker(args, timeout=60)
        if res.returncode != 0:
            raise RuntimeError(f"Docker start failed: {res.stderr.decode(errors='replace')[:500]}")
        self._started = True

    def stop(self) -> None:
        if self._started:
            run_docker(["rm", "-f", self.container_name], timeout=30)
            self._started = False

    def exec_python(self, code: str, *, timeout_sec: int = 140) -> ExecResult:
        if not self._started:
            raise RuntimeError("Sandbox not started")
        clean_code = re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$", "", code).strip()
        cmd = [
            "exec", "-i", self.container_name,
            "bash", "-c",
            f"timeout -k 3 {timeout_sec} python3 -u - 2>&1 | tail -c 16000; rc=${{PIPESTATUS[0]}}; exit $rc",
        ]
        res = run_docker(cmd, data=clean_code.encode("utf-8"), timeout=timeout_sec + 30)
        err_text = res.stderr.decode(errors="replace") if res.stderr else ""
        if res.returncode != 0 and ("is not running" in err_text or "No such container" in err_text):
            # Self-heal transient container exit (bind-mounted /out and /renders are preserved).
            run_docker(["start", self.container_name], timeout=30)
            res = run_docker(cmd, data=clean_code.encode("utf-8"), timeout=timeout_sec + 30)
            err_text = res.stderr.decode(errors="replace") if res.stderr else ""
        output = res.stdout.decode(errors="replace")
        if res.returncode == 124:
            output += (
                f"\n[SANDBOX_TIMEOUT_ERROR]: Script timed out after {timeout_sec}s and was terminated! "
                "Split heavy OCR/rendering work into small batches (e.g., 3-4 pages per turn) and save intermediate results to /tmp."
            )
        elif res.returncode == 137:
            output += "\n[SANDBOX_KILLED_ERROR]: Script was killed (exit 137, OOM or hard timeout). Process smaller chunks per turn."
        if err_text.strip() and "wsl:" not in err_text.lower():
            output = (output + "\n[stderr]\n" + err_text)[-16000:]
        files, integrity = self.scan_out()
        return ExecResult(returncode=res.returncode, output=output, out_files=files, integrity=integrity)

    def quick_inventory(self) -> str:
        """Deterministic zero-LLM structural summary of /input and /candidate (or /out)."""
        script = r"""
import json, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

def describe_dir(root):
    p = Path(root)
    if not p.is_dir():
        return []
    out = []
    for f in sorted(p.iterdir()):
        if not f.is_file():
            continue
        info = {"name": f.name, "bytes": f.stat().st_size}
        ext = f.suffix.lower()
        try:
            if ext in (".xlsx", ".xlsm"):
                with zipfile.ZipFile(f) as z:
                    wb = ET.fromstring(z.read("xl/workbook.xml"))
                    info["sheets"] = [s.get("name") for s in wb.findall(".//{*}sheet")]
                    info["charts"] = sum(1 for n in z.namelist() if n.startswith("xl/charts/chart") and n.endswith(".xml"))
                    media = [n for n in z.namelist() if n.startswith("xl/media/")]
                    if media:
                        info["embedded_media"] = media[:6]
            elif ext == ".pptx":
                with zipfile.ZipFile(f) as z:
                    slides = [n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                    info["slides"] = len(slides)
            elif ext == ".docx":
                with zipfile.ZipFile(f) as z:
                    doc = ET.fromstring(z.read("word/document.xml"))
                    info["paragraphs"] = len(doc.findall(".//{*}p"))
                    info["tables"] = len(doc.findall(".//{*}tbl"))
                    media = [n for n in z.namelist() if n.startswith("word/media/")]
                    if media:
                        info["embedded_media_count"] = len(media)
        except Exception as exc:
            info["inspect_err"] = type(exc).__name__
        out.append(info)
    return out

print(json.dumps({"input": describe_dir("/input"), "candidate": describe_dir("/candidate"), "out": describe_dir("/out")}, ensure_ascii=False))
"""
        res = self.exec_python(script, timeout_sec=25)
        return res.output.strip()

    def scan_out(self) -> tuple[dict[str, str], dict[str, list[str]]]:
        """List valid-extension deliverables in /out along with OOXML integrity issues."""
        target = self.read_only_out if self.read_only_out is not None else self.out_dir
        files: dict[str, str] = {}
        integrity: dict[str, list[str]] = {}
        if not target.is_dir():
            return files, integrity
        for p in sorted(target.iterdir()):
            if not p.is_file() or p.is_symlink():
                continue
            if p.suffix.lower() not in ALLOWED_DELIVERY_EXTS:
                continue
            files[p.name] = sha256_file(p)
            ok, issues = validate_ooxml_integrity(p)
            if not ok:
                integrity[p.name] = issues
        return files, integrity

    def render_pages(self, container_file_path: str, tag: str, *, max_pages: int = 6) -> list[Path]:
        """Render a .docx/.pptx/.xlsx/.pdf inside the sandbox to PNGs via LibreOffice + pdftoppm."""
        if not self._started:
            raise RuntimeError("Sandbox not started")
        safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:40]
        script = f"""
import glob, os, shutil, subprocess, tempfile
from pathlib import Path

src = Path({container_file_path!r})
out_root = Path("/renders") / {safe_tag!r}
if out_root.exists():
    shutil.rmtree(out_root, ignore_errors=True)
out_root.mkdir(parents=True, exist_ok=True)
if not src.is_file():
    print("RENDER_MISSING")
    raise SystemExit(0)
tmp = Path(tempfile.mkdtemp(prefix="lo-"))
pdf_path = src
if src.suffix.lower() != ".pdf":
    profile = tmp / "profile"
    profile.mkdir()
    subprocess.run(
        ["soffice", "--headless", "--norestore", f"-env:UserInstallation=file://{{profile}}",
         "--convert-to", "pdf", "--outdir", str(tmp), str(src)],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
    )
    pdfs = sorted(tmp.glob("*.pdf"))
    if not pdfs:
        print("RENDER_SOFFICE_FAILED")
        raise SystemExit(0)
    pdf_path = pdfs[0]
subprocess.run(
    ["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "{max_pages}", str(pdf_path), str(out_root / "page")],
    check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45,
)
pngs = sorted(out_root.glob("page-*.png"))
print("RENDER_OK", len(pngs))
"""
        self.exec_python(script, timeout_sec=75)
        dest_dir = self.render_dir / safe_tag
        if not dest_dir.is_dir():
            return []
        return sorted(dest_dir.glob("page-*.png"))[:max_pages]

    def snapshot_out(self, dest_dir: Path) -> dict[str, str]:
        """Atomically copy all valid deliverables from /out to dest_dir."""
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        files: dict[str, str] = {}
        for p in sorted(self.out_dir.iterdir()):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS:
                shutil.copyfile(p, dest_dir / p.name)
                files[p.name] = sha256_file(dest_dir / p.name)
        return files

    def restore_out(self, src_dir: Path) -> None:
        """Restore /out to an exact prior snapshot."""
        for p in list(self.out_dir.iterdir()):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                shutil.rmtree(p)
        if src_dir.is_dir():
            for p in sorted(src_dir.iterdir()):
                if p.is_file():
                    shutil.copyfile(p, self.out_dir / p.name)


def run_probe_on_candidate(
    *,
    input_dir: Path,
    candidate_dir: Path,
    probe_code: str,
    work_root: Path,
    image: str = DEFAULT_IMAGE,
) -> tuple[int, str, dict | None]:
    """Deterministically replay a read-only audit probe against a frozen candidate folder.

    The probe sees /input (read-only) and /candidate (read-only) and must print a JSON
    object on its final stdout line (or marked by PROBE_JSON_START / PROBE_JSON_END).
    """
    with OfficeSandbox(
        input_dir=input_dir,
        work_root=work_root,
        image=image,
        read_only_out=candidate_dir,
    ) as sb:
        res = sb.exec_python(probe_code, timeout_sec=60)
    parsed = extract_probe_json(res.output)
    return res.returncode, res.output, parsed


class DualCandidateSandbox:
    """Read-only Docker sandbox mounting /input, /cand_a, and /cand_b for pairwise executable judging."""

    def __init__(
        self,
        *,
        input_dir: Path,
        cand_a_dir: Path,
        cand_b_dir: Path,
        work_root: Path,
        image: str = DEFAULT_IMAGE,
    ) -> None:
        self.input_dir = input_dir.resolve()
        self.cand_a_dir = cand_a_dir.resolve()
        self.cand_b_dir = cand_b_dir.resolve()
        self.work_root = work_root.resolve()
        self.render_dir = self.work_root / "renders"
        self.render_dir.mkdir(parents=True, exist_ok=True)
        self.image = image
        self.container_name = "ov-judge-" + uuid.uuid4().hex[:16]
        self._started = False

    def __enter__(self) -> "DualCandidateSandbox":
        args = [
            "run", "-d", "--name", self.container_name,
            *DOCKER_LIMITS,
            "--mount", f"type=bind,src={to_wsl_path(self.input_dir)},dst=/input,readonly",
            "--mount", f"type=bind,src={to_wsl_path(self.cand_a_dir)},dst=/cand_a,readonly",
            "--mount", f"type=bind,src={to_wsl_path(self.cand_b_dir)},dst=/cand_b,readonly",
            "--mount", f"type=bind,src={to_wsl_path(self.render_dir)},dst=/renders",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=384m,mode=1777",
            "-e", "HOME=/tmp",
            "-e", "LANG=C.UTF-8",
            "-w", "/tmp",
            self.image, "sleep", "3600",
        ]
        res = run_docker(args, timeout=60)
        if res.returncode != 0:
            raise RuntimeError(f"DualCandidateSandbox start failed: {res.stderr.decode(errors='replace')[:400]}")
        self._started = True
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._started:
            run_docker(["rm", "-f", self.container_name], timeout=30)
            self._started = False

    def exec_python(self, code: str, *, timeout_sec: int = 75) -> tuple[int, str]:
        clean_code = re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$", "", code).strip()
        cmd = [
            "exec", "-i", self.container_name,
            "bash", "-c",
            f"timeout -k 3 {timeout_sec} python3 - 2>&1 | tail -c 16000; exit ${{PIPESTATUS[0]}}",
        ]
        res = run_docker(cmd, data=clean_code.encode("utf-8"), timeout=timeout_sec + 25)
        err_text = res.stderr.decode(errors="replace") if res.stderr else ""
        if res.returncode != 0 and ("is not running" in err_text or "No such container" in err_text):
            run_docker(["start", self.container_name], timeout=30)
            res = run_docker(cmd, data=clean_code.encode("utf-8"), timeout=timeout_sec + 25)
        output = res.stdout.decode(errors="replace")
        return res.returncode, output

    def render_dir_pages(self, mount_root: str, files: dict[str, str], tag_prefix: str, max_total: int = 2) -> list[Path]:
        return [p for _, p in self.render_labeled_pages(mount_root, files, tag_prefix, tag_prefix, max_total=max_total)]

    def render_labeled_pages(
        self,
        mount_root: str,
        files: dict[str, str] | list[str],
        tag_prefix: str,
        label_prefix: str,
        *,
        max_total: int = 2,
        target_pages: list[int] | None = None,
        prefer_last_pages: bool = False,
    ) -> list[tuple[str, Path]]:
        labeled: list[tuple[str, Path]] = []
        file_names = sorted(files.keys()) if isinstance(files, dict) else sorted(files)
        req_pages = [int(p) for p in (target_pages or []) if int(p) >= 1][:max_total]
        for fname in file_names:
            if len(labeled) >= max_total:
                break
            if Path(fname).suffix.lower() not in ALLOWED_DELIVERY_EXTS:
                continue
            safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{tag_prefix}_{fname}")[:40]
            per_file = max(1, max_total - len(labeled))
            script = f"""
import re, shutil, subprocess, tempfile
from pathlib import Path
src = Path({f'{mount_root}/{fname}'!r})
out_root = Path('/renders') / {safe_tag!r}
shutil.rmtree(out_root, ignore_errors=True)
out_root.mkdir(parents=True, exist_ok=True)
if not src.is_file():
    raise SystemExit(0)
tmp = Path(tempfile.mkdtemp(prefix='lo-'))
pdf_path = src
if src.suffix.lower() != '.pdf':
    prof = tmp / 'p'; prof.mkdir()
    subprocess.run(['soffice','--headless','--norestore',f'-env:UserInstallation=file://{{prof}}','--convert-to','pdf','--outdir',str(tmp),str(src)], check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=55)
    pdfs = sorted(tmp.glob('*.pdf'))
    if not pdfs:
        raise SystemExit(0)
    pdf_path = pdfs[0]
# Determine exact page count via pdfinfo / pypdf / fitz
total_pages = 1
try:
    import fitz
    with fitz.open(str(pdf_path)) as doc:
        total_pages = max(1, len(doc))
except Exception:
    raw = pdf_path.read_bytes()
    total_pages = max(1, len(re.findall(rb'/Type\\s*/Page\\b', raw)))

req = {req_pages!r}
prefer_last = {bool(prefer_last_pages)!r}
limit = {per_file}
if req:
    chosen = [p for p in req if 1 <= p <= total_pages][:limit]
    if not chosen:
        chosen = list(range(1, min(total_pages, limit) + 1))
elif prefer_last and total_pages > limit:
    chosen = list(range(max(1, total_pages - limit + 1), total_pages + 1))
else:
    chosen = list(range(1, min(total_pages, limit) + 1))

for pno in chosen:
    subprocess.run(['pdftoppm','-png','-r','105','-f',str(pno),'-l',str(pno),str(pdf_path),str(out_root/f'p{{pno:03d}}')], check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=40)
"""
            self.exec_python(script, timeout_sec=75)
            dest = self.render_dir / safe_tag
            if dest.is_dir():
                for png in sorted(dest.glob("p*.png"))[:per_file]:
                    m = re.match(r"p(\d+)", png.name)
                    pno = int(m.group(1)) if m else 1
                    labeled.append((f"{label_prefix} | {fname} (page {pno})", png))
        return labeled[:max_total]


def extract_probe_json(output: str) -> dict | None:
    """Extract structured JSON verdict printed by an executable audit probe."""
    marker = re.search(r"PROBE_JSON_START\s*(\{.*?\})\s*PROBE_JSON_END", output, re.S)
    if marker:
        try:
            obj = json.loads(marker.group(1))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    # Fallback: scan lines from bottom for a valid JSON object containing "checks".
    for line in reversed(output.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict) and "checks" in obj:
                    return obj
            except json.JSONDecodeError:
                continue
    return None
