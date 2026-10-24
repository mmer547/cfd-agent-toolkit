"""Create the tested Windows/Python 3.11 environment; never called by normal runs."""
import argparse
import os
from pathlib import Path
import platform
import subprocess
import sys
import venv
from postprocess import SKILL, PostError, inside, runtime

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--wheelhouse', type=Path, help='workspace-local offline wheel directory')
    args = parser.parse_args(argv)
    if os.name != 'nt' or sys.version_info[:2] != (3, 11) or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise PostError('supported setup target is Windows x64 with Python 3.11')
    workspace = args.workspace.resolve()
    environment = inside(workspace, '.venv-postprocess')
    wheels = inside(workspace, args.wheelhouse) if args.wheelhouse else None
    if wheels is not None and not wheels.is_dir():
        raise PostError('wheelhouse directory does not exist')
    if environment.exists() and not (environment / 'pyvenv.cfg').is_file():
        raise PostError('environment path exists but is not a virtual environment')
    if not environment.exists():
        venv.EnvBuilder(with_pip=True).create(environment)
    python = runtime(workspace)
    command = [str(python), '-m', 'pip', '--use-feature=truststore', 'install', '--only-binary=:all:',
               '-r', str(SKILL / 'requirements-lock-win-py311.txt')]
    if wheels:
        command += ['--no-index', '--find-links', str(wheels)]
    subprocess.run(command, check=True)
    subprocess.run([str(python), '-m', 'pip', 'check'], check=True)
    subprocess.run([str(python), str(SKILL / 'scripts/postprocess.py'), '--workspace', str(workspace), 'doctor'], check=True)
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (PostError, OSError, subprocess.CalledProcessError) as exc:
        print(f'setup-postprocess: {exc}', file=sys.stderr)
        raise SystemExit(2)
