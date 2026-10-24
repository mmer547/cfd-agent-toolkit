# Numerical-quality checks for a steady simpleFoam + MRF run

Use criteria documented before the run. Inspect the current run's log and
outputs, not an older `log.*` file. Separate observations from judgments.

1. Record controller status, final solver exit status, last iteration,
   warnings, floating-point errors, and non-finite fields.
2. Inspect residual histories for `p`, `U`, and solved turbulence fields.
   Describe the final interval: decrease, plateau, oscillation, or growth.
   Compare against the stated criteria and physical monitors.
3. Inspect continuity errors and, when recorded, integrated inlet/outlet
   fluxes. A small cumulative continuity value alone does not establish
   boundary flux balance.
4. Assess the preselected engineering monitor, such as pressure difference,
   flow rate, or torque, over a defined final iteration window. Report range
   and drift against the stated tolerance. Do not judge business acceptance
   from the absolute value.
5. Check available velocity, pressure, force, and torque evidence around
   the MRF zone for unexpected rotation direction or interface artifacts.
   A smooth contour alone is not proof of correct MRF setup.
6. State whether mesh sensitivity and comparison with physical test data
   were assessed. A single converged case does not establish either.

Use `pass`, `warning`, `blocker`, and `not assessed` for individual checks.
If a monitor was not recorded, identify what the next run must collect. Do not
infer stable behavior from one final snapshot.
