---
description: Preview particle-size cases derived from a completed simpleFoam result
---

Load `cfd-case-agent` and `cfd-post-particles`. Create or validate the
workspace-local request JSON from the user's source case, validated particle
template, injection patch, explicit diameter list in metres, and unused output
path. Run `post_particles.py --workspace . plan --request <request>` without
`--execute`. Report the selected final time and `U`, all copied entries,
generated case names, provider, solver, and blockers. Do not create cases or
start OpenFOAM.
