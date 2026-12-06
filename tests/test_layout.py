"""The main window with a project open: it fits the minimum size, and sizing the sidebar's table
can't run inside itself (the macOS crash). Needs a display; skipped without one (Linux CI).

Nothing here redraws the window (no update(), no mainloop): GitHub's macOS runner hangs as
soon as Tk redraws, while update_idletasks() (layout only) works there.
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

import tkinter as tk  # noqa: E402

from latchwork import settings  # noqa: E402
from latchwork.app import min_size  # noqa: E402

MIN_W, MIN_H = min_size()


class LayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest("no display: %s" % e)
        cls.tmp = tempfile.TemporaryDirectory()
        # never touch the real settings or crash log
        cls._saved = settings.SETTINGS, settings.CRASH_LOG
        settings.SETTINGS = os.path.join(cls.tmp.name, "settings.json")
        settings.CRASH_LOG = os.path.join(cls.tmp.name, "crash.log")
        from latchwork import app as lw
        from latchwork.project import Project
        cls.app = lw.App(cls.root, os.path.join(ROOT, "data", "palette.csv"), remember=False)
        project = Project.from_image_file(os.path.join(ROOT, "examples", "landscape.png"),
                                          os.path.join(cls.tmp.name, "landscape.latchwork"))
        project.suggest(cls.app.yarns, cls.app.palette_name, cls.app.brands, cls.app.weight)
        project.save()
        cls.app.open_project(project.path)
        cls.root.geometry("%dx%d" % (MIN_W, MIN_H))
        cls.root.update_idletasks()
        # The width the main column gets at the minimum size: the window less the sidebar and
        # its 1 px divider. The key hints wrap to the column's width when the window reports
        # its size, which without a redraw happens at some random moment on macOS and never on
        # Windows: lay them out at this width on every system, as the real app would.
        cls.main_w = MIN_W - int(cls.app.sidebar.cget("width")) - 1
        cls.app.layout_hints(cls.main_w)
        cls.root.update_idletasks()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        settings.SETTINGS, settings.CRASH_LOG = cls._saved
        cls.tmp.cleanup()

    def test_fits_minimum_width(self):
        """At the minimum size the main button row (up to Assign) fits the main column. The
        row can't shrink; the comparison panels beside it can (so the window's total requested
        width isn't the test), and the sidebar has a fixed width (its tables scroll)."""
        nav = self.app.assign_main.master
        print("\n  %s: button row %d px in a %d px main column at %d x %d" % (
            sys.platform, nav.winfo_reqwidth(), self.main_w, MIN_W, MIN_H))
        self.assertLessEqual(nav.winfo_reqwidth(), self.main_w)

    def test_size_columns_never_nests(self):
        """On macOS, widening the sidebar delivers the table's <Configure> at once, inside
        size_columns, which used to nest until the stack ran out. Simulate that: configure()
        calls size_columns straight back. It must not run inside itself."""
        sb = self.app.sidebar
        depth = [0, 0]   # now, deepest
        real_size, real_configure = sb._size_columns, sb.configure

        def size():
            depth[0] += 1
            depth[1] = max(depth[1], depth[0])
            try:
                real_size()
            finally:
                depth[0] -= 1

        def configure(*args, **kw):
            result = real_configure(*args, **kw)
            if "width" in kw:
                sb.size_columns()          # what Aqua does
            return result

        widths = iter(range(300, 100000, 7))     # the table never seems to settle
        sb._size_columns, sb.configure = size, configure
        sb.tree.winfo_width = lambda: next(widths)
        sb.winfo_width = lambda: 2000
        try:
            for _ in range(5):
                sb._width_for = None
                sb.size_columns()
        finally:
            del sb._size_columns, sb.configure, sb.tree.winfo_width, sb.winfo_width
        self.assertEqual(depth[1], 1)

    def test_sidebar_widened_once_per_width(self):
        """The same table width never widens the sidebar twice (no resize ping-pong)."""
        sb = self.app.sidebar
        calls = []
        real_configure = sb.configure

        def configure(*args, **kw):
            if "width" in kw:
                calls.append(kw["width"])
            return real_configure(*args, **kw)

        sb.configure = configure
        sb.tree.winfo_width = lambda: 300
        sb.winfo_width = lambda: 330
        try:
            sb._width_for = None
            real_configure(width=200)                # too narrow: it will want to widen
            for _ in range(4):
                real_configure(width=200)            # and keeps being told it didn't happen
                sb.size_columns()
        finally:
            del sb.configure, sb.tree.winfo_width, sb.winfo_width
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
