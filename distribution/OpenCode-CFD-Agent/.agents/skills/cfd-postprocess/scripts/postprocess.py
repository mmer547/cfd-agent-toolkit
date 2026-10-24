"""Workspace-local postprocessing; standard-library planning and isolated workers."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone

SKILL = Path(__file__).resolve().parents[1]
TOOLS = {
    'velocity-slice': 'foam_velocity_slice',
    'velocity-slice-position': 'foam_velocity_slice_position',
    'velocity-average': 'foam_velocity_slice_average',
    'cylindrical-unfold': 'foam_cylindrical_slice_unfold',
    'residuals': 'foam_log_plot',
}
COMMON = {'tool', 'time', 'normal', 'dpi', 'cmap'}
FIELDS = {
    'velocity-slice': COMMON | {'origins', 'color_range'},
    'velocity-slice-position': COMMON | {'origins', 'scalars', 'surface_lic', 'color_range'},
    'velocity-average': COMMON - {'cmap'} | {'pitch', 'start', 'end', 'offset', 'plot'},
    'cylindrical-unfold': COMMON - {'normal'} | {'radius', 'axis', 'axis_origin', 'scalars', 'surface_lic', 'vtk', 'triangles', 'color_range'},
    'residuals': {'tool', 'logs', 'dpi', 'title'},
}

class PostError(RuntimeError):
    pass

def inside(root: Path, value: str | Path) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise PostError(f'path escapes workspace: {value}')
    return path

def number(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PostError(f'{name} must be a finite number')
    if positive and value <= 0:
        raise PostError(f'{name} must be positive')
    return value

def triplet(value, name):
    if not isinstance(value, list) or len(value) != 3:
        raise PostError(f'{name} must contain three coordinates')
    return [number(x, name) for x in value]

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def runtime(workspace):
    return inside(workspace, '.venv-postprocess/Scripts/python.exe' if os.name == 'nt' else '.venv-postprocess/bin/python')

def verify_source():
    source = read_json(SKILL / 'vendor/source.json')
    for relative, expected in source['sha256'].items():
        file = SKILL / 'vendor/foam_tools' / relative
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise PostError(f'vendored source changed: {relative}')
    return source

def plan(workspace, request):
    if not isinstance(request, dict) or set(request) != {'case', 'jobs'}:
        raise PostError('request requires exactly case and jobs')
    case = inside(workspace, request['case'])
    if not (case / 'system/controlDict').is_file() or not (case / 'constant').is_dir():
        raise PostError('case requires system/controlDict and constant')
    # Reject junctions/symlinks leading out of the workspace, including output parents.
    for path in case.rglob('*'):
        inside(workspace, path)
    output_root = inside(workspace, case / '.cfd-runs/postprocess')
    if not output_root.is_relative_to(case):
        raise PostError('postprocessing outputs must remain inside the case')
    if not isinstance(request['jobs'], list) or not request['jobs']:
        raise PostError('jobs must be a nonempty list')
    jobs = []
    for spec in request['jobs']:
        if not isinstance(spec, dict) or spec.get('tool') not in TOOLS:
            raise PostError('unknown postprocessing tool')
        tool = spec['tool']
        unknown = set(spec) - FIELDS[tool]
        if unknown:
            raise PostError(f'unsupported options for {tool}: {sorted(unknown)}')
        job = dict(spec)
        for key in ('normal', 'axis'):
            if key in job and job[key] not in ('x', 'y', 'z'):
                raise PostError(f'{key} must be x, y, or z')
        for key in ('pitch', 'radius'):
            if key in job:
                number(job[key], key, positive=True)
        for key in ('start', 'end', 'offset'):
            if key in job:
                number(job[key], key)
        if 'start' in job and 'end' in job and job['end'] <= job['start']:
            raise PostError('end must exceed start')
        for key in ('surface_lic', 'plot', 'vtk', 'triangles'):
            if key in job and not isinstance(job[key], bool):
                raise PostError(f'{key} must be boolean')
        if 'dpi' in job and (type(job['dpi']) is not int or job['dpi'] <= 0):
            raise PostError('dpi must be a positive integer')
        for key in ('title', 'scalars', 'cmap'):
            if key in job and (not isinstance(job[key], str) or not job[key] or job[key].startswith('-')):
                raise PostError(f'{key} must be a nonempty value, not an option')
        if 'color_range' in job:
            r = job['color_range']
            if not isinstance(r, list) or len(r) != 2:
                raise PostError('color_range must contain min and max')
            if number(r[0], 'color_range') >= number(r[1], 'color_range'):
                raise PostError('color_range max must exceed min')
            if job.get('surface_lic'):
                raise PostError('shared color_range with SurfaceLIC is not supported')
        if tool == 'velocity-average' and 'pitch' not in job:
            raise PostError('velocity-average requires pitch')
        if tool == 'cylindrical-unfold':
            if 'radius' not in job:
                raise PostError('cylindrical-unfold requires radius')
            if 'axis_origin' in job:
                triplet(job['axis_origin'], 'axis_origin')
        if tool == 'residuals':
            logs = inside(workspace, case / job.get('logs', 'logs'))
            if not logs.is_relative_to(case) or not logs.is_dir() or not any(logs.glob('Ux*')) and not any(logs.glob('Uy*')) and not any(logs.glob('Uz*')) and not any(logs.glob('k*')) and not any(logs.glob('epsilon*')) and not any(logs.glob('omega*')):
                raise PostError('foamLog residual data missing; prepare logs through cfd-case-agent first')
            job['logs'] = str(logs)
        else:
            if not (case / 'constant/polyMesh').is_dir():
                raise PostError('reconstructed constant/polyMesh required; reconstruct through cfd-case-agent first')
            field = 'U'
            if tool == 'cylindrical-unfold' and job.get('scalars') not in (None, 'U_r', 'Ur', 'U_radial'):
                field = job['scalars']
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', field):
                    raise PostError('invalid field name')
            times = sorted((float(p.name), p.name) for p in case.iterdir()
                           if p.is_dir() and re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', p.name)
                           and math.isfinite(float(p.name))
                           and ((p / field).is_file() or (p / (field + '.gz')).is_file()))
            if not times:
                raise PostError(f'no reconstructed time directory containing {field}')
            requested = job.get('time', 'latest')
            if isinstance(requested, bool):
                raise PostError('time cannot be boolean')
            if requested in ('latest', 'first'):
                selected = times[-1 if requested == 'latest' else 0][1]
            else:
                try:
                    value = float(requested)
                except (TypeError, ValueError):
                    raise PostError('time must be first, latest, or an existing numeric time')
                selected = next((name for t, name in times if t == value), None)
                if selected is None:
                    raise PostError(f'requested time does not exist: {requested}')
            job['time'] = selected
        if tool.startswith('velocity-slice'):
            origins = job.pop('origins', None)
            if not isinstance(origins, list) or not origins:
                raise PostError('origins must be a nonempty list of [x,y,z] coordinates')
            for origin in origins:
                jobs.append({**job, 'origin': triplet(origin, 'origins')})
        else:
            jobs.append(job)
    for i, job in enumerate(jobs, 1):
        job['id'] = f'{i:03d}-{job["tool"]}'
    return {'mode': 'dry-run', 'case': str(case), 'output_root': str(output_root),
            'jobs': jobs, 'source_commit': verify_source()['commit'],
            'marker_policy': 'create a unique empty .foam marker for this run, then remove it',
            'color_policy': 'explicit color_range is shared; otherwise each image uses its own range'}

def doctor(workspace):
    python = runtime(workspace)
    if not python.is_file():
        raise PostError('postprocessing environment missing; run setup-postprocess.py first')
    result = subprocess.run([str(python), '-c',
        'import json,sys,numpy,matplotlib,pyvista,vtk; print(json.dumps({"python":sys.version,"numpy":numpy.__version__,"matplotlib":matplotlib.__version__,"pyvista":pyvista.__version__,"vtk":vtk.vtkVersion.GetVTKVersion()}))'],
        capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise PostError('postprocessing environment check failed: ' + result.stderr)
    return json.loads(result.stdout)

def execute(workspace, report):
    versions = doctor(workspace)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:8]
    run = inside(workspace, Path(report['output_root']) / run_id)
    run.mkdir(parents=True, exist_ok=False)
    manifest = {**report, 'mode': 'execute', 'versions': versions, 'status': 'running', 'results': []}
    write_json(run / 'manifest.json', manifest)
    marker = Path(report['case']) / ('.postprocess-' + run_id + '.foam')
    created = False
    try:
        if any(j['tool'] != 'residuals' for j in report['jobs']):
            with marker.open('x', encoding='utf-8'):
                pass
            created = True
        for job in report['jobs']:
            payload = {**job, 'input': str(marker), 'output_dir': str(run)}
            job_file = run / (job['id'] + '.json')
            write_json(job_file, payload)
            print(f'[postprocess] START {job["id"]}; logs={run}', file=sys.stderr, flush=True)
            with (run / (job['id'] + '.log')).open('w', encoding='utf-8') as log:
                result = subprocess.run([str(runtime(workspace)), str(SKILL / 'scripts/worker.py'), str(job_file)],
                    cwd=run, stdout=log, stderr=subprocess.STDOUT,
                    env={**os.environ, 'MPLBACKEND': 'Agg', 'PYTHONUTF8': '1'})
            record = {'id': job['id'], 'returncode': result.returncode, 'status': 'failed' if result.returncode else 'completed'}
            manifest['results'].append(record)
            write_json(run / 'manifest.json', manifest)
            if result.returncode:
                raise PostError(f'{job["id"]} failed; see {run / (job["id"] + ".log")}')
            print(f'[postprocess] DONE {job["id"]}', file=sys.stderr, flush=True)
        manifest['status'] = 'completed'
    except BaseException as exc:
        manifest['status'] = 'interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed'
        manifest['error'] = str(exc)
        raise
    finally:
        if created:
            marker.unlink(missing_ok=True)
        manifest['artifacts'] = [p.name for p in run.iterdir() if p.suffix in ('.png', '.csv', '.vtp')]
        write_json(run / 'manifest.json', manifest)
    return {'run': str(run), 'manifest': str(run / 'manifest.json'), 'artifacts': manifest['artifacts']}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('action', choices=['doctor', 'plan', 'run'])
    parser.add_argument('--request', type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    workspace = args.workspace.resolve()
    if args.action == 'doctor':
        result = doctor(workspace)
    else:
        if args.request is None:
            raise PostError('--request is required')
        report = plan(workspace, read_json(inside(workspace, args.request)))
        result = execute(workspace, report) if args.action == 'run' and args.execute else report
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (PostError, OSError, ValueError, TypeError) as exc:
        print(f'postprocess: {exc}', file=sys.stderr)
        raise SystemExit(2)
