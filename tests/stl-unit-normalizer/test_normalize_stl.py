import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / 'distribution/OpenCode-CFD-Agent/.agents/skills/stl-unit-normalizer/scripts/normalize_stl.py'
SPEC = importlib.util.spec_from_file_location('normalize_stl', SCRIPT)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)
ASCII = b'''solid inlet
facet normal 0 0 1
outer loop
vertex -100 0 0
vertex 100 0 0
vertex 0 200 0
endloop
endfacet
endsolid inlet
'''

class NormalizationTests(unittest.TestCase):
    def test_ascii_preserves_regions_normals_and_scales_about_origin(self):
        data, report = module.transform(ASCII, 0.001)
        self.assertIn(b'solid inlet', data)
        self.assertIn(b'facet normal 0 0 1', data)
        self.assertEqual(report['source_bounds']['extents'], [200, 200, 0])
        self.assertEqual(report['output_bounds']['min'], [-0.1, 0, 0])
        self.assertEqual(report['output_bounds']['extents'], [0.2, 0.2, 0])

    def test_binary_even_with_solid_header_preserves_other_bytes(self):
        data = b'solid binary'.ljust(80, b' ') + struct.pack('<I12fH', 1, 0, 0, 1, -100, 0, 0, 100, 0, 0, 0, 200, 0, 19)
        output, report = module.transform(data, 0.001)
        self.assertEqual(report['format'], 'binary')
        self.assertEqual(output[:96], data[:96])
        self.assertEqual(output[-2:], data[-2:])
        self.assertAlmostEqual(report['output_bounds']['extents'][0], 0.2)
        self.assertEqual(len(output), len(data))

    def test_preview_write_provenance_and_double_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'raw.stl').write_bytes(ASCII)
            report = module.normalize(root, 'raw.stl', 'active/part.stl', 'mm')
            self.assertFalse(report['written'])
            self.assertFalse((root/'active').exists())
            report = module.normalize(root, 'raw.stl', 'active/part.stl', 'mm', True)
            self.assertEqual((root/'raw.stl').read_bytes(), ASCII)
            recorded = json.loads((root/'active/part.stl.units.json').read_text())
            self.assertEqual(recorded['output_sha256'], module.sha256((root/'active/part.stl').read_bytes()))
            with self.assertRaisesRegex(ValueError, 'double scaling'):
                module.normalize(root, 'active/part.stl', 'again.stl', 'mm', True)
            report = module.normalize(root, 'active/part.stl', 'copy.stl', 'm', True)
            self.assertEqual(report['factor'], 1)
            self.assertEqual((root/'copy.stl').read_bytes(), (root/'active/part.stl').read_bytes())
            with self.assertRaisesRegex(ValueError, 'already exists'):
                module.normalize(root, 'raw.stl', 'active/part.stl', 'mm', True)
            with self.assertRaisesRegex(ValueError, 'in-place'):
                module.normalize(root, 'raw.stl', 'raw.stl', 'mm', True)
            with self.assertRaisesRegex(ValueError, 'workspace'):
                module.normalize(root, 'raw.stl', '../escape.stl', 'mm', True)
            (root/'active/part.stl').write_bytes(ASCII)
            with self.assertRaisesRegex(ValueError, 'provenance'):
                module.normalize(root, 'active/part.stl', 'stale.stl', 'm', True)

    def test_invalid_inputs(self):
        for data in (b'', ASCII.replace(b'100', b'nan'), ASCII.replace(b'endfacet', b''), ASCII.replace(b'vertex 0 200 0', b'vertex 0 200')):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    module.transform(data, 0.001)

if __name__ == '__main__':
    unittest.main()
