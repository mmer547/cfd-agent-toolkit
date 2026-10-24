# Dependency setup and offline delivery

Use Windows x64 / CPython 3.11. Keep `.venv-postprocess/` out of Git and recreate it
on each receiving computer. The package lock includes transitive dependencies.
Online setup is separate from normal processing; runtime never downloads tools.
The setup uses the operating system certificate store through pip truststore,
without disabling certificate verification.

On a connected Windows x64/Python 3.11 computer, prepare an offline wheel directory:

```powershell
python -m pip --use-feature=truststore download --only-binary=:all: -r .agents/skills/cfd-postprocess/requirements-lock-win-py311.txt -d wheelhouse-postprocess
```

Copy that directory into the destination calculation workspace, then run:

```powershell
python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace . --wheelhouse wheelhouse-postprocess
```

`doctor` checks imports and reports versions. It does not prove that graphics
rendering works. Validate a small representative case and inspect the first PNG,
CSV and optional SurfaceLIC image when setting up another computer.
Keep the upstream source snapshot, its provenance manifest and the validated lock
together when distributing an update. Do not silently track upstream main.
