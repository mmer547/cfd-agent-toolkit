# Preflight checks for simpleFoam + MRF

Use the actual case and configured OpenFOAM provider/version. Report exact
file paths, dictionary entries, and mesh evidence. Text inspection alone
does not prove that OpenFOAM has parsed a dictionary successfully.

| Area | Check |
| --- | --- |
| Solver | `system/controlDict` selects `simpleFoam`; `system/fvSchemes` is steady-state; `system/fvSolution` has the required SIMPLE and field-solver controls. |
| Fields and physics | Initial `U` and kinematic `p` have expected dimensions; viscosity and turbulence model are specified; all model-required fields exist. |
| Boundaries | Field patch names match mesh patches. Inlet, outlet, walls, and pressure reference fit the intended physical setup. |
| MRF | Inspect the provider-specific MRF dictionary, commonly `constant/MRFProperties`. For every active zone check `cellZone`, nonempty zone membership, origin, nonzero axis, signed angular speed, and rotating/non-rotating patch treatment. |
| Geometry and mesh | Review existing `checkMesh` evidence and whether the MRF volume and interfaces match the physical setup. |
| Acceptance plan | Record residual, continuity or flux, and engineering-monitor criteria with tolerances and output locations before a long run. |

MRF angular speed is ordinarily radians per second. If source data is in RPM,
verify `omega = rpm * 2*pi/60` and the rotation sign explicitly. Check the
installed provider's syntax before proposing edits. If zone membership or
patch identities cannot be verified from available mesh evidence, mark them
`not assessed`; do not invoke an unregistered utility.

Wall treatment and `y+` expectations depend on the selected turbulence
model. Do not impose one `y+` target on all cases.
