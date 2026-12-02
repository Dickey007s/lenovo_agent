"""Download or verify the pinned, public OfficeVal tasks without running agents."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.hf_api import RepoFile


REPO = "baidu-frontier-research/OmegaUse-OfficeVal"
REVISION = "cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5"


def digest(path, constructor, prefix=b""):
    with path.open("rb") as source:
        result = constructor(prefix)
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def verify(path, entry):
    if not path.is_file() or path.stat().st_size != entry.size:
        return False
    if entry.lfs:
        return digest(path, hashlib.sha256) == entry.lfs.sha256
    return digest(path, hashlib.sha1, f"blob {entry.size}\0".encode()) == entry.blob_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--reuse", type=Path, action="append", default=[])
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.manifest.exists():
        parser.error("use a new manifest path to preserve the earlier receipt")

    entries = sorted(
        (
            entry
            for entry in HfApi().list_repo_tree(
                REPO, repo_type="dataset", revision=REVISION, recursive=True, token=False
            )
            if isinstance(entry, RepoFile)
            and (entry.path.startswith("task_files/") or (
                entry.path.startswith("tasks/officeval_") and entry.path.endswith(".json")
            ))
        ),
        key=lambda entry: entry.path,
    )
    expected_tasks = {f"officeval_{n:03d}" for n in range(1, 101)}
    if {Path(e.path).stem for e in entries if e.path.startswith("tasks/")} != expected_tasks:
        raise ValueError("upstream inventory does not match the 100 expected tasks")

    def check(entry):
        local = args.dataset / entry.path
        ok = verify(local, entry)
        if not ok:
            for root in args.reuse:
                candidate = root / entry.path
                if verify(candidate, entry):
                    local.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(candidate, local)
                    ok = verify(local, entry)
                    break
        error = None
        if not ok and args.download:
            force = False
            for _ in range(2):
                try:
                    hf_hub_download(
                        REPO, entry.path, repo_type="dataset", revision=REVISION,
                        local_dir=args.dataset, token=False, force_download=force,
                    )
                    ok = verify(local, entry)
                    if ok:
                        error = None
                        break
                    error = "hash_mismatch"
                    force = True
                except Exception as exc:
                    error = type(exc).__name__
        return {
            "path": entry.path, "bytes": entry.size, "verified": ok,
            "digest_type": "sha256" if entry.lfs else "git_blob_sha1",
            "digest": entry.lfs.sha256 if entry.lfs else entry.blob_id,
            **({"error": error} if error else {}),
        }

    with ThreadPoolExecutor(max_workers=8) as pool:
        receipts = list(pool.map(check, entries))

    definitions = [row for row in receipts if row["path"].startswith("tasks/")]
    inputs = [row for row in receipts if row["path"].startswith("task_files/")]
    declared = set()
    for row in definitions:
        if row["verified"]:
            definition = args.dataset / row["path"]
            payload = json.loads(definition.read_text(encoding="utf-8"))
            declared.update(f"task_files/{definition.stem}/{f['dest']}" for f in payload["origin_files"])
    missing_declared = sorted(declared - {row["path"] for row in inputs if row["verified"]})
    counts = {
        "task_definitions_verified": sum(row["verified"] for row in definitions),
        "task_definitions_total": len(definitions),
        "input_files_verified": sum(row["verified"] for row in inputs),
        "input_files_total": len(inputs),
        "input_bytes_verified": sum(row["bytes"] for row in inputs if row["verified"]),
        "input_bytes_total": sum(row["bytes"] for row in inputs),
        "declared_inputs_missing": len(missing_declared),
    }
    complete = all(row["verified"] for row in receipts) and not missing_declared
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.manifest.open("x", encoding="utf-8") as stream:
        json.dump(
            {"repo": REPO, "revision": REVISION, "complete": complete, "counts": counts,
             "missing_declared": missing_declared, "files": receipts},
            stream, ensure_ascii=False, indent=2,
        )
    print(json.dumps({"complete": complete, **counts}, indent=2))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
