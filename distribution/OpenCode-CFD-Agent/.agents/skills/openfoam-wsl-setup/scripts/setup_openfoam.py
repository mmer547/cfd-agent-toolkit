#!/usr/bin/env python3
"""Windows-only, dry-run-first provisioning controller; never runs CFD cases."""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import locale
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

SKILL = Path(__file__).resolve().parents[1]
RESERVED = set("root daemon bin sys sync games man lp mail news uucp proxy www-data "
               "backup list irc _apt nobody systemd-network systemd-timesync "
               "messagebus syslog".split())


class SetupError(RuntimeError):
    pass


def decode(data: bytes) -> str:
    # WSL writes UTF-16LE on some Windows/WSL versions, UTF-8 on others.
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data:
        return data.decode("utf-16-le", errors="replace").lstrip("\ufeff")
    return data.decode("utf-8", errors="replace")


def probe(wsl: str, *args: str) -> tuple[int, str]:
    result = subprocess.run([wsl, *args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=30)
    return result.returncode, decode(result.stdout).strip()


def inspect() -> dict:
    wsl = shutil.which("wsl.exe") if os.name == "nt" else None
    state = {"windows": os.name == "nt", "wsl": wsl,
             "host_locale": locale.getlocale()[0] or "unknown",
             "ready": False, "supports_name": False, "distributions": []}
    if not wsl:
        state["blocker"] = "wsl.exe unavailable; enable/restore WSL in an administrator Windows session"
        return state
    status_code, status = probe(wsl, "--status")
    help_code, help_text = probe(wsl, "--help")
    names_code, names = probe(wsl, "--list", "--all", "--quiet")
    state.update(status_code=status_code, status=status, list_code=names_code,
                 supports_name=help_code == 0 and bool(re.search(r"--name\b", help_text)),
                 distributions=names.splitlines() if names_code == 0 else [])
    state["distributions"] = [name.strip() for name in state["distributions"] if name.strip()]
    state["ready"] = status_code == 0 and names_code == 0 and state["supports_name"]
    if status_code:
        state["blocker"] = "WSL is not ready; enable-wsl, Windows restart, or virtualization repair may be required"
    elif not state["supports_name"]:
        state["blocker"] = "WSL lacks --name support; run update-wsl then inspect again"
    elif names_code:
        state["blocker"] = "Cannot enumerate WSL names; refusing to risk an existing distribution"
    return state


def target(edition: str, version: str, user: str) -> dict:
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) or user in RESERVED:
        raise SetupError("Invalid or reserved Linux user name")
    foundation = edition == "foundation"
    pattern = r"[1-9][0-9]?" if foundation else r"[0-9]{2}(?:06|12)"
    if not re.fullmatch(pattern, version):
        raise SetupError("Foundation version must be 1..99; OpenCFD version must be YY06 or YY12")
    return {"edition": edition, "version": version, "linux_user": user,
            "provider": f"foundation-v{version}" if foundation else f"openfoam-com-v{version}",
            "base_name": f"OpenFOAM-Foundation-{version}" if foundation else f"OpenFOAM-Keysight-v{version}",
            "package": f"openfoam{version}" + ("" if foundation else "-default"),
            "bashrc": f"/opt/openfoam{version}/etc/bashrc" if foundation else f"/usr/lib/openfoam/openfoam{version}/etc/bashrc",
            "project_version": version if foundation else f"v{version}"}


def config_snapshot(workspace: Path, spec: dict) -> tuple[Path, bytes, dict]:
    config_path = (workspace / ".cfd-agent.json").resolve()
    if not config_path.is_relative_to(workspace):
        raise SetupError("Configuration resolves outside the workspace")
    before = config_path.read_bytes()
    config = json.loads(before.decode("utf-8-sig"))
    provider = spec["provider"]
    # Preserve established workflow/version semantics; setup must not invent them.
    matching = [p for p in config.get("profiles", {}).values()
                if p.get("provider") == provider
                and p.get("match", {}).get("vendor") == spec["edition"]
                and p.get("match", {}).get("version") == spec["project_version"]]
    if not matching or provider not in config.get("providers", {}):
        raise SetupError(f"No exact supported profile/provider for {provider}; configure one before installation")
    return config_path, before, config


def make_plan(workspace: Path, spec: dict, state: dict) -> dict:
    config_path, _, config = config_snapshot(workspace, spec)
    name = spec["base_name"]
    names = {n.casefold() for n in state["distributions"]}
    suffix = 2
    while name.casefold() in names:
        name = f"{spec['base_name']}-{suffix}"
        suffix += 1
    return {**spec, "distribution": name, "ubuntu": "Ubuntu-24.04", "wsl_version": 2,
            "config": str(config_path), "previous_provider": config["providers"][spec["provider"]],
            "ready": state["ready"], "blocker": state.get("blocker"),
            "password": "locked; user may set locally with root passwd",
            "execute": False}


def run_directory(workspace: Path) -> Path:
    root = (workspace / ".cfd-setup").resolve()
    if not root.is_relative_to(workspace):
        raise SetupError("Log directory resolves outside the workspace")
    name = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    path = root / name
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def logged(command: list[str], workspace: Path, log: Path) -> int:
    print(f"[openfoam-wsl-setup] Running; log: {log}", file=sys.stderr, flush=True)
    with log.open("wb") as stream:
        return subprocess.run(command, cwd=workspace, stdout=stream, stderr=subprocess.STDOUT).returncode


def verify_vendor() -> None:
    manifest = json.loads((SKILL / "vendor" / "source.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        if hashlib.sha256((SKILL / "vendor" / name).read_bytes()).hexdigest() != expected:
            raise SetupError(f"Bundled upstream file changed: {name}")


def update_provider(workspace: Path, spec: dict, result: dict, run: Path,
                    snapshot: tuple[Path, bytes, dict]) -> None:
    path, before, config = snapshot
    if path.read_bytes() != before:
        raise SetupError("Config changed during installation; preserve result.json and repair provider explicitly")
    config["providers"][spec["provider"]].update(
        distribution=result["distribution"], bashrc=spec["bashrc"])
    (run / "config.before.json").write_bytes(before)
    temporary = run / "config.after.json"
    write_json(temporary, config)
    # Recheck immediately before the atomic replacement.
    if path.read_bytes() != before:
        raise SetupError("Config changed; refusing to overwrite it")
    os.replace(temporary, path)


def install(workspace: Path, spec: dict, state: dict, plan: dict) -> dict:
    if not plan["ready"]:
        raise SetupError(plan["blocker"] or "WSL is not ready")
    verify_vendor()
    powershell = shutil.which("powershell.exe")
    if not powershell:
        raise SetupError("Windows PowerShell is unavailable")
    snapshot = config_snapshot(workspace, spec)
    run = run_directory(workspace)
    record = {"status": "installing", "plan": plan, "run": str(run)}
    write_json(run / "state.json", record)
    try:
        command = [powershell, "-NoLogo", "-NoProfile", "-NonInteractive",
                   "-ExecutionPolicy", "Bypass", "-File", str(SKILL / "scripts" / "install-openfoam.ps1"),
                   "-Edition", spec["edition"], "-Version", spec["version"],
                   "-LinuxUser", spec["linux_user"], "-DistributionName", plan["distribution"],
                   "-ResultPath", str(run / "result.json")]
        code = logged(command, workspace, run / "install.log")
        if code:
            raise SetupError(f"Installer exited {code}; keep partial WSL {plan['distribution']} and inspect install.log")
        result = json.loads((run / "result.json").read_text(encoding="utf-8-sig"))
        expected = {"status": "verified", "distribution": plan["distribution"],
                    "bashrc": spec["bashrc"], "linux_user": spec["linux_user"],
                    "project_version": spec["project_version"]}
        if any(result.get(key) != value for key, value in expected.items()):
            raise SetupError("Installer result does not match the requested verified environment")
        code, names = probe(state["wsl"], "--list", "--all", "--quiet")
        if code or plan["distribution"] not in names.splitlines():
            raise SetupError("Created distribution not visible; provider configuration was not changed")
        bash = (f". {spec['bashrc']} && test \"$WM_PROJECT_VERSION\" = '{spec['project_version']}' "
                '&& test -n "$WM_PROJECT_DIR" && command -v blockMesh >/dev/null '
                '&& blockMesh -help >/dev/null 2>&1')
        # Installation verification only: no case data or mesh operation.
        code, output = probe(state["wsl"], "--distribution", plan["distribution"],
                             "--user", spec["linux_user"], "--", "bash", "-lc", bash)
        if code:
            raise SetupError(f"Post-install verification failed ({code}): {output}")
        update_provider(workspace, spec, result, run, snapshot)
        record.update(status="complete", result=result, config_updated=True,
                      password_command=f"wsl.exe --distribution {plan['distribution']} --user root -- passwd {spec['linux_user']}")
    except Exception as exc:
        record.update(status="failed", error=str(exc), config_updated=False)
        write_json(run / "state.json", record)
        raise SetupError(f"{exc}; run records: {run}") from exc
    write_json(run / "state.json", record)
    return record


def service(workspace: Path, action: str, execute: bool) -> dict:
    arguments = ["--install", "--no-distribution"] if action == "enable-wsl" else ["--update"]
    value = {"command": ["wsl.exe", *arguments], "execute": execute,
             "next": "Restart Windows if required, then inspect; no automatic continuation"}
    if not execute:
        return value
    if os.name != "nt" or not ctypes.windll.shell32.IsUserAnAdmin():
        raise SetupError("Run this controller in an administrator Windows session; no elevation was attempted")
    wsl = shutil.which("wsl.exe")
    if not wsl:
        raise SetupError("wsl.exe not found; Windows servicing must enable/restore WSL first")
    run = run_directory(workspace)
    code = logged([wsl, *arguments], workspace, run / "service.log")
    value.update(returncode=code, run=str(run), status="restart-or-inspect" if code in (0, 3010) else "failed")
    write_json(run / "state.json", value)
    if code not in (0, 3010):
        raise SetupError(f"WSL servicing exited {code}; inspect {run / 'service.log'}")
    return value


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workspace", required=True, type=Path)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    for name in ("enable-wsl", "update-wsl", "plan", "install"):
        command = commands.add_parser(name)
        if name in ("plan", "install"):
            command.add_argument("--edition", choices=("foundation", "openfoam-com"), required=True)
            command.add_argument("--version", required=True)
            command.add_argument("--linux-user", default="openfoam")
        if name != "plan":
            command.add_argument("--execute", action="store_true")
    return cli


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        workspace = args.workspace.resolve(strict=True)
        if not workspace.is_dir():
            raise SetupError("Workspace must be an existing directory")
        if args.action in ("enable-wsl", "update-wsl"):
            value = service(workspace, args.action, args.execute)
        elif args.action == "inspect":
            value = inspect()
        else:
            spec = target(args.edition, args.version, args.linux_user)
            state = inspect()
            value = make_plan(workspace, spec, state)
            if args.action == "install" and args.execute:
                value = install(workspace, spec, state, value)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (SetupError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
