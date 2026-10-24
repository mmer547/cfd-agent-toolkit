#!/usr/bin/env python3
"""Preview or preserve case input files before a simpleFoam + MRF run."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
from pathlib import Path


MAX_COPY_BYTES = 20 * 1024 * 1024


class SnapshotError(RuntimeError):
    pass


def inside(root: Path, value: str | Path) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise SnapshotError(f"path outside workspace: {value}")
    return path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inputs(case: Path) -> list[Path]:
    result = []
    for root_name in ("system", "constant", "0", "0.orig", "0.org"):
        root = case / root_name
        if not root.is_dir():
            continue
        candidates = root.iterdir() if root_name == "constant" else root.rglob("*")
        for path in candidates:
            if not path.is_file():
                continue
            if path.is_symlink() or not path.resolve().is_relative_to(case):
                raise SnapshotError(f"linked or external input is not supported: {path}")
            result.append(path)
    return sorted(result)


def mesh_files(case: Path) -> list[Path]:
    root = case / "constant/polyMesh"
    if not root.is_dir():
        return []
    result = []
    for path in root.rglob("*"):
        if path.is_file():
            if path.is_symlink() or not path.resolve().is_relative_to(case):
                raise SnapshotError(f"linked or external mesh file is not supported: {path}")
            result.append(path)
    return sorted(result)


def snapshot(workspace: Path, case_arg: str, write: bool, hash_mesh: bool, run_label: str | None) -> dict:
    case = inside(workspace, case_arg)
    if not (case / "system").is_dir() or not (case / "constant").is_dir():
        raise SnapshotError(f"not a case root: {case}")
    output_parent = (case / ".cfd-runs/snapshots").resolve()
    if not output_parent.is_relative_to(case):
        raise SnapshotError("snapshot destination resolves outside selected case")
    selected = inputs(case)
    mesh = mesh_files(case)
    now = dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    output = output_parent / stamp if write else None
    files = []
    for path in selected:
        rel = path.relative_to(case)
        size = path.stat().st_size
        record = {
            "path": rel.as_posix(), "size": size, "sha256": sha256(path),
            "copied": size <= MAX_COPY_BYTES,
        }
        files.append(record)
    mesh_records = [
        {"path": p.relative_to(case).as_posix(), "size": p.stat().st_size,
         "sha256": sha256(p) if hash_mesh else None}
        for p in mesh
    ]
    manifest = {
        "schema": 1, "mode": "snapshot" if write else "preview",
        "case": str(case), "created_at_utc": now.isoformat(),
        "run_label": run_label, "snapshot": str(output) if output else None,
        "inputs": files, "mesh": mesh_records,
        "mesh_sha256_complete": hash_mesh and bool(mesh_records),
        "copy_limit_bytes_per_file": MAX_COPY_BYTES,
    }
    if write:
        assert output is not None
        output.mkdir(parents=True, exist_ok=False)
        for record in files:
            if not record["copied"]:
                continue
            rel = Path(record["path"])
            destination = output / "inputs" / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(case / rel, destination)
            if sha256(destination) != record["sha256"]:
                raise SnapshotError(f"copied file changed during snapshot: {rel}")
        (output / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--hash-mesh", action="store_true")
    parser.add_argument("--run-label")
    args = parser.parse_args(argv)
    try:
        result = snapshot(Path(args.workspace).resolve(), args.case, args.write, args.hash_mesh, args.run_label)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (SnapshotError, OSError) as exc:
        print(f"simplefoam-mrf-snapshot: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
