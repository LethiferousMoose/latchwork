import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from latchwork.widgets import font_families, free_name, pt  # noqa: E402


class FreeNameTest(unittest.TestCase):
    def test_free_name(self):
        with tempfile.TemporaryDirectory() as d:
            def touch(n):
                open(os.path.join(d, n), "w").close()
            self.assertEqual(free_name(d, "Ninji-pattern.html"), "Ninji-pattern.html")
            touch("Ninji-pattern.html")
            self.assertEqual(free_name(d, "Ninji-pattern.html"), "Ninji-pattern (1).html")
            touch("Ninji-pattern (1).html")
            self.assertEqual(free_name(d, "Ninji-pattern.html"), "Ninji-pattern (2).html")
            # a file that brings another along: both must be free
            touch("palette-yarns.brands.csv")
            brands = lambda p: [p[:-4] + ".brands.csv"]
            self.assertEqual(free_name(d, "palette-yarns.csv", brands), "palette-yarns (1).csv")


class FontFamiliesTest(unittest.TestCase):
    def test_font_families(self):
        windows = ("Segoe UI", "Consolas", "Segoe UI Symbol")
        self.assertEqual(font_families("win32"), windows)
        self.assertEqual(font_families("darwin"), ("Helvetica Neue", "Menlo", "Helvetica Neue"))
        # Linux: the first installed of the narrower fonts, DejaVu (Tk's fallback) last
        ubuntu = {"DejaVu Sans", "DejaVu Sans Mono", "Ubuntu", "Ubuntu Sans", "Ubuntu Mono"}
        self.assertEqual(font_families("linux", ubuntu), ("Ubuntu Sans", "Ubuntu Mono", "Ubuntu Sans"))
        self.assertEqual(font_families("linux", {"Cantarell", "Liberation Mono"}),
                         ("Cantarell", "Liberation Mono", "Cantarell"))
        self.assertEqual(font_families("linux", set()),
                         ("DejaVu Sans", "DejaVu Sans Mono", "DejaVu Sans"))


class FontSizeTest(unittest.TestCase):
    def test_pt(self):
        # sizes are written for Windows; macOS draws 1 pt as 1 px, so they're larger there
        for size in (8, 9, 10, 11, 16):
            self.assertEqual(pt(size, "win32"), size)
            self.assertEqual(pt(size, "linux"), size)
        self.assertEqual([pt(s, "darwin") for s in (8, 9, 10, 11, 16)], [12, 13, 14, 16, 23])


if __name__ == "__main__":
    unittest.main()
