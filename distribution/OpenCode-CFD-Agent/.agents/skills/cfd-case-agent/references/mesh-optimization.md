# Mesh optimization policy

Treat cell-count and quality requirements as hard constraints. A candidate is accepted only when all constraints pass. Never relax `meshQualityDict` automatically.

For `system/snappyHexMeshDict`, read `snappyhexmesh-dict.md` before choosing a
parameter family. Use its staged castellated/snap/layer diagnosis and geometry
checks; the allowlist and hard constraints in this policy still take precedence.

For every trial, preserve the starting dictionaries and record the proposed changes, applied values, dictionary diff, command plan, logs, metrics, and decision under `.cfd-runs/mesh/<run-id>/`. Change one parameter family at a time so that improvements remain attributable.

Use these parameter families in order:

1. Adjust block divisions and surface or region refinement to reach the cell-count range.
2. Adjust transition and snapping controls for localized non-orthogonality, face-tet, or face-twist failures.
3. Adjust feature capture only when logs and geometry evidence indicate missed or poorly snapped features.
4. Adjust layer controls only when layers are actually generated.

Ask for the cell-count policy and maximum mesh-generation trial count before mesh generation or optimization. Accept either an explicit positive `--max-cells` value or explicit `--no-max-cells`; unlimited removes only the cell-count acceptance test, not mesh-quality checks. Explain that `--max-iterations` limits how many candidate settings `optimize-mesh` may try; it is not a solver iteration limit or a snappyHexMesh internal iteration setting. Use request-local values without shared defaults. Store both in `state.json`; resume requires the same explicit policy and values. Status and recovery remain available for legacy runs without these values. Start a new run to use different limits.

Stop when the user-supplied maximum mesh-generation trial count is reached or when the configured number of consecutive trials does not improve the hard-failure count and quality metrics. Preserve the best candidate even when no candidate passes.

Only files under `mutable_files`, entries under `tunable_entries`, and values within each entry's bounds or allowed values may change. Reject every other proposed change, including changes to `protected_files`.

Apply every candidate independently from the recorded baseline. If a candidate passes all hard constraints, leave its dictionaries and mesh applied and stop. If a candidate fails, restore the baseline dictionaries before the next candidate. When candidates are exhausted or a stop limit is reached, also regenerate the baseline mesh if a candidate changed it. This recovery run is additional to the candidate trial limit and writes logs under `baseline-restore-NNN/`. Record `mesh_dirty` until rebuilding succeeds. Baseline restoration does not imply that the original mesh passes the quality criteria.

If execution errors or is interrupted, restore the dictionaries and leave `mesh_dirty` set so that status reports the mesh as unverified. Do not start another CFD process while handling the error. A resumed execution rebuilds the baseline before continuing.

Rank non-passing candidates lexicographically by hard acceptance, excess cells, failed checks, face-tet errors, non-orthogonality errors, face-twist errors, concave cells, maximum non-orthogonality, and cell count. Store the best iteration in `state.json`; do not silently apply it without regenerating and validating its mesh.

Resume a failed or interrupted run from its `state.json`. Restore the verified baseline before retrying the active candidate. Use `recover-mesh-optimization` to restore baseline dictionaries without starting CFD commands; its status is `recovered-dictionaries` while the mesh remains dirty. To also regenerate the original mesh, explicitly request `recover-mesh-optimization <run-id> --execute`. This uses the recorded request limits and does not require new limit arguments. Legacy runs without recorded limits support dictionary-only recovery.
