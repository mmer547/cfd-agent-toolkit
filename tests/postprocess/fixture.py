"""Synthetic structured OpenFOAM case, no OpenFOAM executable required."""
from pathlib import Path

def header(cls, obj):
    return f'FoamFile\n{{ version 2.0; format ascii; class {cls}; object {obj}; }}\n'

def make_case(case: Path):
    mesh = case / 'constant/polyMesh'
    mesh.mkdir(parents=True)
    (case / 'system').mkdir()
    (case / 'system/controlDict').write_text(header('dictionary', 'controlDict') +
        'application simpleFoam;\nstartFrom startTime;\nstartTime 0;\nstopAt endTime;\nendTime 1;\ndeltaT 1;\nwriteControl timeStep;\nwriteInterval 1;\n', encoding='utf-8')
    n, nz = 4, 2
    points = [(i*0.5-1, j*0.5-1, k*0.5) for k in range(nz+1) for j in range(n+1) for i in range(n+1)]
    def idx(i,j,k):
        return k*(n+1)**2+j*(n+1)+i
    faces = {}
    cell = 0
    for k in range(nz):
        for j in range(n):
            for i in range(n):
                a,b,c,d,e,f,g,h = [idx(*p) for p in [(i,j,k),(i+1,j,k),(i+1,j+1,k),(i,j+1,k),
                                                   (i,j,k+1),(i+1,j,k+1),(i+1,j+1,k+1),(i,j+1,k+1)]]
                for face in [(a,d,c,b),(e,f,g,h),(a,b,f,e),(b,c,g,f),(c,d,h,g),(d,a,e,h)]:
                    key=tuple(sorted(face))
                    if key in faces:
                        faces[key][2]=cell
                    else:
                        faces[key]=[face,cell,None]
                cell+=1
    ordered=sorted(faces.values(),key=lambda f:(f[2] is None, f[1]))
    internal=[f for f in ordered if f[2] is not None]
    def write_list(name, cls, values):
        (mesh/name).write_text(header(cls,name)+str(len(values))+'\n(\n'+'\n'.join(values)+'\n)\n',encoding='utf-8')
    write_list('points','vectorField',['('+' '.join(map(str,p))+')' for p in points])
    write_list('faces','faceList',['4('+' '.join(map(str,f[0]))+')' for f in ordered])
    write_list('owner','labelList',[str(f[1]) for f in ordered])
    write_list('neighbour','labelList',[str(f[2]) for f in internal])
    (mesh/'boundary').write_text(header('polyBoundaryMesh','boundary')+f'1\n(\nwalls\n{{ type wall; nFaces {len(ordered)-len(internal)}; startFace {len(internal)}; }}\n)\n',encoding='utf-8')
    for time, velocity in [('0','(1 2 3)'),('1','(2 4 6)')]:
        (case/time).mkdir()
        (case/time/'U').write_text(header('volVectorField','U')+f'dimensions [0 1 -1 0 0 0 0];\ninternalField uniform {velocity};\nboundaryField {{ walls {{ type fixedValue; value uniform {velocity}; }} }}\n',encoding='utf-8')
    (case/'logs').mkdir()
    for variable in ['Ux','Uy','Uz','k']:
        (case/'logs'/f'{variable}_0').write_text('0 0.1\n1 0.01\n2 0.001\n',encoding='utf-8')
    return case
