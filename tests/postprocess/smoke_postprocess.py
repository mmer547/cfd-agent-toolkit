"""Run real vendored processing on a tiny generated case; never invokes CFD."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import uuid
from fixture import make_case
ROOT=Path(__file__).resolve().parents[2]
SCRIPTS=ROOT/'distribution/OpenCode-CFD-Agent/.agents/skills/cfd-postprocess/scripts'
sys.path.insert(0,str(SCRIPTS))
import postprocess

def main():
    case=make_case(ROOT/'tmp'/('postprocess-smoke-'+uuid.uuid4().hex[:8]))
    request={'case':str(case.relative_to(ROOT)), 'jobs':[
        {'tool':'velocity-slice','time':'1','normal':'z','origins':[[0,0,0.25],[0,0,0.75]],'color_range':[0,10]},
        {'tool':'velocity-slice-position','time':'1','normal':'x','origins':[[0.25,0,0]],'scalars':'Ux','color_range':[0,4]},
        {'tool':'velocity-average','time':'1','normal':'z','pitch':0.25,'start':0.125,'end':0.875,'plot':True},
        {'tool':'cylindrical-unfold','time':'1','radius':0.75,'axis':'z','vtk':True},
        {'tool':'residuals'},
        {'tool':'velocity-slice-position','time':'1','normal':'z','origins':[[0,0,0.25]],'surface_lic':True},
        {'tool':'cylindrical-unfold','time':'1','radius':0.75,'surface_lic':True}
    ]}
    report=postprocess.plan(ROOT,request)
    result=postprocess.execute(ROOT,report)
    run=Path(result['run'])
    with (run/'004-velocity-average.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    assert rows
    for row in rows:
        for key,value in [('Ux',2),('Uy',4),('Uz',6)]:
            assert abs(float(row[key])-value)<1e-6,row
    from PIL import Image,ImageStat
    for path in run.glob('*.png'):
        with Image.open(path) as image:
            assert min(image.size)>100
            assert max(ImageStat.Stat(image.convert('RGB')).stddev)>5
    assert not list(case.glob('.postprocess-*.foam'))
    assert json.loads((run/'manifest.json').read_text(encoding='utf-8'))['status']=='completed'
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
