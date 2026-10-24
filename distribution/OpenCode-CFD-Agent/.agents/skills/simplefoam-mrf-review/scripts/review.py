#!/usr/bin/env python3
"""Workspace-local, read-only checks for simpleFoam + MRF cases and logs."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path


class ReviewError(RuntimeError):
    pass


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
SOLVE_RE = re.compile(
    rf"Solving for ([\w.]+), Initial residual = ({NUMBER}), Final residual = ({NUMBER})"
)
CONTINUITY_RE = re.compile(
    rf"time step continuity errors\s*:\s*sum local = ({NUMBER}),\s*global = ({NUMBER}),\s*cumulative = ({NUMBER})",
    re.IGNORECASE,
)


def inside(root: Path, value: str | Path) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise ReviewError(f"path outside workspace: {value}")
    return path


def case_path(workspace: Path, value: str) -> Path:
    case = inside(workspace, value)
    if not (case / "system").is_dir() or not (case / "constant").is_dir():
        raise ReviewError(f"not a case root: {case}")
    return case


def source(case: Path, path: Path) -> str:
    return str(path.relative_to(case)).replace("\\", "/")


def read(case: Path, path: Path) -> str | None:
    if not path.resolve().is_relative_to(case):
        raise ReviewError(f"case file resolves outside selected case: {path}")
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None


def cleaned(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", text)


def unresolved(text: str) -> bool:
    return bool(re.search(r"(?m)^\s*#(?:include|includeIfPresent|calc|codeStream|eval)\b", text))


def entry(text: str, name: str) -> str | None:
    match = re.search(rf"(?<![\w.]){re.escape(name)}\s+([^;{{}}]+);", cleaned(text))
    return match.group(1).strip() if match else None


def block(text: str, name: str) -> str | None:
    text = cleaned(text)
    match = re.search(rf"(?m)^\s*{re.escape(name)}\s*\{{", text)
    if not match:
        return None
    start = match.end()
    depth = 1
    for pos in range(start, len(text)):
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
            if depth == 0:
                return text[start:pos]
    return None


def named_blocks(text: str) -> list[str]:
    text = cleaned(text)
    return [
        match.group(1)
        for match in re.finditer(r"(?<![\w.])([A-Za-z_][\w.-]*)\s*\{", text)
        if match.group(1) != "FoamFile"
    ]


def check(status: str, evidence: str, detail: str) -> dict[str, str]:
    return {"status": status, "evidence": evidence, "detail": detail}


def field_check(case: Path, initial: Path, name: str, dimensions: str, patches: set[str] | None) -> dict[str, str]:
    path = initial / name
    text = read(case, path)
    label = source(case, path)
    if text is None:
        return check("blocker", label, "required field is missing")
    if unresolved(text):
        return check("not_assessed", label, "field contains an unresolved directive")
    found = entry(text, "dimensions")
    if found != dimensions:
        return check("blocker" if found else "not_assessed", label, f"dimensions={found!r}; expected {dimensions}")
    boundary = block(text, "boundaryField")
    if boundary is None:
        return check("not_assessed", label, "boundaryField could not be parsed")
    names = set(named_blocks(boundary))
    if patches is None:
        return check("not_assessed", label, "mesh boundary patch list is unavailable")
    missing = sorted(patches - names)
    extra = sorted(names - patches)
    if missing or extra:
        return check("blocker", label, f"patch mismatch: missing={missing}, extra={extra}")
    return check("pass", label, f"dimensions and {len(patches)} patch names match")


def preflight(case: Path, criteria: dict | None) -> dict:
    checks = {}
    control_path = case / "system/controlDict"
    control = read(case, control_path)
    app = entry(control or "", "application")
    checks["solver"] = check(
        "pass" if app == "simpleFoam" else "blocker",
        source(case, control_path),
        f"application={app!r}; this tool supports application simpleFoam",
    )
    scheme_path = case / "system/fvSchemes"
    schemes = read(case, scheme_path)
    ddt = block(schemes or "", "ddtSchemes")
    steady = entry(ddt or "", "default")
    checks["steady_state"] = check(
        "pass" if steady == "steadyState" else ("not_assessed" if steady is None else "blocker"),
        source(case, scheme_path),
        f"ddtSchemes.default={steady!r}",
    )
    solution_path = case / "system/fvSolution"
    solution = read(case, solution_path)
    checks["simple_controls"] = check(
        "pass" if block(solution or "", "SIMPLE") is not None else "not_assessed",
        source(case, solution_path),
        "SIMPLE block found" if block(solution or "", "SIMPLE") is not None else "SIMPLE block not found",
    )
    initial = next((case / name for name in ("0", "0.orig", "0.org") if (case / name).is_dir()), case / "0")
    boundary_path = case / "constant/polyMesh/boundary"
    boundary = read(case, boundary_path)
    patches = set(named_blocks(boundary)) if boundary is not None and not unresolved(boundary) else None
    checks["U"] = field_check(case, initial, "U", "[0 1 -1 0 0 0 0]", patches)
    checks["p"] = field_check(case, initial, "p", "[0 2 -2 0 0 0 0]", patches)
    checks["mesh_patches"] = check(
        "pass" if patches else "not_assessed",
        source(case, boundary_path),
        f"{len(patches)} patch names found" if patches else "mesh boundary names unavailable",
    )
    transport = case / "constant/transportProperties"
    turbulence = case / "constant/turbulenceProperties"
    momentum = case / "constant/momentumTransport"
    physics = [p for p in (transport, turbulence, momentum) if p.is_file()]
    checks["physics"] = check(
        "warning" if physics else "not_assessed",
        ", ".join(source(case, p) for p in physics) or "constant/",
        "physics files found; model and property compatibility still requires review" if physics else "physics files not found",
    )
    mrf_path = case / "constant/MRFProperties"
    mrf = read(case, mrf_path)
    if mrf is None:
        checks["mrf"] = check("blocker", source(case, mrf_path), "MRFProperties is missing")
    elif unresolved(mrf):
        checks["mrf"] = check("not_assessed", source(case, mrf_path), "unresolved MRF directive")
    else:
        zones = []
        issues = []
        cautions = []
        mesh_zones = read(case, case / "constant/polyMesh/cellZones")
        binary_zones = mesh_zones is not None and entry(mesh_zones, "format") == "binary"
        zone_evidence_missing = mesh_zones is None or binary_zones
        for name in named_blocks(mrf):
            body = block(mrf, name) or ""
            if entry(body, "cellZone") is None:
                continue
            if (entry(body, "active") or "yes").lower() in ("no", "false", "off"):
                continue
            zone = entry(body, "cellZone")
            axis = entry(body, "axis")
            origin = entry(body, "origin")
            omega = entry(body, "omega")
            zones.append({"name": name, "cellZone": zone, "axis": axis, "origin": origin, "omega": omega})
            if not all((zone, axis, origin, omega)):
                issues.append(f"{name}: required MRF entry missing")
                continue
            axis_values = re.findall(NUMBER, axis)
            if len(axis_values) != 3 or math.isclose(sum(float(x) ** 2 for x in axis_values), 0):
                issues.append(f"{name}: invalid axis")
            elif not math.isclose(sum(float(x) ** 2 for x in axis_values), 1.0, rel_tol=1e-3, abs_tol=1e-3):
                cautions.append(f"{name}: axis is not unit length")
            if len(re.findall(NUMBER, origin)) != 3:
                issues.append(f"{name}: invalid origin")
            try:
                if not math.isfinite(float(omega)):
                    issues.append(f"{name}: non-finite omega")
                elif float(omega) == 0:
                    cautions.append(f"{name}: omega is zero")
            except ValueError:
                issues.append(f"{name}: omega is not numeric")
            nonrotating = entry(body, "nonRotatingPatches")
            if nonrotating and patches is not None:
                names = re.findall(r"[A-Za-z_][\w.-]*", nonrotating)
                unknown = sorted(set(names) - patches)
                if unknown:
                    issues.append(f"{name}: nonRotatingPatches absent from mesh: {unknown}")
            if not zone_evidence_missing:
                zone_body = block(mesh_zones, zone)
                if zone_body is None:
                    issues.append(f"{name}: cellZone {zone} absent from mesh")
                else:
                    count = re.search(r"\bcellLabels\s+List<label>\s+(\d+)", zone_body)
                    if count and int(count.group(1)) == 0:
                        issues.append(f"{name}: cellZone {zone} has zero cells")
                    elif count is None:
                        zone_evidence_missing = True
        checks["mrf"] = check(
            "blocker" if issues or not zones else ("not_assessed" if zone_evidence_missing else "warning" if cautions else "pass"),
            source(case, mrf_path),
            json.dumps({"zones": zones, "issues": issues, "cautions": cautions, "mesh_zone_file": mesh_zones is not None, "zone_membership_unverified": zone_evidence_missing}),
        )
    directives = [source(case, path) for path in (control_path, scheme_path, solution_path) if (text := read(case, path)) and unresolved(text)]
    checks["dictionary_expansion"] = check(
        "not_assessed" if directives else "pass",
        ", ".join(directives) or "system/",
        "unresolved directives" if directives else "no unresolved directives in inspected system files",
    )
    has_plan = bool(
        criteria and criteria.get("max_final_residuals")
        and criteria.get("max_abs_global_continuity_final") is not None
        and criteria.get("monitor")
    )
    checks["acceptance_plan"] = check(
        "pass" if has_plan else "not_assessed",
        "criteria JSON" if criteria else "none",
        "residual, continuity, and monitor criteria provided" if has_plan else "residual, continuity, or monitored-quantity tolerance is missing",
    )
    overall = "failed" if any(v["status"] == "blocker" for v in checks.values()) else "needs_review" if any(v["status"] != "pass" for v in checks.values()) else "ready"
    return {"mode": "preflight", "case": str(case), "checks": checks, "overall": overall}


def monitor_check(workspace: Path, case: Path, spec: dict) -> dict:
    path = inside(workspace, spec["path"])
    if not path.is_relative_to(case):
        raise ReviewError("monitor CSV must be inside the selected case")
    column = spec["column"]
    window = int(spec.get("window", 20))
    if window < 2:
        raise ReviewError("monitor window must be at least 2")
    if not path.is_file():
        return check("not_assessed", str(path), "monitor CSV is missing")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    try:
        values = [float(row[column]) for row in rows[-window:]]
    except (KeyError, ValueError, TypeError):
        return check("not_assessed", str(path), f"numeric column {column!r} unavailable")
    if len(values) < window or not all(math.isfinite(v) for v in values):
        return check("not_assessed", str(path), "too few finite monitor samples")
    span = max(values) - min(values)
    limit = spec.get("max_range")
    if limit is None:
        return check("not_assessed", str(path), f"range={span}; max_range absent")
    if not math.isfinite(float(limit)) or float(limit) < 0:
        raise ReviewError("monitor.max_range must be nonnegative and finite")
    return check("pass" if span <= float(limit) else "blocker", str(path), f"last {window} samples: range={span}, max_range={limit}")


def quality(workspace: Path, case: Path, log_arg: str, criteria: dict | None) -> dict:
    log = inside(workspace, log_arg)
    if not log.is_relative_to(case):
        raise ReviewError("solver log must be inside the selected case")
    raw = read(case, log)
    if raw is None:
        raise ReviewError(f"solver log missing: {log}")
    series: dict[str, list[dict]] = {}
    continuity = []
    for line in raw.splitlines():
        match = SOLVE_RE.search(line)
        if match:
            series.setdefault(match.group(1), []).append({"initial": float(match.group(2)), "final": float(match.group(3))})
        match = CONTINUITY_RE.search(line)
        if match:
            continuity.append({"local": float(match.group(1)), "global": float(match.group(2)), "cumulative": float(match.group(3))})
    checks = {}
    fatal = bool(re.search(r"FOAM FATAL ERROR|Floating point exception|Segmentation fault|\b(?:nan|inf)\b", raw, re.IGNORECASE))
    ended = bool(re.search(r"(?m)^End\s*$", raw))
    checks["completion"] = check("blocker" if fatal else "pass" if ended else "not_assessed", source(case, log), "fatal/non-finite marker" if fatal else "End marker found" if ended else "End marker not found")
    limits = (criteria or {}).get("max_final_residuals", {})
    for name, limit_value in limits.items():
        if not math.isfinite(float(limit_value)) or float(limit_value) <= 0:
            raise ReviewError(f"max_final_residuals.{name} must be positive and finite")
    if not limits:
        checks["residuals"] = check("not_assessed", source(case, log), "no field residual limits supplied")
    else:
        missing = [name for name in limits if name not in series]
        failed = [name for name, limit in limits.items() if name in series and series[name][-1]["final"] > float(limit)]
        checks["residuals"] = check("blocker" if failed else "not_assessed" if missing else "pass", source(case, log), f"missing={missing}, above_limit={failed}")
    limit = (criteria or {}).get("max_abs_global_continuity_final")
    if limit is not None and (not math.isfinite(float(limit)) or float(limit) < 0):
        raise ReviewError("max_abs_global_continuity_final must be nonnegative and finite")
    checks["continuity"] = check(
        "not_assessed" if not continuity or limit is None else "pass" if abs(continuity[-1]["global"]) <= float(limit) else "blocker",
        source(case, log),
        f"final_global={continuity[-1]['global'] if continuity else None}, limit={limit}",
    )
    spec = (criteria or {}).get("monitor")
    checks["monitor"] = monitor_check(workspace, case, spec) if spec else check("not_assessed", "none", "monitor CSV and tolerance not supplied")
    overall = "failed" if any(v["status"] == "blocker" for v in checks.values()) else "needs_review" if any(v["status"] != "pass" for v in checks.values()) else "acceptable_for_stated_criteria"
    return {
        "mode": "quality", "case": str(case), "log": str(log),
        "metrics": {"residuals": {name: {"samples": len(rows), "first": rows[0], "last": rows[-1], "final_window_range": max(r["final"] for r in rows[-20:]) - min(r["final"] for r in rows[-20:])} for name, rows in series.items()}, "continuity_samples": len(continuity), "last_continuity": continuity[-1] if continuity else None},
        "checks": checks, "overall": overall,
        "physical_validation": "not_assessed",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--case", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    before = sub.add_parser("preflight")
    before.add_argument("--criteria")
    after = sub.add_parser("quality")
    after.add_argument("--log", required=True)
    after.add_argument("--criteria")
    args = parser.parse_args(argv)
    try:
        workspace = Path(args.workspace).resolve()
        case = case_path(workspace, args.case)
        criteria = json.loads(inside(workspace, args.criteria).read_text(encoding="utf-8")) if args.criteria else None
        result = preflight(case, criteria) if args.action == "preflight" else quality(workspace, case, args.log, criteria)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ReviewError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"simplefoam-mrf-review: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
