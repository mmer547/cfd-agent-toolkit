import copy
import fnmatch
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from fixture import make_case

ROOT=Path(__file__).resolve().parents[2]
SCRIPTS=ROOT/'distribution/OpenCode-CFD-Agent/.agents/skills/cfd-postprocess/scripts'
sys.path.insert(0,str(SCRIPTS))
import postprocess as post

class PostprocessTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace=Path(self.temp.name)
        self.case=make_case(self.workspace/'cases'/'sample')
        self.request={'case':'cases/sample','jobs':[{'tool':'velocity-slice','normal':'z','origins':[[0,0,0.25],[0,0,0.75]],'color_range':[0,10]}]}

    def test_multi_slice_order_time_and_no_side_effects(self):
        before=sorted(str(p.relative_to(self.case)) for p in self.case.rglob('*'))
        with patch.object(post.subprocess,'run') as run:
            plan=post.plan(self.workspace,self.request)
        self.assertEqual([j['origin'][2] for j in plan['jobs']],[0.25,0.75])
        self.assertEqual([j['time'] for j in plan['jobs']],['1','1'])
        self.assertEqual(len({j['id'] for j in plan['jobs']}),2)
        self.assertEqual(plan['jobs'][0]['color_range'],[0,10])
        run.assert_not_called()
        self.assertEqual(before,sorted(str(p.relative_to(self.case)) for p in self.case.rglob('*')))

    def test_missing_exact_time_rejected(self):
        self.request['jobs'][0]['time']=0.8
        with self.assertRaisesRegex(post.PostError,'does not exist'):
            post.plan(self.workspace,self.request)

    def test_invalid_options_and_numbers_rejected(self):
        for changes in [{'origins':[]},{'origins':[[0,0]]},{'origins':[[0,0,float('nan')]]},
                        {'time':True},{'color_range':[5,2]},{'output':'../../escape.png'},
                        {'normal':'oblique'},{'dpi':0},{'cmap':'--execute'}]:
            request=copy.deepcopy(self.request);request['jobs'][0].update(changes)
            with self.subTest(changes=changes),self.assertRaises(post.PostError):
                post.plan(self.workspace,request)

    def test_required_geometry_and_positive_values(self):
        for job in [{'tool':'velocity-average'},{'tool':'velocity-average','pitch':0},
                    {'tool':'cylindrical-unfold'},{'tool':'cylindrical-unfold','radius':-1}]:
            with self.subTest(job=job),self.assertRaises(post.PostError):
                post.plan(self.workspace,{'case':'cases/sample','jobs':[job]})

    def test_surface_lic_cannot_silently_ignore_common_range(self):
        self.request['jobs'][0].update(tool='velocity-slice-position',surface_lic=True)
        with self.assertRaisesRegex(post.PostError,'SurfaceLIC'):
            post.plan(self.workspace,self.request)

    def test_paths_cannot_escape_workspace_or_case(self):
        for name in ['../outside',str(self.workspace.parent)]:
            with self.subTest(name=name),self.assertRaises(post.PostError):
                post.plan(self.workspace,{'case':name,'jobs':[{'tool':'residuals'}]})
        with self.assertRaises(post.PostError):
            post.plan(self.workspace,{'case':'cases/sample','jobs':[{'tool':'residuals','logs':'../../../'}]})

    def test_preflight_checks_all_jobs_before_execution(self):
        self.request['jobs'].append({'tool':'cylindrical-unfold','radius':0})
        with patch.object(post,'execute') as execute,self.assertRaises(post.PostError):
            report=post.plan(self.workspace,self.request)
            post.execute(self.workspace,report)
        execute.assert_not_called()
        self.assertFalse((self.case/'.cfd-runs').exists())

    def test_missing_environment_does_not_install(self):
        with patch.object(post.subprocess,'run') as run,self.assertRaisesRegex(post.PostError,'setup'):
            post.doctor(self.workspace)
        run.assert_not_called()

    def test_failure_keeps_manifest_and_prior_artifacts_stops_remaining_jobs(self):
        self.request['jobs'][0]['origins'].append([0,0,0.5])
        report=post.plan(self.workspace,self.request)
        calls=[]
        def fake_run(command,**kwargs):
            calls.append(command)
            payload=json.loads(Path(command[-1]).read_text(encoding='utf-8'))
            if len(calls)==1:
                (Path(payload['output_dir'])/(payload['id']+'.png')).write_bytes(b'completed-output')
            return SimpleNamespace(returncode=0 if len(calls)==1 else 1)
        with patch.object(post,'doctor',return_value={'python':'test'}),patch.object(post.subprocess,'run',side_effect=fake_run):
            with self.assertRaises(post.PostError):
                post.execute(self.workspace,report)
        self.assertEqual(len(calls),2)
        run=next((self.case/'.cfd-runs/postprocess').iterdir())
        state=json.loads((run/'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(state['status'],'failed')
        self.assertEqual(state['artifacts'],['001-velocity-slice.png'])
        self.assertEqual([r['status'] for r in state['results']],['completed','failed'])
        self.assertFalse(list(self.case.glob('.postprocess-*.foam')))

    def test_source_snapshot_hashes(self):
        self.assertEqual(post.verify_source()['commit'],'8fb94196ba54cacba5824bda3b5f771970bc1638')

    def test_all_tools_are_plannable(self):
        jobs=[{'tool':'velocity-slice','origins':[[0,0,0.5]]},
              {'tool':'velocity-slice-position','origins':[[0,0,0.5]],'scalars':'Ux'},
              {'tool':'velocity-average','pitch':0.1,'plot':True},
              {'tool':'cylindrical-unfold','radius':0.5,'vtk':True},
              {'tool':'residuals'}]
        self.assertEqual(len(post.plan(self.workspace,{'case':'cases/sample','jobs':jobs})['jobs']),5)

    def test_skill_metadata_and_permissions(self):
        package=ROOT/'distribution/OpenCode-CFD-Agent'
        self.assertIn('$cfd-postprocess',(post.SKILL/'agents/openai.yaml').read_text(encoding='utf-8-sig'))
        permissions=json.loads((package/'opencode.json').read_text(encoding='utf-8'))['permission']
        self.assertEqual(permissions['skill']['cfd-postprocess'],'allow')
        def decision(command):
            result=permissions['*']
            for pattern,value in permissions['bash'].items():
                if fnmatch.fnmatchcase(command,pattern):result=value
            return result
        self.assertEqual(decision('python .agents/skills/cfd-postprocess/scripts/postprocess.py --workspace . run --request request.json --execute'),'allow')
        self.assertEqual(decision('python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace .'),'ask')
        self.assertEqual(decision('wsl.exe -d Ubuntu'),'deny')

if __name__=='__main__':
    unittest.main()
