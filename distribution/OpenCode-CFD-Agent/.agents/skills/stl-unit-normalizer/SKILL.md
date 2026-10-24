---
name: stl-unit-normalizer
description: Convert confirmed millimetre ASCII or binary STL geometry to metres for OpenFOAM, preserving originals and checking for double scaling. Use for STL import, mm/m mismatches, and geometry preparation before CFD mesh planning.
---

# STL Unit Normalizer

Use metre coordinates for working STL in this package. For confirmed millimetre
input, multiply every vertex coordinate by 0.001 about the origin; metre input
needs no scaling. STL does not reliably encode units. Use the user's declaration,
CAD export settings or documented dimensions, never just the filename or size.
If units remain unknown, inspect bounds and ask before conversion.

## Local conversion

From the calculation workspace root, preview with the bundled Windows Python
helper (no WSL or third-party dependencies):

```powershell
python .agents/skills/stl-unit-normalizer/scripts/normalize_stl.py --workspace . --input geometry/raw/part.stl --source-units mm --output cases/case-a/constant/triSurface/part.stl
```

Review source and target bounds: 100 mm becomes 0.1 m. Add `--write` when conversion
is part of the user's request. This writes geometry only and does not start CFD.
Use `--source-units m` for confirmed metre input (factor 1).

- Keep all paths inside the workspace. Preserve originals, preferably outside
  active `constant/triSurface`. The helper refuses in-place conversion and existing
  output files. For an occupied destination, choose a new path and update the
  intended case references within the authorized scope.
- Convert each selected file once. Preserve ASCII solid/region names, triangle
  order, normals, and binary attributes.
- Keep `<output>.units.json` with the output. It records source/output SHA-256,
  units, factor and bounds. Matching source provenance blocks declaring metre
  output as mm; stale provenance is an error. Missing sidecars cannot prove that
  a file was never converted: check documented history too. Never remove a sidecar
  to bypass the check.
- Preview writes nothing. A failed write may leave a completed STL without its
  sidecar; inspect and report that state before recovery, never overwrite blindly.

## Case integration

Load `cfd-case-agent` before inspecting or editing case dictionaries. Reference
only the working metre STL, not both raw and converted copies. Check existing
surface/mesh scaling to avoid applying 0.001 twice. Do not assume blockMeshDict
scaling also scales separately loaded STL.

Check physical background-mesh extents, locationInMesh, refinement regions and
length-based settings against metre geometry. Never blindly scale a whole
dictionary or dimensionless refinement levels. Preserve patch and solid mappings.
Existing meshes and extracted feature files may be stale: identify regeneration
work and route it through the registered controller; do not start CFD here.

Run `stl-geometry-analyzer` on only the working metre files with `--units m` and
regenerate the case's `.cfd-runs/geometry/stl-analysis.json` before mesh planning.
The analyzer's `--units` only labels measurements; it does not change coordinates.
Report paths, declared units, factor, before/after dimensions, provenance path,
and unresolved case-scale mismatches.
