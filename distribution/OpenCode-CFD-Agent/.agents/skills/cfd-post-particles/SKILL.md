---
name: cfd-post-particles
description: Prepare and execute one-way icoUncoupledKinematicParcelFoam particle-size cases from a completed simpleFoam carrier-flow result. Use when the user supplies an injection boundary, one or more particle diameters, and a workspace-local particle-case template; this skill copies the mesh and final carrier U into isolated cases and runs them sequentially through cfd-case-agent. Do not use it for two-way-coupled particle simulations or for inventing solver dictionaries without a validated template.
---

# CFD post-particle calculation

Load `cfd-case-agent` first. Use the deterministic wrapper
`.agents/skills/cfd-post-particles/scripts/post_particles.py`; only the controller
it imports may invoke WSL or OpenFOAM. Keep the source case, template, request,
derived cases, and logs inside the calculation workspace.

## Required inputs

Obtain these values before execution:

- completed simpleFoam source case;
- workspace-local `icoUncoupledKinematicParcelFoam` template case;
- exact injection patch name;
- explicit positive particle diameters in metres, in the requested order;
- output directory that does not already exist;
- whether fields besides `U` must come from the source final time, and which
  `constant` entries besides `polyMesh` must come from the source.

Interpret "particle size at n levels" as an explicit list of `n` diameters.
Do not invent endpoints, spacing, density, parcel count, injection velocity, or
duration. Those physical settings belong to the validated template.

The template must be a complete serial or parallel solver case with
`application icoUncoupledKinematicParcelFoam` and must contain the literal tokens
`{{INJECTION_PATCH}}` and `{{PARTICLE_DIAMETER_M}}` in
`constant/kinematicCloudProperties`. Read [references/request-format.md](references/request-format.md)
when creating the request JSON.

## Preview

First run the read-only plan:

```powershell
python .agents/skills/cfd-post-particles/scripts/post_particles.py --workspace . plan --request post-particles.json
```

Report the resolved source final time, exact `U` source, injection patch,
diameter list, output cases, template provider/application, copied fields and
constant entries, and the sequential solve workflow. Planning must not create
the output directory or start CFD. Stop if the source has no positive numeric
result time, the final `U` is absent, the patch is absent from the source mesh,
the template tokens are absent, an input escapes the workspace, or an output
already exists.

## Execute

The user must explicitly authorize the real particle calculations. Then run:

```powershell
python .agents/skills/cfd-post-particles/scripts/post_particles.py --workspace . run --request post-particles.json --execute
```

Execution creates one case per diameter without changing the source or template.
It copies `constant/polyMesh`, copies the latest source `U` to `0/U`, copies any
other requested latest-time fields and constant entries, and substitutes the two
template tokens. It preflights every derived case through `cfd-case-agent` before
starting any solver. Cases then run sequentially in request order and stop on the
first failure. Each solver log is written below the derived case's
`.cfd-runs/post-particles/<run-id>/`; `manifest.json` in the output root records
provenance, hashes, status, and the completed/failed case.

Never overwrite or merge into an existing output. Do not run `Allrun`, call WSL
directly, or bypass the command registry. A solver-not-installed error is a
provider/template mismatch to report, not permission to search for another
installation or silently switch solvers.
