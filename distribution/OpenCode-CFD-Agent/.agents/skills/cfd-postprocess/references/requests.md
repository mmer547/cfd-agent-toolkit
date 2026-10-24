# Result-processing requests

Paths in `case` are relative to `--workspace`. The request file must also be inside
that workspace. Each JSON job selects a fixed tool; arbitrary commands and output
paths are rejected. Outputs receive ordered names such as `001-velocity-slice.png`.
All jobs are preflighted before any artifact is created. A run failure preserves
completed outputs, logs, and a failed manifest; subsequent jobs are not started.

```json
{
  "case": "cases/case-a",
  "jobs": [
    {
      "tool": "velocity-slice",
      "time": "latest",
      "normal": "z",
      "origins": [[0, 0, 0.1], [0, 0, 0.2], [0, 0, 0.3]],
      "color_range": [0, 10]
    }
  ]
}
```

The example coordinates/range are not defaults: replace them with the requested
geometry and comparison range. An origin is a point on the plane; normals are x/y/z,
not arbitrary oblique vectors. The coordinates use the case's coordinate units.

```powershell
python .agents/skills/cfd-postprocess/scripts/postprocess.py --workspace . plan --request post-request.json
python .agents/skills/cfd-postprocess/scripts/postprocess.py --workspace . run --request post-request.json --execute
```

| tool | Required options | Optional options |
|---|---|---|
| velocity-slice | origins (list of coordinate triplets) | time, normal, cmap, dpi, color_range |
| velocity-slice-position | origins | time, normal, scalars (U_mag/Ux/Uy/Uz), surface_lic, cmap, dpi, color_range |
| velocity-average | pitch (positive) | time, normal, start, end, offset, plot (boolean), dpi |
| cylindrical-unfold | radius (positive) | time, axis, axis_origin, scalars, surface_lic, triangles, vtk (boolean), cmap, dpi, color_range |
| residuals | existing foamLog data | logs (case-relative directory, default logs), title, dpi |

`time` is `latest` (default), `first`, or an existing numeric time. The wrapper
requires reconstructed `constant/polyMesh` and time directories containing `U`
(or the requested scalar for cylindrical unfolding). Compressed `.gz` fields are supported.
Reconstruct decomposed results via the CFD controller first. Defaults from upstream:
normal/axis z, turbo colormap, 150 DPI; cylindrical axis origin is [0,0,0].
Slice requests always require explicit origins. Boolean flags default to false.

Residual plots use Ux/Uy/Uz/k/epsilon/omega initial-residual series; pressure and
FinalRes series are not included by upstream. Missing supported series are omitted.
Velocity averages use area weighting and include Ux/Uy/Uz/Ur/Utheta. Empty cuts
may produce NaN. Cylindrical unfolding removes cells crossing the angular seam,
which can leave a narrow gap. SurfaceLIC requires working VTK off-screen rendering;
if it fails, report the error and do not substitute a different image silently.

`color_range: [min,max]` applies to ordinary contour images. Omit it for per-image
auto scaling. It cannot currently be combined with SurfaceLIC.

The manifest records the normalized jobs, selected times, source commit, dependency
versions, status and artifact filenames. Job JSON and logs record each invocation.

## Preparing residual data

If `logs/` is missing, identify the intended solver log (for example the controller's
`.cfd-runs/workflows/<id>/openfoam-solver.log`). Explain the selected source and copy
it to the fixed case-local `log.foamLog-input` only if that destination is absent;
never replace an existing input without an explicit request. Then use `cfd-case-agent`
to preview and execute registered `openfoam.foamLog`. It reads that fixed input and
writes `logs/`; review existing logs before executing because foamLog may replace
its output. This step is never started automatically by the postprocessing wrapper.
