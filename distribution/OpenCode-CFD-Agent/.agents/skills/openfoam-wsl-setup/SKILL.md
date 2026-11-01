---
name: openfoam-wsl-setup
description: Diagnose and provision missing WSL2 and OpenFOAM environments from a Windows agent using the bundled OpenFOAM_bat_installer adaptation. Use when the user asks to create an OpenFOAM WSL environment, install Foundation or OpenCFD/Keysight, or resolve a missing configured CFD environment. Supports preview, WSL enablement, isolated Ubuntu creation, verification, and provider configuration; does not run CFD cases.
---

# OpenFOAM WSL setup

Use Windows Python and `scripts/setup_openfoam.py` from the calculation workspace
root. This is the environment-provisioning exception to the CFD-only controller
rule. It can access Windows/WSL installation state and download software, but
must never transmit case data. Ordinary CFD work still uses `cfd-case-agent`.
The upstream installer and pinned provenance are in `vendor/`; the agent
adaptation is `scripts/install-openfoam.ps1`. Read [the setup notes](references/setup.md)
for prerequisites, credentials, restart handling, or recovery.

## Diagnose and preview

Explain the phase and whether it changes the machine before each call. Report
the result and next step after it returns, in the user's language.

```powershell
python .agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py --workspace . inspect
python .agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py --workspace . plan --edition foundation --version 14
```

Choose the edition and exact version from the user's request or the selected
case's configured profile. Ask for missing choices; do not substitute a different
installed release. Accepted editions are `foundation` and `openfoam-com`
(OpenCFD/Keysight). A Linux user name can be supplied with `--linux-user`; the
default is `openfoam`. A missing environment alone is not permission to install.

Preview reports the new WSL name, package, bashrc, target provider, config change,
and readiness blockers. Inspection and preview never install, update, create a
directory, or change configuration. Existing distributions are listed, not
searched for case files or modified. An existing matching environment may be
used by editing its provider explicitly after verification; this installer only
creates isolated environments.

## Provision when requested

Use the user's existing authorization for environment setup. Retain the host's
normal approval and elevation controls. Do not run the upstream interactive BAT
in captured agent output: it displays a generated password.

If WSL is absent/unusable, use this controller in an elevated Windows session:

```powershell
python .agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py --workspace . enable-wsl --execute
```

This installs WSL without a default distribution. Stop at the reported restart
boundary; never reboot automatically. After the user restarts, rerun inspection
and preview. If `--name` is unsupported, use `update-wsl --execute` through the
same controller, then inspect again. If administration or virtualization is
blocked, report the exact blocker rather than retrying indefinitely.

When the preview is ready:

```powershell
python .agents/skills/openfoam-wsl-setup/scripts/setup_openfoam.py --workspace . install --edition foundation --version 14 --execute
```

Without `--execute`, `install`, `enable-wsl`, and `update-wsl` only preview.
Before installation, state the selected edition/version, new WSL name, package
downloads, and `.cfd-setup/` log location. Track progress there during long calls.
The installation rechecks names and refuses an existing target; it never
unregisters a distribution or changes the host's default distribution.

The Linux account starts with a **locked password**. No password is generated,
accepted as an argument, or logged. CFD execution works through WSL's default
user. Tell the user how to set a password locally if they need `sudo`; see the
setup notes. Never request their password in chat.

Success requires the exact `WM_PROJECT_VERSION`, a nonempty `WM_PROJECT_DIR`,
and `blockMesh -help` under the new Linux user. Only then does the controller
back up and update the exact provider in the workspace `.cfd-agent.json`.
It preserves unrelated providers, workflows, rules, and profiles. A matching
pre-existing profile is required; creating arbitrary solver profiles is outside
this installer. Case-local overrides remain authoritative and are not edited.

On failure, retain the partially created distribution and logs, report its name,
and stop. Do not silently retry installation (which could create another WSL),
delete a distribution, change package versions, or weaken permissions. If
installation succeeded but config writing failed, use the verified result as
evidence for a focused config repair rather than installing again.

After setup, load `cfd-case-agent` and run normal `inspect`/`plan` for the
selected case. Report any case-local override still pointing at another WSL.
Environment setup does not authorize mesh or solver execution.
