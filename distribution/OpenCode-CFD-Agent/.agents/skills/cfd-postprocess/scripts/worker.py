"""Private adapter for fixed vendored commands. Called only by postprocess.py."""
import json
from pathlib import Path
import runpy
import sys
from postprocess import SKILL, TOOLS

def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
    name = TOOLS[job['tool']]
    output = Path(job['output_dir']) / job['id']
    primary = output.with_suffix('.csv' if job['tool'] == 'velocity-average' else '.png')
    argv = [str(SKILL / 'vendor/foam_tools' / name / (name + '.py')),
            job.get('logs', job['input']), '-o', str(primary)]
    for key in ('time', 'normal', 'dpi', 'cmap', 'scalars', 'pitch', 'start', 'end', 'offset', 'radius', 'axis', 'title'):
        if key in job:
            argv += ['--' + key.replace('_', '-'), str(job[key])]
    for key in ('origin', 'axis_origin'):
        if key in job:
            argv += ['--' + key.replace('_', '-'), ','.join(str(v) for v in job[key])]
    for key in ('surface_lic', 'triangles'):
        if job.get(key):
            argv += ['--' + key.replace('_', '-')]
    for key, suffix in (('plot', '.png'), ('vtk', '.vtp')):
        if job.get(key):
            argv += ['--' + key, str(output.with_suffix(suffix))]
    if job['tool'] != 'residuals':
        import pyvista as pv
        # VTK 9.7 removed AddActor2D; preserve upstream behavior with AddViewProp.
        if not hasattr(pv.Renderer, 'AddActor2D'):
            pv.Renderer.AddActor2D = pv.Renderer.AddViewProp
        reader = pv.OpenFOAMReader(job['input'])
        if float(job['time']) not in reader.time_values:
            raise RuntimeError('requested time is not available to the OpenFOAM reader')
    if 'color_range' in job:
        original = pv.Plotter.add_mesh
        def add_mesh(self, *args, **kwargs):
            kwargs['clim'] = tuple(job['color_range'])
            return original(self, *args, **kwargs)
        pv.Plotter.add_mesh = add_mesh
    sys.argv = argv
    try:
        runpy.run_path(argv[0], run_name='__main__')
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise
    expected = [primary]
    if job.get('plot'):
        expected.append(output.with_suffix('.png'))
    if job.get('vtk'):
        expected.append(output.with_suffix('.vtp'))
    for path in expected:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f'expected output missing: {path}')

if __name__ == '__main__':
    main()
