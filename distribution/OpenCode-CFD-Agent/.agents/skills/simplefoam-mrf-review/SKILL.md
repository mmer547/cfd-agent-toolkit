---
name: simplefoam-mrf-review
description: Review OpenFOAM simpleFoam plus MRF case setup before calculation and assess numerical quality during or after a run. Not for other solvers or business KPI evaluation.
---

# simpleFoam + MRF review

Review one selected case inside the calculation workspace. This skill is
read-only. Load `cfd-case-agent` for case discovery, provider/version resolution,
plans, and any CFD execution; preserve its dry-run and approval rules.

## Scope

- Confirm the resolved solver is `simpleFoam` and the configured provider
  version supports the case's MRF syntax. If it uses another solver, `foamRun`,
  or a moving mesh, report that this skill does not cover the case.
- Read case files locally. Cite each finding's path and value. Mark unresolved
  `#include`, `#calc`, and generated values as unverified. Check syntax
  against the configured provider version.
- Missing evidence is `not assessed`; a zero exit code or low final residual
  alone does not establish solution quality.

## Before calculation

Read [references/preflight.md](references/preflight.md). Check the solver,
steady-state schemes, SIMPLE controls, fields, dimensions, physics models,
boundary patches, MRF zone, and mesh evidence. Record a convergence plan
covering residuals, conservation, and a case-relevant monitored quantity with
an explicitly stated tolerance. Do not invent a universal threshold.
Use the bundled read-only preflight Tool and interpret its findings with the
case's physical intent. See [references/tools.md](references/tools.md) for
arguments and the criteria format. The Tool handles a conservative subset of
OpenFOAM dictionary syntax; a `pass` from text checks is not proof that the
provider can parse every setting.

Report each check as `pass`, `warning`, `blocker`, or `not assessed`, with
evidence and next action. Propose dictionary edits separately with their
original values and physical rationale. Do not edit or run without a request.

## During and after calculation

Read [references/quality.md](references/quality.md). For an authorized run,
follow the `cfd-case-agent` controller workflow and inspect its current
case-local `.cfd-runs/` log while it progresses. Report divergence or failure;
do not automatically tune or restart. Evaluate the predeclared criteria using
the final log, fields, and available function-object outputs. Load
`cfd-postprocess` only if a requested plot or CSV needs it.
Use the read-only quality Tool on the selected solver log. Before a future
run, preview and then write an input snapshot with the bundled snapshot Tool
when the user requests calculation or a traceable report. A snapshot does
not start CFD, and its label alone does not prove which run used those inputs.

Summarize as `acceptable for the stated numerical criteria` only when all
required criteria have evidence, `needs review` when evidence or a tolerance
is missing, or `failed` for a definite setup or numerical-quality failure.
State separately whether physical validation data was compared.
