# Request format

Use a UTF-8 JSON file inside the calculation workspace:

```json
{
  "source_case": "cases/mixer",
  "template_case": "templates/icoUncoupledKinematicParcelFoam-v2512",
  "output": "particle-cases/mixer-run-01",
  "injection_patch": "inlet",
  "diameters_m": [0.00001, 0.00002, 0.00005],
  "copy_latest_fields": ["U"],
  "copy_source_constant": ["transportProperties"]
}
```

`source_case`, `template_case`, and `output` are relative to the workspace.
Absolute paths, parent traversal, symlinks, and paths outside the workspace are
rejected. The output must not exist and cannot be inside the source or template.

`diameters_m` is the complete ordered set of particle diameters in metres. Every
value must be finite, positive, and unique. The number of generated cases equals
the list length.

`copy_latest_fields` defaults to `["U"]`; `U` is mandatory and is always sourced
from the greatest positive numeric directory in the completed source case. Add
`p`, `k`, or another field only when the particle solver template is intended to
inherit that final carrier field. A template-provided field remains otherwise.

`copy_source_constant` defaults to `["transportProperties"]`. Each named file or
directory is copied from the source `constant` directory and replaces the same
template entry. `polyMesh` is always copied separately and must not be listed.

The template must already contain all solver-specific physical choices and files,
including `0/p`, `system/controlDict`, `system/fvSchemes`, `system/fvSolution`, and
`constant/kinematicCloudProperties`. The wrapper changes only the two explicit
tokens and the requested carrier data; it does not guess particle density,
injection rate, parcel basis, forces, wall interaction, or time controls.
