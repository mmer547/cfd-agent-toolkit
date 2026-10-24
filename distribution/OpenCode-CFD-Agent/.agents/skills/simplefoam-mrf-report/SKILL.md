---
name: simplefoam-mrf-report
description: Create an evidence-linked Markdown report for an OpenFOAM simpleFoam plus MRF calculation case, using case settings, selected run logs, and existing review or postprocessing results. Use for case reporting, not for running CFD or judging business KPIs.
---

# simpleFoam + MRF case report

Create a report for one explicitly selected case inside the calculation
workspace. The report can cover a prepared case before calculation or a
completed run. Do not execute a solver, change a case dictionary, or create
new postprocessing outputs merely to fill a report section.

Load `cfd-case-agent` to resolve the case and configured provider/version.
Load `simplefoam-mrf-review` when reporting pre-run checks or numerical
quality. Use `cfd-postprocess` only when the user also asks to generate new
plots or CSVs; its setup and execution rules apply separately.

## Select evidence

1. Identify the case, report purpose, and run being reported. If the user
   names a run, use exactly that run. Otherwise, inspect available run
   directories and choose the most recent completed run only when its
   identity is unambiguous; state the chosen run and timestamp. If no run
   exists, produce a pre-run report with result sections marked `not run`.
2. Read the current case dictionaries and selected run's logs. State whether
   the dictionaries are the same revision used for the run; if that cannot
   be established, label settings as `current case state`, not verified
   historical run inputs. Never combine figures or measurements from another
   run without identifying their source and relationship.
   If a pre-run snapshot manifest exists, compare its hashes and documented
   run association; the run label alone is not proof of association.
3. Use existing `.cfd-runs/postprocess/<run-id>/manifest.json` and artifacts
   only when the manifest's case and source time match the report. State
   missing or incompatible evidence rather than silently substituting it.
4. Read [references/report-structure.md](references/report-structure.md)
   and prepare the report in the user's language. Preserve units, pressure
   convention, coordinate directions, and the exact source of each numeric
   claim. Do not infer a physical value from a color map alone.

## Write and verify

Write a new `report.md` under
`<case>/.cfd-runs/reports/<UTC-timestamp>/`. Never overwrite an existing
report. Keep all images and links inside the calculation workspace and use
relative paths from the report so the package remains portable. Report the
case path, selected run, report path, and evidence gaps to the user.

Check that every linked local artifact exists, all reported units are
consistent, and each quality status agrees with the review evidence.
Distinguish `pass`, `warning`, `blocker`, and `not assessed`; do not
turn missing evidence into a pass. End with numerical-quality findings,
limitations, and next actions. State physical validation separately.
