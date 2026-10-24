#!/usr/bin/env python3
"""Prepare and run particle-size cases from a completed carrier-flow case."""

from __future__ import annotations

import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import sys
from typing import Any


SKILL_DIR = Path(__file__).resolve().parents[1]
CFDCTL_PATH = SKILL_DIR.parent / "cfd-case-agent" / "scripts" / "cfdctl.py"
PATCH_TOKEN = b"{{INJECTION_PATCH}}"
DIAMETER_TOKEN = b"{{PARTICLE_DIAMETER_M}}"
SAFE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:+-]*$")
SAFE_ENTRY = re.compile(r"^[A-Za-z_][A-Za-z0-9_.+-]*$")


class ParticleError(RuntimeError):
    pass


def _load_cfdctl():
    spec = importlib.util.spec_from_file_location("cfd_post_particles_cfdctl", CFDCTL_PATH)
    if spec is None or spec.loader is None:
        raise ParticleError(f"cannot load cfd-case-agent controller: {CFDCTL_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _workspace_path(workspace: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ParticleError(f"{label} must be a non-empty workspace-relative path")
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ParticleError(f"{label} must be a workspace-relative path without '..': {value!r}")
    resolved = (workspace / candidate).resolve()
    if not _within(resolved, workspace):
        raise ParticleError(f"{label} resolves outside workspace: {value!r}")
    return resolved


def _reject_symlinks(root: Path, label: str) -> None:
    if root.is_symlink():
        raise ParticleError(f"{label} must not be a symlink: {root}")
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ParticleError(f"{label} contains a symlink: {path}")


def _numeric_time(name: str) -> Decimal | None:
    try:
        value = Decimal(name)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _latest_positive_time(case: Path) -> Path:
    candidates: list[tuple[Decimal, Path]] = []
    for path in case.iterdir():
        value = _numeric_time(path.name)
        if path.is_dir() and value is not None and value > 0:
            candidates.append((value, path))
    if not candidates:
        raise ParticleError("source case has no positive numeric result-time directory")
    return max(candidates, key=lambda item: item[0])[1]


def _field_path(time_dir: Path, name: str) -> Path:
    plain = time_dir / name
    compressed = time_dir / f"{name}.gz"
    found = [path for path in (plain, compressed) if path.is_file()]
    if len(found) != 1:
        raise ParticleError(
            f"expected exactly one latest-time field {name!r} or {name + '.gz'!r} "
            f"in {time_dir}; found {len(found)}"
        )
    return found[0]


def _read_foam_bytes(path: Path) -> bytes:
    return gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()


def _write_foam_bytes(path: Path, data: bytes) -> None:
    if path.suffix == ".gz":
        path.write_bytes(gzip.compress(data, mtime=0))
    else:
        path.write_bytes(data)


def _zero_location(data: bytes) -> bytes:
    pattern = re.compile(rb"\blocation\s+(?:\"[^\"]*\"|[^;\r\n]+)\s*;")
    return pattern.sub(b'location    "0";', data, count=1)


def _strip_foam_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//.*?$", "", text, flags=re.MULTILINE)


def _mesh_patches(boundary: Path) -> set[str]:
    if not boundary.is_file():
        raise ParticleError(f"source mesh boundary file is missing: {boundary}")
    text = _strip_foam_comments(boundary.read_text(encoding="utf-8", errors="replace"))
    return set(re.findall(r"(?m)^\s*([A-Za-z_][A-Za-z0-9_.:+-]*)\s*\n\s*\{", text)) - {"FoamFile"}


def _source_solver(case: Path) -> dict[str, str | None]:
    control_path = case / "system/controlDict"
    if not control_path.is_file():
        raise ParticleError(f"source controlDict is missing: {control_path}")
    control = _strip_foam_comments(
        control_path.read_text(encoding="utf-8", errors="replace")
    )

    def entry(name: str) -> str | None:
        match = re.search(
            rf"(?m)^\s*{re.escape(name)}\s+([^;\s]+)\s*;", control
        )
        return match.group(1) if match else None

    application = entry("application")
    solver = entry("solver")
    if application != "simpleFoam" and not (
        application == "foamRun" and solver == "incompressibleFluid"
    ):
        raise ParticleError(
            "source case must be simpleFoam or OpenFOAM Foundation "
            "foamRun/incompressibleFluid; "
            f"found application={application!r}, solver={solver!r}"
        )
    return {"application": application, "solver": solver}


def _named_list(request: dict[str, Any], key: str, default: list[str]) -> list[str]:
    value = request.get(key, default)
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not SAFE_ENTRY.fullmatch(item) for item in value
    ):
        raise ParticleError(f"{key} must be a list of simple OpenFOAM entry names")
    if len(set(value)) != len(value):
        raise ParticleError(f"{key} contains duplicate names")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tree_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): _sha256(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _diameter_label(index: int, value: float) -> str:
    compact = format(value, ".9g").replace("+", "").replace(".", "p")
    return f"{index:03d}-d-{compact}m"


def _validate_template(template: Path, workspace: Path) -> dict[str, str]:
    required = [
        "0/p",
        "system/controlDict",
        "system/fvSchemes",
        "system/fvSolution",
        "constant/kinematicCloudProperties",
    ]
    missing = [name for name in required if not (template / name).is_file()]
    if missing:
        raise ParticleError("template is missing required files: " + ", ".join(missing))
    control = (template / "system/controlDict").read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?m)^\s*application\s+([^;\s]+)\s*;", _strip_foam_comments(control))
    application = match.group(1) if match else ""
    if application != "icoUncoupledKinematicParcelFoam":
        raise ParticleError(
            "template controlDict application must be icoUncoupledKinematicParcelFoam; "
            f"found {application or 'none'}"
        )
    cloud = (template / "constant/kinematicCloudProperties").read_bytes()
    if PATCH_TOKEN not in cloud or DIAMETER_TOKEN not in cloud:
        raise ParticleError(
            "constant/kinematicCloudProperties must contain both "
            "{{INJECTION_PATCH}} and {{PARTICLE_DIAMETER_M}}"
        )
    cfdctl = _load_cfdctl()
    identity = cfdctl.case_identity(template)
    controller = cfdctl.Controller(template, workspace_root=workspace)
    return {
        "application": application,
        **identity,
        "profile": controller.profile_id,
        "provider": controller.provider_name,
    }


def load_request(workspace: Path, request_path: Path) -> dict[str, Any]:
    resolved = request_path.resolve() if request_path.is_absolute() else (workspace / request_path).resolve()
    if not _within(resolved, workspace) or not resolved.is_file():
        raise ParticleError(f"request must be an existing file inside workspace: {request_path}")
    try:
        value = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ParticleError(f"cannot read request JSON {resolved}: {exc}") from exc
    if not isinstance(value, dict):
        raise ParticleError("request JSON root must be an object")
    return value


def plan(workspace: Path, request: dict[str, Any]) -> dict[str, Any]:
    workspace = workspace.resolve()
    source = _workspace_path(workspace, request.get("source_case"), "source_case")
    template = _workspace_path(workspace, request.get("template_case"), "template_case")
    output = _workspace_path(workspace, request.get("output"), "output")
    for path, label in ((source, "source_case"), (template, "template_case")):
        if not path.is_dir():
            raise ParticleError(f"{label} is not a directory: {path}")
        _reject_symlinks(path, label)
    if output.exists():
        raise ParticleError(f"output already exists; refusing to overwrite or merge: {output}")
    if _within(output, source) or _within(output, template):
        raise ParticleError("output must not be inside source_case or template_case")
    if _within(source, output) or _within(template, output):
        raise ParticleError("output must not contain source_case or template_case")

    patch = request.get("injection_patch")
    if not isinstance(patch, str) or not SAFE_NAME.fullmatch(patch):
        raise ParticleError("injection_patch must be a simple OpenFOAM patch name")
    patches = _mesh_patches(source / "constant/polyMesh/boundary")
    if patch not in patches:
        raise ParticleError(
            f"injection patch {patch!r} is not present in source mesh; available: {sorted(patches)}"
        )
    source_solver = _source_solver(source)

    raw_diameters = request.get("diameters_m")
    if not isinstance(raw_diameters, list) or not raw_diameters:
        raise ParticleError("diameters_m must be a non-empty explicit list")
    if any(
        isinstance(value, bool) or not isinstance(value, (int, float))
        for value in raw_diameters
    ):
        raise ParticleError("diameters_m values must be numbers")
    diameters = [float(value) for value in raw_diameters]
    if any(not math.isfinite(value) or value <= 0 for value in diameters):
        raise ParticleError("diameters_m values must be finite and positive")
    if len(set(diameters)) != len(diameters):
        raise ParticleError("diameters_m values must be unique")

    latest_fields = _named_list(request, "copy_latest_fields", ["U"])
    if "U" not in latest_fields:
        raise ParticleError("copy_latest_fields must include U")
    constant_entries = _named_list(
        request, "copy_source_constant", ["transportProperties"]
    )
    if "polyMesh" in constant_entries:
        raise ParticleError(
            "polyMesh is always copied and must not appear in copy_source_constant"
        )

    latest = _latest_positive_time(source)
    field_sources = {name: _field_path(latest, name) for name in latest_fields}
    constant_sources: dict[str, Path] = {}
    for name in constant_entries:
        path = source / "constant" / name
        if not path.exists():
            raise ParticleError(
                f"requested source constant entry is missing: constant/{name}"
            )
        if path.is_symlink():
            raise ParticleError(f"source constant entry must not be a symlink: {path}")
        constant_sources[name] = path
    if not (source / "constant/polyMesh").is_dir():
        raise ParticleError(
            "source case has no constant/polyMesh; run and reconstruct the carrier case first"
        )

    template_info = _validate_template(template, workspace)
    cases = [
        {
            "index": index,
            "diameter_m": diameter,
            "case": str(output / _diameter_label(index, diameter)),
        }
        for index, diameter in enumerate(diameters, start=1)
    ]
    return {
        "mode": "dry-run",
        "workspace": str(workspace),
        "source_case": str(source),
        "source_solver": source_solver,
        "source_latest_time": latest.name,
        "source_u": str(field_sources["U"]),
        "template_case": str(template),
        "template": template_info,
        "output": str(output),
        "injection_patch": patch,
        "diameters_m": diameters,
        "copy_latest_fields": {
            name: str(path) for name, path in field_sources.items()
        },
        "copy_source_constant": {
            name: str(path) for name, path in constant_sources.items()
        },
        "always_copy": ["constant/polyMesh"],
        "cases": cases,
        "execution": {
            "workflow": "solve",
            "controller": str(CFDCTL_PATH),
            "order": "sequential",
            "stop_on_failure": True,
        },
    }


def _copy_entry(source: Path, destination: Path) -> None:
    if destination.exists():
        if destination.is_dir():
            shutil.rmtree(destination)
        else:
            destination.unlink()
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def _substitute_template(case: Path, patch: str, diameter: float) -> None:
    cloud = case / "constant/kinematicCloudProperties"
    data = cloud.read_bytes()
    data = data.replace(PATCH_TOKEN, patch.encode("ascii"))
    data = data.replace(
        DIAMETER_TOKEN, format(diameter, ".17g").encode("ascii")
    )
    cloud.write_bytes(data)


def _stage_case(
    template: Path, destination: Path, plan_data: dict[str, Any], diameter: float
) -> None:
    shutil.copytree(template, destination)
    source = Path(plan_data["source_case"])
    _copy_entry(
        source / "constant/polyMesh", destination / "constant/polyMesh"
    )
    for name, source_name in plan_data["copy_source_constant"].items():
        _copy_entry(Path(source_name), destination / "constant" / name)
    for name, source_name in plan_data["copy_latest_fields"].items():
        source_field = Path(source_name)
        suffix = ".gz" if source_field.suffix == ".gz" else ""
        destination_field = destination / "0" / f"{name}{suffix}"
        other = destination / "0" / (name if suffix else f"{name}.gz")
        if other.exists():
            other.unlink()
        destination_field.parent.mkdir(parents=True, exist_ok=True)
        _write_foam_bytes(
            destination_field, _zero_location(_read_foam_bytes(source_field))
        )
    _substitute_template(
        destination, plan_data["injection_patch"], diameter
    )


def execute(workspace: Path, plan_data: dict[str, Any]) -> dict[str, Any]:
    workspace = workspace.resolve()
    output = Path(plan_data["output"])
    template = Path(plan_data["template_case"])
    if output.exists():
        raise ParticleError(
            f"output appeared after planning; refusing to overwrite: {output}"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(str(output).encode()).hexdigest()[:10]
    staging = output.parent / f".{output.name}.staging-{digest}"
    if staging.exists():
        raise ParticleError(
            "staging path already exists; inspect and remove it before retrying: "
            f"{staging}"
        )
    staging.mkdir()
    try:
        for case_info in plan_data["cases"]:
            destination = staging / Path(case_info["case"]).name
            _stage_case(
                template, destination, plan_data, case_info["diameter_m"]
            )
        staging.replace(output)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        raise

    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest_path = output / "manifest.json"
    manifest: dict[str, Any] = {
        **plan_data,
        "mode": "execute",
        "run_id": run_id,
        "status": "preflighting",
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "results": [],
    }
    manifest_path.write_text(_json(manifest) + "\n", encoding="utf-8")
    cfdctl = _load_cfdctl()
    controllers = []
    try:
        for case_info in plan_data["cases"]:
            case_path = output / Path(case_info["case"]).name
            controller = cfdctl.Controller(
                case_path, workspace_root=workspace
            )
            controller_plan = controller.plan("solve")
            if controller_plan["blocking_issues"]:
                raise ParticleError(
                    f"derived case preflight failed for {case_path.name}: "
                    + "; ".join(controller_plan["blocking_issues"])
                )
            if (
                cfdctl.application_name(case_path)
                != "icoUncoupledKinematicParcelFoam"
            ):
                raise ParticleError(
                    f"unexpected derived-case solver: {case_path}"
                )
            controllers.append(
                (case_info, case_path, controller, controller_plan)
            )
        manifest["status"] = "running"
        manifest["preflight"] = [item[3] for item in controllers]
        manifest_path.write_text(_json(manifest) + "\n", encoding="utf-8")
        for case_info, case_path, controller, _ in controllers:
            result = {
                "case": str(case_path),
                "diameter_m": case_info["diameter_m"],
                "status": "running",
            }
            manifest["results"].append(result)
            manifest_path.write_text(_json(manifest) + "\n", encoding="utf-8")
            log_dir = (
                case_path / ".cfd-runs" / "post-particles" / run_id
            )
            try:
                controller.execute_workflow("solve", log_dir)
            except Exception as exc:
                result["status"] = "failed"
                result["error"] = str(exc)
                result["log_dir"] = str(log_dir)
                manifest["status"] = "failed"
                manifest_path.write_text(
                    _json(manifest) + "\n", encoding="utf-8"
                )
                raise
            result["status"] = "completed"
            result["log_dir"] = str(log_dir)
            result["file_hashes"] = _tree_hashes(case_path / "0")
            manifest_path.write_text(
                _json(manifest) + "\n", encoding="utf-8"
            )
        manifest["status"] = "completed"
        manifest["completed_at"] = dt.datetime.now(
            dt.timezone.utc
        ).isoformat()
        manifest_path.write_text(_json(manifest) + "\n", encoding="utf-8")
        return manifest
    except Exception as exc:
        if manifest.get("status") != "failed":
            manifest["status"] = "failed"
            manifest["error"] = str(exc)
            manifest_path.write_text(
                _json(manifest) + "\n", encoding="utf-8"
            )
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workspace", type=Path, default=Path.cwd()
    )
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "run"):
        command = sub.add_parser(action)
        command.add_argument("--request", type=Path, required=True)
        if action == "run":
            command.add_argument("--execute", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    workspace = args.workspace.resolve()
    try:
        request = load_request(workspace, args.request)
        report = plan(workspace, request)
        if args.action == "run" and args.execute:
            report = execute(workspace, report)
        print(_json(report))
        return 0
    except (ParticleError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
