---
description: Create and sequentially run approved post-particle cases
---

Load `cfd-case-agent` and `cfd-post-particles`. Re-run the request preview and
show the final time, `U` source, patch, particle diameters, output cases, and
copy plan. Only after explicit approval, run
`post_particles.py --workspace . run --request <request> --execute`. Report
each completed or failed case and link its log directory plus the output
`manifest.json`. Stop after the first failure.
