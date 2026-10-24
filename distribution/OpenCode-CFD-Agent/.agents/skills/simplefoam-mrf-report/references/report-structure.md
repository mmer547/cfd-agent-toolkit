# Case report structure

Use these sections in order, shortening only genuinely inapplicable parts.
For every numeric value, give units and a file path plus entry, log line,
or artifact name. Use `not recorded` or `not assessed` when evidence is
missing. Do not leave template placeholders in the delivered report.

1. **Identification:** case path, report time (UTC), purpose, solver,
   OpenFOAM distribution/version, selected run ID/time, and report scope
   (pre-run or post-run).
2. **Executive summary:** what was reviewed, numerical-quality status
   from `simplefoam-mrf-review`, key blockers or caveats, and whether
   physical validation has been performed.
3. **Model and inputs:** geometry and fluid region, mesh size/quality,
   fluid properties, turbulence model, initial and boundary conditions,
   MRF cellZone, origin, axis, angular speed with units, non-rotating
   patches, and relevant SIMPLE/numerical settings.
4. **Execution record:** controller workflow or command, run log path,
   start/end information if recorded, serial/parallel decomposition,
   completion or failure, final iteration and output time. If no run
   exists, mark this section `not run`.
5. **Numerical-quality evidence:** residual trends, continuity or
   inlet/outlet balance, documented engineering-monitor stability,
   mesh sensitivity when available, and the review status of each.
   A final residual alone is insufficient.
6. **Available results:** only requested or already generated plots,
   tables, and CSVs, with source run/time and units. Describe what each
   shows without claiming business acceptance unless the user supplied
   explicit business criteria.
7. **Limitations and next actions:** missing conditions, unverified
   dictionary expansions, absent monitor histories, mesh/time or model
   sensitivity gaps, and needed physical comparison data.
8. **Evidence index:** paths to source dictionaries, logs, manifests,
   and artifacts used. Distinguish current files from historical run
   evidence when case files may have changed.

Keep conclusions proportional to the evidence. A pre-run report may
summarize setup readiness but cannot claim solver convergence. A completed
run may meet numerical criteria without being validated against experiments.
