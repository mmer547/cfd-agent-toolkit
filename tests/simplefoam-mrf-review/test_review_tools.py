import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "distribution/OpenCode-CFD-Agent/.agents/skills/simplefoam-mrf-review/scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review = load("review")
snapshot = load("snapshot")


def put(case, name, value):
    path = case / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


class ReviewToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.case = self.workspace / "cases/rotor"
        put(self.case, "system/controlDict", "application simpleFoam;\n")
        put(self.case, "system/fvSchemes", "ddtSchemes { default steadyState; }\n")
        put(self.case, "system/fvSolution", "SIMPLE { nNonOrthogonalCorrectors 0; }\n")
        put(self.case, "constant/transportProperties", "nu [0 2 -1 0 0 0 0] 1e-6;\n")
        put(self.case, "constant/turbulenceProperties", "simulationType laminar;\n")
        put(self.case, "constant/MRFProperties", "rotor { cellZone rotorZone; active yes; origin (0 0 0); axis (0 0 1); omega 10; }\n")
        put(self.case, "constant/polyMesh/boundary", "2\n(\ninlet { type patch; }\noutlet { type patch; }\n)\n")
        put(self.case, "constant/polyMesh/cellZones", "1\n(\nrotorZone { type cellZone; cellLabels List<label> 2(0 1); }\n)\n")
        for field, dimensions in (("U", "[0 1 -1 0 0 0 0]"), ("p", "[0 2 -2 0 0 0 0]")):
            put(self.case, f"0/{field}", f"dimensions {dimensions};\nboundaryField {{ inlet {{ type zeroGradient; }} outlet {{ type zeroGradient; }} }}\n")

    def test_preflight_catches_missing_mrf_zone(self):
        result = review.preflight(self.case, None)
        self.assertEqual(result["checks"]["solver"]["status"], "pass")
        self.assertEqual(result["checks"]["mrf"]["status"], "pass")
        put(self.case, "constant/MRFProperties", "rotor { cellZone wrongZone; active yes; origin (0 0 0); axis (0 0 1); omega 10; }\n")
        failed = review.preflight(self.case, None)
        self.assertEqual(failed["checks"]["mrf"]["status"], "blocker")
        self.assertEqual(failed["overall"], "failed")

    def test_empty_or_unreadable_zone_cannot_pass(self):
        put(self.case, "constant/polyMesh/cellZones", "1\n(\nrotorZone { cellLabels List<label> 0(); }\n)\n")
        self.assertEqual(review.preflight(self.case, None)["checks"]["mrf"]["status"], "blocker")
        put(self.case, "constant/polyMesh/cellZones", "FoamFile { format binary; }\n1\n(\nrotorZone {}\n)\n")
        self.assertEqual(review.preflight(self.case, None)["checks"]["mrf"]["status"], "not_assessed")

    def test_mrf_patch_and_axis_checks(self):
        put(self.case, "constant/MRFProperties", "rotor { cellZone rotorZone; active yes; origin (0 0 0); axis (0 0 2); omega 10; nonRotatingPatches (outlet); }\n")
        self.assertEqual(review.preflight(self.case, None)["checks"]["mrf"]["status"], "warning")
        put(self.case, "constant/MRFProperties", "rotor { cellZone rotorZone; active yes; origin (0 0 0); axis (0 0 1); omega 10; nonRotatingPatches (missingPatch); }\n")
        self.assertEqual(review.preflight(self.case, None)["checks"]["mrf"]["status"], "blocker")

    def test_quality_requires_monitor_and_uses_selected_log(self):
        log_name = "cases/rotor/.cfd-runs/workflows/run-a/openfoam-solver.log"
        put(self.workspace, log_name, (
            "Time = 1\n"
            "smoothSolver: Solving for Ux, Initial residual = 0.1, Final residual = 0.00001, No Iterations 2\n"
            "GAMG: Solving for p, Initial residual = 0.1, Final residual = 0.00002, No Iterations 2\n"
            "time step continuity errors : sum local = 0.000001, global = 0.000001, cumulative = 0.000001\n"
            "End\n"
        ))
        without = review.quality(self.workspace, self.case, log_name, None)
        self.assertEqual(without["overall"], "needs_review")
        put(self.case, "monitor.csv", "torque\n1.000\n1.005\n")
        criteria = {
            "max_final_residuals": {"Ux": 0.0001, "p": 0.0001},
            "max_abs_global_continuity_final": 0.00001,
            "monitor": {"path": "cases/rotor/monitor.csv", "column": "torque", "window": 2, "max_range": 0.01},
        }
        result = review.quality(self.workspace, self.case, log_name, criteria)
        self.assertEqual(result["overall"], "acceptable_for_stated_criteria")
        self.assertEqual(result["metrics"]["residuals"]["p"]["last"]["final"], 0.00002)
        criteria["monitor"]["path"] = "cases/other/monitor.csv"
        with self.assertRaises(review.ReviewError):
            review.quality(self.workspace, self.case, log_name, criteria)

    def test_snapshot_preserves_inputs_and_hashes_mesh(self):
        preview = snapshot.snapshot(self.workspace, "cases/rotor", False, True, "before-run")
        self.assertIsNone(preview["snapshot"])
        self.assertFalse((self.case / ".cfd-runs/snapshots").exists())
        result = snapshot.snapshot(self.workspace, "cases/rotor", True, True, "before-run")
        output = Path(result["snapshot"])
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_label"], "before-run")
        self.assertTrue(manifest["mesh_sha256_complete"])
        self.assertEqual((output / "inputs/system/controlDict").read_text(encoding="utf-8"), "application simpleFoam;\n")
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.snapshot(self.workspace, "../elsewhere", False, False, None)


if __name__ == "__main__":
    unittest.main()
