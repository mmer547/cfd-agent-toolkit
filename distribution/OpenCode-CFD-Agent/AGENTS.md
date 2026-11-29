# CFD case agent rules

This repository is the distributable agent package. Copy its distributed files
once into the calculation workspace root. CFD case directories live anywhere
below that root and contain `constant`, `system`, and one of `0`, `0.orig`, or
`0.org`. Do not copy the agent package into each case.

The primary topology for this package is a Windows-native agent host (Codex or
OpenCode; Claude Code reads these rules through `CLAUDE.md`) plus Ubuntu WSL
for CFD execution. The agent runs in
PowerShell/Windows, invokes the controller with Windows Python, and only the
controller may cross into WSL for CFD execution. Environment provisioning uses
the dedicated `openfoam-wsl-setup` controller described below.

## Data boundary

- Read, search, create, and edit files under the workspace root without requesting
  permission when the operation is necessary for the user's task. Use the
  built-in read, edit, glob, grep, and list tools for routine file operations;
  do not replace them with arbitrary shell commands.
- Never read or write a path outside the workspace root. Do not copy, upload, paste,
  summarize for transmission, or otherwise send case data to an external
  directory, website, search engine, network service, or unregistered command.
- Do not use `webfetch` or `websearch`. If an external reference or missing case
  file is required, stop and ask the user to place it inside the case root.
- Keep execution controls separate from file access: real CFD runs still
  require explicit user intent and the configured execution approval.
- For environment diagnosis and explicitly requested setup, `openfoam-wsl-setup` is the
  limited exception to workspace-only system access: its bundled controller may
  inspect Windows/WSL state, enable/update WSL, create an isolated Ubuntu, and
  download/install official OpenFOAM packages. Keep logs and provider config
  backups inside the workspace; never pass case data to installers or networks.
  This does not authorize arbitrary external file access, web tools, or CFD runs.

## Required workflow

- Select the progress language in this order: the user's explicit language
  request, the language used by the user in the current conversation, the
  `host_locale` returned by controller `inspect`, then English. Keep that
  language until the user requests a change. Before every controller
  invocation, state what is being checked or executed, why it is needed, and
  whether it is a dry-run or a real CFD run. After it returns, summarize the
  result and state the next action.
- Do not remain silent while deciding among multiple steps. At natural
  boundaries, report the current phase: case inspection, workflow resolution,
  execution approval, utility execution, quality evaluation, setting change,
  or completion. Before a potentially long CFD call, name the workflow or
  utility and say that detailed output is being written to `.cfd-runs/`.
- When blocked, waiting for permission, or stopping after an error, immediately
  explain what completed, what failed or is awaiting approval, and what input
  is needed. Do not claim that work is still running after a controller process
  has returned.
- Load the `cfd-case-agent` skill before inspecting, changing, or executing CFD workflows.
- Load `openfoam-wsl-setup` when the requested WSL/OpenFOAM environment is absent
  or the user asks to create one. Diagnose/preview first; system changes require
  explicit setup intent and the host's normal approval/elevation. Use only
  `.agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py` for this exception.
  Stop for required Windows restarts; preserve existing and partially created WSL.
- Load `simplefoam-mrf-review` for pre-run setup review or numerical-quality
  assessment of a `simpleFoam` case using MRF.
- Load `simplefoam-mrf-report` when creating a report for a `simpleFoam`
  case using MRF. Keep the report and its evidence inside the case workspace.
- Load `stl-geometry-analyzer` before using STL dimensions or gaps to plan mesh settings.
- Load `cfd-postprocess` for plots, slices, cylindrical unfolding, or result CSVs.
- Load `cfd-post-particles` for one-way particle-size runs that inherit the
  final `U` field from a completed simpleFoam carrier case.
- Load `stl-unit-normalizer` for STL import or mm/m mismatches.
- For cutmesh, use the `cfd-case-agent` controller's `cutmesh` workflow.
  It generates the mesh with the host Python environment and validates it with
  the configured OpenFOAM provider.
- Use `.agents/skills/cfd-case-agent/scripts/cfdctl.py`; do not compose or run OpenFOAM/iconCFD utilities directly.
- Treat `.agents/skills/cfd-case-agent/registry/commands.json` as the command allowlist.
- Use `python` because the agent host runs on Windows. Do not start a second
  Codex, OpenCode, or Claude Code process in WSL.
- Do not invoke `wsl.exe` directly; the CFD controller selects the configured
  distribution and performs path conversion. Only the dedicated setup controller
  may invoke WSL servicing and provisioning commands for environment setup.
- Treat `Allrun` and `Allrun.*` as read-only setup references. Never execute or source them.
- Dry-run is the default. Add `--execute` only for an explicitly requested real
  CFD run or environment setup through its dedicated controller.
- Never make `checkMesh` pass by silently weakening `system/meshQualityDict`.
