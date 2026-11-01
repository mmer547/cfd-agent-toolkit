import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "distribution" / "OpenCode-CFD-Agent"
SKILL = PACKAGE / ".agents" / "skills" / "openfoam-wsl-setup"
SPEC = importlib.util.spec_from_file_location("setup_openfoam", SKILL / "scripts" / "setup_openfoam.py")
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)
POWERSHELL = shutil.which("powershell.exe")


class SetupTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(self.temporary.cleanup)
        self.workspace = Path(self.temporary.name).resolve()
        self.path = self.workspace / ".cfd-agent.json"
        self.path.write_bytes((PACKAGE / ".cfd-agent.json").read_bytes())
        self.before = self.path.read_bytes()
        self.spec = setup.target("foundation", "14", "openfoam")
        self.state = {"wsl": "wsl.exe", "ready": True, "distributions": []}

    def plan(self):
        return setup.make_plan(self.workspace, self.spec, self.state)

    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = setup.main(["--workspace", str(self.workspace), *args])
        self.assertEqual(code, 0)
        return json.loads(output.getvalue())

    def test_dry_runs_never_write_or_launch_installers(self):
        with patch.object(setup, "inspect", return_value=self.state), patch.object(setup, "logged") as logged:
            for action in ("plan", "install"):
                result = self.invoke(action, "--edition", "foundation", "--version", "14")
                self.assertFalse(result["execute"])
            for action in ("enable-wsl", "update-wsl"):
                self.assertFalse(self.invoke(action)["execute"])
            logged.assert_not_called()
        self.assertEqual(list(self.workspace.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_existing_names_are_preserved_and_compared_case_insensitively(self):
        self.state["distributions"] = ["openfoam-foundation-14", "OpenFOAM-Foundation-14-2", "Ubuntu"]
        self.assertEqual(self.plan()["distribution"], "OpenFOAM-Foundation-14-3")

    def test_wsl_enumeration_failure_is_not_treated_as_empty_host(self):
        replies = [(0, "ready"), (0, "--name"), (1, "failure")]
        with patch.object(setup.os, "name", "nt"), patch.object(setup.shutil, "which", return_value="wsl.exe"), patch.object(setup, "probe", side_effect=replies):
            state = setup.inspect()
        self.assertFalse(state["ready"])
        self.assertIn("enumerate", state["blocker"])

    def test_utf16_wsl_output_and_unavailable_wsl(self):
        self.assertEqual(setup.decode("Ubuntu\r\n".encode("utf-16")), "Ubuntu\r\n")
        self.assertEqual(setup.decode("Ubuntu\r\n".encode("utf-16-le")), "Ubuntu\r\n")
        with patch.object(setup.shutil, "which", return_value=None), patch.object(setup, "probe") as probe:
            self.assertFalse(setup.inspect()["ready"])
            probe.assert_not_called()

    def test_rejects_invalid_version_user_and_unsupported_profile(self):
        for edition, version, user in [("foundation", "14;id", "user"), ("openfoam-com", "2607", "user"), ("foundation", "14", "root"), ("foundation", "14", "a' ;id")]:
            with self.assertRaises(setup.SetupError):
                setup.target(edition, version, user)
        with self.assertRaisesRegex(setup.SetupError, "exact supported"):
            setup.make_plan(self.workspace, setup.target("foundation", "99", "openfoam"), self.state)
        spec = setup.target("openfoam-com", "2606", "openfoam")
        plan = setup.make_plan(self.workspace, spec, self.state)
        self.assertEqual(plan["provider"], "openfoam-com-v2606")
        self.assertEqual(plan["package"], "openfoam2606-default")

    def test_bundled_source_hashes(self):
        setup.verify_vendor()

    def simulate_install(self, code=0, status="verified", concurrent=False):
        def logged(command, workspace, log):
            run = log.parent
            setup.write_json(run / "result.json", {
                "status": status, "distribution": self.plan()["distribution"],
                "linux_user": self.spec["linux_user"], "bashrc": self.spec["bashrc"],
                "project_version": self.spec["project_version"], "password": "locked",
            })
            if concurrent:
                self.path.write_text('{"changed_by_user":true}', encoding="utf-8")
            self.assertIn("-NonInteractive", command)
            self.assertNotIn("Password", " ".join(command))
            return code
        return patch.object(setup, "logged", side_effect=logged)

    def test_verified_install_updates_only_target_provider_with_backup(self):
        with patch.object(setup.shutil, "which", return_value="powershell.exe"), self.simulate_install(), patch.object(setup, "probe", side_effect=[(0, "OpenFOAM-Foundation-14"), (0, "")]) as probe:
            result = setup.install(self.workspace, self.spec, self.state, self.plan())
        self.assertEqual(result["status"], "complete")
        after = json.loads(self.path.read_text(encoding="utf-8"))
        before = json.loads(self.before)
        self.assertEqual(after["providers"]["foundation-v14"]["distribution"], "OpenFOAM-Foundation-14")
        after["providers"]["foundation-v14"] = before["providers"]["foundation-v14"]
        self.assertEqual(after, before)
        self.assertEqual((Path(result["run"]) / "config.before.json").read_bytes(), self.before)
        verify = probe.call_args_list[1].args
        self.assertIn("openfoam", verify)
        self.assertIn("blockMesh -help", verify[-1])

    def test_failed_or_unverified_install_never_changes_config(self):
        for code, status in [(44, "failed"), (0, "created")]:
            with self.subTest(code=code, status=status), patch.object(setup.shutil, "which", return_value="powershell.exe"), self.simulate_install(code, status), patch.object(setup, "probe") as probe:
                with self.assertRaises(setup.SetupError):
                    setup.install(self.workspace, self.spec, self.state, self.plan())
                probe.assert_not_called()
            self.assertEqual(self.path.read_bytes(), self.before)
        for path in (self.workspace / ".cfd-setup").glob("*/state.json"):
            self.assertEqual(json.loads(path.read_text())["status"], "failed")

    def test_post_install_environment_failure_preserves_config(self):
        with patch.object(setup.shutil, "which", return_value="powershell.exe"), self.simulate_install(), patch.object(setup, "probe", side_effect=[(0, "OpenFOAM-Foundation-14"), (1, "bad version")]):
            with self.assertRaisesRegex(setup.SetupError, "verification failed"):
                setup.install(self.workspace, self.spec, self.state, self.plan())
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_concurrent_config_edit_is_preserved(self):
        with patch.object(setup.shutil, "which", return_value="powershell.exe"), self.simulate_install(concurrent=True), patch.object(setup, "probe", side_effect=[(0, "OpenFOAM-Foundation-14"), (0, "")]):
            with self.assertRaisesRegex(setup.SetupError, "Config changed"):
                setup.install(self.workspace, self.spec, self.state, self.plan())
        self.assertEqual(json.loads(self.path.read_text()), {"changed_by_user": True})

    def test_not_ready_cannot_launch_installer(self):
        self.state.update(ready=False, blocker="restart required")
        with patch.object(setup, "logged") as logged:
            with self.assertRaisesRegex(setup.SetupError, "restart required"):
                setup.install(self.workspace, self.spec, self.state, self.plan())
            logged.assert_not_called()
        self.assertFalse((self.workspace / ".cfd-setup").exists())

    @unittest.skipUnless(os.name == "nt", "Windows elevation API")
    def test_service_restart_boundary_and_nonadmin_failure(self):
        with patch.object(setup.ctypes.windll.shell32, "IsUserAnAdmin", return_value=0), patch.object(setup, "logged") as logged:
            with self.assertRaisesRegex(setup.SetupError, "administrator"):
                setup.service(self.workspace, "enable-wsl", True)
            logged.assert_not_called()
        with patch.object(setup.ctypes.windll.shell32, "IsUserAnAdmin", return_value=1), patch.object(setup.shutil, "which", return_value="wsl.exe"), patch.object(setup, "logged", return_value=3010) as logged:
            result = setup.service(self.workspace, "enable-wsl", True)
        self.assertEqual(result["status"], "restart-or-inspect")
        self.assertEqual(logged.call_args.args[0], ["wsl.exe", "--install", "--no-distribution"])
        self.assertEqual(logged.call_count, 1)


@unittest.skipUnless(POWERSHELL, "Windows PowerShell worker integration")
class WorkerTests(unittest.TestCase):
    def test_native_shell_script_argument_survives_windows_powershell_quoting(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
            wrapper = Path(directory) / "native-probe.ps1"
            wrapper.write_text(r"""
param($Worker, $Python)
$tokens = $null
$errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($Worker, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'Worker parse errors' }
$function = $ast.Find({param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Invoke-Wsl'}, $true)
$replacement = "& '$Python' -c 'import sys,json;print(json.dumps(sys.argv[1:]))'"
Invoke-Expression ($function.Extent.Text.Replace('& wsl.exe', $replacement))
$DistributionName = 'test-distribution'
$command = 'add-apt-repository -y "http://dl.openfoam.org/ubuntu main dev"' + "`r`n" + 'test "$WM_PROJECT_VERSION" = ''14'''
Invoke-Wsl -Command $command
""", encoding="utf-8")
            result = subprocess.run([POWERSHELL, "-NoProfile", "-File", str(wrapper),
                                     str(SKILL / "scripts" / "install-openfoam.ps1"), sys.executable], capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, setup.decode(result.stderr))
            argv = json.loads(setup.decode(result.stdout))
            self.assertEqual(len(argv), 8)
            self.assertEqual(argv[-1], 'add-apt-repository -y "http://dl.openfoam.org/ubuntu main dev"\ntest "$WM_PROJECT_VERSION" = \'14\'')

    def run_worker(self, scenario="success", edition="foundation", version="14"):
        # Mock at the native command boundary in a fresh PowerShell process.
        # No real WSL command, package download or Windows setting is touched.
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        result = root / "result.json"
        calls = root / "calls.jsonl"
        wrapper = root / "worker-test.ps1"
        wrapper.write_text(r'''
param($Worker, $Result, $Calls, $Scenario, $Edition, $Version)
$global:CallPath = $Calls
$global:TestScenario = $Scenario
function global:wsl.exe {
    $items = @($args)
    Add-Content -LiteralPath $global:CallPath -Value (ConvertTo-Json -InputObject $items -Compress)
    $global:LASTEXITCODE = 0
    if ($items[0] -eq '--help') { '--name'; return }
    if ($items[0] -eq '--list') {
        if ($global:TestScenario -eq 'collision') { 'OpenFOAM-Foundation-14' }
        if ($global:TestScenario -eq 'list-fail') { $global:LASTEXITCODE = 1 }
        return
    }
    if ($global:TestScenario -eq 'apt-fail' -and ($items -join ' ') -match 'apt-cache show') {
        $global:LASTEXITCODE = 44
    }
}
$distribution = if ($Edition -eq 'foundation') { "OpenFOAM-Foundation-$Version" } else { "OpenFOAM-Keysight-v$Version" }
& $Worker -Edition $Edition -Version $Version -LinuxUser openfoam -DistributionName $distribution -ResultPath $Result
exit $LASTEXITCODE
''', encoding="utf-8")
        execution = subprocess.run([POWERSHELL, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(wrapper),
                                    str(SKILL / "scripts" / "install-openfoam.ps1"), str(result), str(calls), scenario, edition, version],
                                   capture_output=True, timeout=30)
        self.assertTrue(calls.exists(), setup.decode(execution.stdout + execution.stderr))
        values = [json.loads(line) for line in calls.read_text(encoding="utf-8-sig").splitlines()]
        return execution, json.loads(result.read_text(encoding="utf-8-sig")), values

    def test_both_editions_install_and_verify_without_credentials(self):
        for edition, version in [("foundation", "14"), ("openfoam-com", "2606")]:
            with self.subTest(edition=edition):
                execution, result, calls = self.run_worker(edition=edition, version=version)
                self.assertEqual(execution.returncode, 0, setup.decode(execution.stdout + execution.stderr))
                self.assertEqual(result["status"], "verified")
                self.assertEqual(result["password"], "locked")
                self.assertEqual(sum(call[0] == "--install" for call in calls), 1)
                self.assertEqual(calls[-1][0], "--terminate")
                verify = next(call for call in calls if call[0] == "--distribution" and call[3] == "openfoam")
                self.assertIn("blockMesh -help", verify[-1])
                self.assertNotIn("\r", verify[-1])
                self.assertFalse(any("--unregister" in call for call in calls))
                self.assertFalse(any("--set-default" in call for call in calls))

    def test_collision_or_enumeration_error_stops_before_creation(self):
        for scenario in ("collision", "list-fail"):
            execution, result, calls = self.run_worker(scenario)
            self.assertNotEqual(execution.returncode, 0)
            self.assertEqual(result["status"], "failed")
            self.assertFalse(any(call[0] == "--install" for call in calls))

    def test_package_failure_retains_partial_distribution(self):
        execution, result, calls = self.run_worker("apt-fail")
        self.assertNotEqual(execution.returncode, 0)
        self.assertEqual(result["status"], "failed")
        self.assertIn("Retained newly created WSL", setup.decode(execution.stdout))
        self.assertFalse(any(call[0] == "--terminate" for call in calls))
        self.assertFalse(any("--unregister" in call for call in calls))


if __name__ == "__main__":
    unittest.main()
