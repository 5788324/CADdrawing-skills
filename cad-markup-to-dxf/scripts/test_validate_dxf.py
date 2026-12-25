"""Synthetic regression: python -m unittest discover -s scripts -p test_validate_dxf.py."""
from pathlib import Path
import tempfile
import unittest

import ezdxf
from validate_dxf import check


class ValidateDxfTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.dxf"

    def make(self, kind="pattern", pixel=False, associative=False):
        doc = ezdxf.new("R2010")
        hatch = doc.modelspace().add_hatch()
        if kind == "edge":
            hatch.paths.add_edge_path().add_arc((0, 0), 10, 0, 360)
        elif kind == "circle":
            hatch.paths.add_polyline_path([(-1, 0, 1), (1, 0, 1)], is_closed=True, flags=1)
        else:
            hatch.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True, flags=1)
            hatch.set_pattern_fill("ANSI31")
        if pixel:
            hatch.dxf.pixel_size = 1.0
            hatch.dxf.associative = int(associative)
        doc.saveas(self.path)

    def result(self, generated=True):
        before = self.path.read_bytes()
        result = check(self.path, generated)
        self.assertEqual(self.path.read_bytes(), before)
        return result

    def test_normal(self):
        for kind in ("pattern", "circle", "edge"):
            with self.subTest(kind=kind):
                self.make(kind)
                self.assertEqual(self.result()[0], [])

    def test_pixel_size(self):
        self.make(pixel=True)
        errors, warnings, _, _, count = self.result()
        self.assertEqual(count, 1)
        self.assertTrue(any("group 47" in error for error in errors))
        errors, warnings, _, _, count = self.result(generated=False)
        self.assertEqual(errors, [])
        self.assertTrue(any("group 47" in warning for warning in warnings))
        self.make(pixel=True, associative=True)
        self.assertEqual(self.result()[4], 0)

    def test_bad_vertex_count(self):
        self.make()
        lines = self.path.read_text().splitlines()
        start = next(i for i in range(0, len(lines), 2)
                     if lines[i].strip() == "0" and lines[i+1] == "HATCH")
        idx = next(i for i in range(start+2, len(lines), 2) if lines[i].strip() == "93")
        lines[idx+1] = "5"
        self.path.write_text("\n".join(lines) + "\n")
        self.assertTrue(any("93 vertex count" in error for error in self.result()[0]))


if __name__ == "__main__":
    unittest.main()
