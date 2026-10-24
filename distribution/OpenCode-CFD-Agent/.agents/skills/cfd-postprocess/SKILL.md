---
name: cfd-postprocess
description: Generate OpenFOAM residual plots, velocity slices at one or multiple coordinates, area-weighted velocity CSVs, and cylindrical unfolded images using bundled foam_tools. Use for result visualization and extraction, not solver execution or mesh generation.
---

# CFD result processing

Use the Windows-hosted wrapper `.agents/skills/cfd-postprocess/scripts/postprocess.py`
from the calculation workspace. Read [references/requests.md](references/requests.md)
when constructing a request. Python dependencies belong to `.venv-postprocess` at
that workspace root; the wrapper launches its interpreter directly.

1. Identify the case, requested result, time, and geometry. Reuse supplied values.
   Ask for missing slice coordinates, pitch, or cylinder radius. State the selected
   time and units. `latest` is resolved to an actual reconstructed time before execution.
   Never substitute the nearest time when the requested time is absent.
2. For comparison images, use the user's common `color_range`. If none was specified,
   explain that auto ranges differ per image or ask whether a common range is wanted.
   Common color ranges are not supported for SurfaceLIC; do not silently ignore one.
3. Write the request JSON inside the workspace and run `plan --request <file>`.
   Report resolved times, slice coordinates, outputs, and temporary marker creation.
   Planning uses only the standard library and does not create artifacts or load CFD data.
4. Check `doctor`. If the environment is missing, follow the one-time setup section;
   do not install or upgrade packages during an ordinary result-processing run.
5. For a request to generate results, run `run --request <file> --execute`.
   This generates images/CSV locally; it never starts a solver or changes mesh dictionaries.
   Jobs run in order and stop on the first error. Report progress and link actual outputs
   plus the manifest. Inspect representative images and check CSV columns/values before
   claiming success. Record NaN/empty intersections as limitations, never useful measurements.

Each run writes `.cfd-runs/postprocess/<run-id>/` within the case. Original result
files are retained. A unique empty `.foam` marker is created in the case and removed
on completion or handled failure. After a hard process termination, remove only the
identified empty `.postprocess-<run-id>.foam` file from that run, if still present.
Do not overwrite existing case markers or output folders.

For decomposed-only cases or missing foamLog data, use `cfd-case-agent` to plan the
registered reconstruction/foamLog operation. Executing those CFD utilities still
requires explicit user intent. Do not invoke WSL, arbitrary shell commands, or Allrun.
No mesh cell or iteration limits are needed for postprocessing alone.
Keep case data and outputs inside the workspace; no network calls during processing.

## One-time setup

The tested target is Windows x64 with Python 3.11. The version-locked dependency
file is `requirements-lock-win-py311.txt`. Do not copy an existing virtual environment
between computers. From the calculation workspace, run:

```powershell
python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace .
python .agents/skills/cfd-postprocess/scripts/postprocess.py --workspace . doctor
```

Setup is a separate, explicit installation operation. Obtain authorization when
not already requested; online setup downloads Python packages but no case data.
For an offline computer, use `--wheelhouse <workspace-local-wheel-directory>`.
See [references/setup.md](references/setup.md) for preparing that directory.

## Upstream code

`vendor/foam_tools/` is an unchanged snapshot; `vendor/source.json` records its
commit and SHA-256 hashes. Use the wrapper, not vendored CLI snippets, for agent
execution. Update the snapshot and lock intentionally and rerun tests before release.
The worker adapts arguments, optional fixed color ranges, and the VTK 9.7
replacement of AddActor2D with AddViewProp. Every slice is a
separate process/read; batching currently prioritizes simple sequential execution.
