# Setup and recovery notes

Source: [mmer547/OpenFOAM_bat_installer](https://github.com/mmer547/OpenFOAM_bat_installer),
commit `e46c67cc63a2c21c906d6777ccd81bcfa01932f4`.
`vendor/source.json` records byte hashes of the original BAT and PowerShell files.
They are retained unchanged for provenance and optional manual use, not invoked
by the agent controller. The original project describes itself as under test
and its installer license as not yet determined; preserve that notice when
redistributing the source. This integration does not assign a new license to it.

## Requirements and machine changes

- Windows 10 21H2 or newer / Windows 11, Windows Python 3.10+, WSL2-capable
  virtualization, and enough free disk space for Ubuntu, OpenFOAM and ParaView.
- WSL with custom `--name` support. `inspect` checks the local CLI capability;
  no claim of compatibility is based only on a version number.
- Internet access for Microsoft/Canonical Ubuntu 24.04 and official OpenFOAM apt
  repositories. The OpenCFD repository bootstrap uses its official script.
- WSL enablement/update may need an elevated host session and a Windows restart.
  The controller never opens a hidden UAC window or restarts Windows. Reopen the
  agent with the required privilege if the host permits it; otherwise the user
  can run the displayed controller command in an administrator terminal.

Only installation actions have network or system side effects. The dedicated
controller invokes `wsl.exe`; ordinary agent shell calls remain denied by the
distributed OpenCode and Claude Code settings. Host policies may still prevent
installation. Never bypass those policies.

Microsoft references:
[WSL installation](https://learn.microsoft.com/en-us/windows/wsl/install) and
[WSL commands](https://learn.microsoft.com/en-us/windows/wsl/basic-commands).

## Password handling

The adaptation creates a normal Linux account in the sudo group, with a locked
password. WSL starts as that user without a Linux password. `sudo` needs a
password set by the user locally. Show this command with the actual returned
distribution and user names, for the user to run in their own terminal:

```powershell
wsl.exe --distribution OpenFOAM-Foundation-14 --user root -- passwd openfoam
```

This is a manual credential step, not a command to run in a captured agent
session. Password input stays in the user's terminal. There is no NOPASSWD sudo
configuration. The manual upstream BAT keeps its original interactive credential
behavior; its output must not be captured into chat or agent logs.

## Progress, failure, and resumption

Each real operation writes `.cfd-setup/<UTC-time>-<id>/`. Installation streams to
`install.log`, PowerShell checkpoints to `result.json`, and the controller writes
`state.json`. These contain no credentials. Follow the log using the host's file
reader during long operations. The failure checkpoint contains the intended WSL
name even when creation did not complete; verify the machine state with `inspect`.

An unsuccessful installation leaves partial WSL state for investigation. Do not
run `install` repeatedly: names are automatically numbered and a new attempt may
create another distribution. Preserve logs and agree on a repair or a new
installation with the user. No unregister/delete function is provided.

After a successful installer result, the controller rechecks WSL visibility and
the exact OpenFOAM environment as the Linux user, then updates the matching
provider. The previous workspace config is saved as `config.before.json` in the
run folder. If the config changes concurrently, it refuses to overwrite it.
If this final step fails, preserve `result.json` and repair the provider using its
`distribution` and `bashrc`; do not reinstall. A case-local `.cfd-agent.json` may
override this shared provider and must be reviewed separately.

`enable-wsl` always stops after the command and requests a restart/readiness
check. `update-wsl` stops for a fresh inspection. Neither automatically continues
into Ubuntu installation. If `wsl.exe` itself cannot be found, Windows servicing
must first restore/enable WSL; report that blocker without fabricating success.
