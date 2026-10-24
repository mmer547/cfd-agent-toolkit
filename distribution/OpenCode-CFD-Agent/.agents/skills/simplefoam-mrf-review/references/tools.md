# Review and snapshot Tools

Run from the calculation workspace root. All paths stay within that workspace.
These Tools do not launch OpenFOAM or cross into WSL.

```powershell
python .agents/skills/simplefoam-mrf-review/scripts/review.py --workspace . --case cases/case-a preflight --criteria cases/case-a/review-criteria.json
python .agents/skills/simplefoam-mrf-review/scripts/review.py --workspace . --case cases/case-a quality --log cases/case-a/.cfd-runs/workflows/<run-id>/openfoam-solver.log --criteria cases/case-a/review-criteria.json
python .agents/skills/simplefoam-mrf-review/scripts/snapshot.py --workspace . --case cases/case-a --hash-mesh
python .agents/skills/simplefoam-mrf-review/scripts/snapshot.py --workspace . --case cases/case-a --hash-mesh --write --run-label planned-run
```

Omit `--criteria` when no acceptance criteria exist. The output then
reports measurements and `not_assessed` for the relevant decisions. A
criteria file is JSON:

```json
{
  "max_final_residuals": {"p": 0.0001, "Ux": 0.0001, "Uy": 0.0001, "Uz": 0.0001},
  "max_abs_global_continuity_final": 0.000001,
  "monitor": {
    "path": "cases/case-a/monitor-history.csv",
    "column": "torque",
    "window": 20,
    "max_range": 0.01
  }
}
```

These values illustrate the schema and are not defaults. The monitor CSV must
be in the selected case and contain at least `window` finite numeric values
in the named column. `max_range` is in that column's units. The quality
Tool reads standard simpleFoam residual and continuity lines; unsupported
formats or missing monitor histories remain `not_assessed`.

Snapshot preview hashes input dictionaries and lists mesh files. `--write`
creates a unique case-local snapshot under `.cfd-runs/snapshots/`, copies
input files up to 20 MiB each, and saves a manifest with hashes. Larger
inputs are hashed but not copied. Mesh files are listed by size; use
`--hash-mesh` to record their SHA-256 hashes. A snapshot should be taken
immediately before the solver run; cite its manifest with the run log in
reports. Do not claim that it identifies a historical run unless its timing
and workflow association are documented.
