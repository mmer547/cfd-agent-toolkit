import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (
    ROOT
    / "distribution/OpenCode-CFD-Agent/.agents/skills/cfd-post-particles/scripts/post_particles.py"
)
spec = importlib.util.spec_from_file_location("post_particles", SCRIPT)
post = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = post
spec.loader.exec_module(post)


HEADER = """FoamFile
{{
    format ascii;
    location "{location}";
    object {object_name};
}}
"""


class PostParticleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.source = self.workspace / "cases/carrier"
        self.template = self.workspace / "templates/particle"
        self.output = self.workspace / "derived/run-01"
        (self.source / "constant/polyMesh").mkdir(parents=True)
        (self.source / "system").mkdir()
        (self.source / "system/controlDict").write_text(
            "application simpleFoam;\n", encoding="utf-8"
        )
        (self.source / "constant/polyMesh/boundary").write_text(
            """FoamFile
{
}
4
(
inlet
{
    type patch;
}
outlet
{
    type patch;
}
wall
{
    type wall;
}
defaultFaces
{
    type empty;
}
)
""",
            encoding="utf-8",
        )
        (self.source / "constant/transportProperties").write_text(
            "nu 1e-06;\n", encoding="utf-8"
        )
        for time, velocity in (("10", "(1 0 0)"), ("2e1", "(2 0 0)")):
            directory = self.source / time
            directory.mkdir(parents=True)
            (directory / "U").write_text(
                HEADER.format(location=time, object_name="U")
                + f"internalField uniform {velocity};\n",
                encoding="utf-8",
            )

        (self.template / "0").mkdir(parents=True)
        (self.template / "constant").mkdir()
        (self.template / "system").mkdir()
        (self.template / "0/p").write_text(
            HEADER.format(location="0", object_name="p"), encoding="utf-8"
        )
        (self.template / "constant/kinematicCloudProperties").write_text(
            "patchName {{INJECTION_PATCH}};\n"
            "sizeDistribution { value {{PARTICLE_DIAMETER_M}}; }\n",
            encoding="utf-8",
        )
        (self.template / "system/controlDict").write_text(
            "// OpenFOAM from www.openfoam.com\n"
            "// Version: v2512\n"
            "application icoUncoupledKinematicParcelFoam;\n",
            encoding="utf-8",
        )
        (self.template / "system/fvSchemes").write_text(
            "ddtSchemes {}\n", encoding="utf-8"
        )
        (self.template / "system/fvSolution").write_text(
            "solvers {}\n", encoding="utf-8"
        )
        self.request = {
            "source_case": "cases/carrier",
            "template_case": "templates/particle",
            "output": "derived/run-01",
            "injection_patch": "inlet",
            "diameters_m": [1e-5, 2e-5],
        }

    def test_plan_uses_greatest_positive_time_and_has_no_side_effects(self):
        report = post.plan(self.workspace, self.request)
        self.assertEqual(report["source_latest_time"], "2e1")
        self.assertEqual(report["source_u"], str(self.source / "2e1/U"))
        self.assertEqual(
            [case["diameter_m"] for case in report["cases"]], [1e-5, 2e-5]
        )
        self.assertEqual(report["template"]["vendor"], "openfoam-com")
        self.assertEqual(report["template"]["provider"], "openfoam-com-v2512")
        self.assertEqual(report["source_solver"]["application"], "simpleFoam")
        self.assertFalse(self.output.exists())

    def test_stage_copies_mesh_final_u_and_substitutes_tokens(self):
        report = post.plan(self.workspace, self.request)
        destination = self.workspace / "staged"
        post._stage_case(self.template, destination, report, 2e-5)
        velocity = (destination / "0/U").read_text(encoding="utf-8")
        cloud = (destination / "constant/kinematicCloudProperties").read_text(
            encoding="utf-8"
        )
        self.assertIn('location    "0";', velocity)
        self.assertIn("(2 0 0)", velocity)
        self.assertIn("patchName inlet;", cloud)
        self.assertIn("2.0000000000000002e-05", cloud)
        self.assertNotIn("{{", cloud)
        self.assertTrue((destination / "constant/polyMesh/boundary").is_file())
        self.assertEqual(
            (destination / "constant/transportProperties").read_text(
                encoding="utf-8"
            ),
            "nu 1e-06;\n",
        )

    def test_gzip_final_u_remains_gzip_and_is_relocated(self):
        plain = self.source / "2e1/U"
        data = plain.read_bytes()
        plain.unlink()
        (self.source / "2e1/U.gz").write_bytes(gzip.compress(data))
        report = post.plan(self.workspace, self.request)
        destination = self.workspace / "staged"
        post._stage_case(self.template, destination, report, 1e-5)
        copied = gzip.decompress((destination / "0/U.gz").read_bytes())
        self.assertIn(b'location    "0";', copied)

    def test_repository_sample_u_is_accepted_as_a_final_result(self):
        sample_u = ROOT / "sample/sample_a/0/U"
        (self.source / "100").mkdir()
        shutil.copy2(sample_u, self.source / "100/U")
        report = post.plan(self.workspace, self.request)
        destination = self.workspace / "staged"
        post._stage_case(self.template, destination, report, 1e-5)
        copied = (destination / "0/U").read_text(encoding="utf-8")
        self.assertEqual(report["source_latest_time"], "100")
        self.assertIn("volumetricFlowRate constant 5e-04", copied)
        self.assertIn('location    "0";', copied)

    def test_invalid_inputs_are_rejected_without_output(self):
        changes = [
            {"injection_patch": "missing"},
            {"diameters_m": []},
            {"diameters_m": [0]},
            {"diameters_m": [1e-5, 1e-5]},
            {"copy_latest_fields": ["p"]},
            {"output": "cases/carrier/generated"},
        ]
        for values in changes:
            request = dict(self.request)
            request.update(values)
            with self.subTest(values=values), self.assertRaises(post.ParticleError):
                post.plan(self.workspace, request)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_never_overwritten(self):
        self.output.mkdir(parents=True)
        marker = self.output / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(post.ParticleError, "already exists"):
            post.plan(self.workspace, self.request)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_execute_preflights_all_then_runs_sequentially(self):
        report = post.plan(self.workspace, self.request)
        events = []

        class FakeController:
            def __init__(self, case, workspace_root):
                self.case = case
                events.append(("preflight", case.name))

            def plan(self, workflow):
                self.assert_workflow = workflow
                return {"blocking_issues": [], "case": str(self.case)}

            def execute_workflow(self, workflow, log_dir):
                events.append(("execute", self.case.name))
                log_dir.mkdir(parents=True)

        fake = SimpleNamespace(
            Controller=FakeController,
            application_name=lambda case: "icoUncoupledKinematicParcelFoam",
        )
        with patch.object(post, "_load_cfdctl", return_value=fake):
            manifest = post.execute(self.workspace, report)
        self.assertEqual(
            [event[0] for event in events],
            ["preflight", "preflight", "execute", "execute"],
        )
        self.assertEqual(manifest["status"], "completed")
        self.assertEqual(
            [result["status"] for result in manifest["results"]],
            ["completed", "completed"],
        )
        saved = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["source_latest_time"], "2e1")

    def test_execute_stops_after_first_solver_failure(self):
        report = post.plan(self.workspace, self.request)
        executed = []

        class FakeController:
            def __init__(self, case, workspace_root):
                self.case = case

            def plan(self, workflow):
                return {"blocking_issues": [], "case": str(self.case)}

            def execute_workflow(self, workflow, log_dir):
                executed.append(self.case.name)
                raise RuntimeError("solver failed")

        fake = SimpleNamespace(
            Controller=FakeController,
            application_name=lambda case: "icoUncoupledKinematicParcelFoam",
        )
        with patch.object(post, "_load_cfdctl", return_value=fake):
            with self.assertRaisesRegex(RuntimeError, "solver failed"):
                post.execute(self.workspace, report)
        self.assertEqual(len(executed), 1)
        saved = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "failed")
        self.assertEqual(saved["results"][0]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
