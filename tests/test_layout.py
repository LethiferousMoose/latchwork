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
        cls.scalings = [("Tk started", cls.scaling())]
        cls.app = lw.App(cls.root, os.path.join(ROOT, "data", "palette.csv"), remember=False)
        cls.scalings.append(("app built", cls.scaling()))
        project = Project.from_image_file(os.path.join(ROOT, "examples", "landscape.png"),
                                          os.path.join(cls.tmp.name, "landscape.latchwork"))
        project.suggest(cls.app.yarns, cls.app.palette_name, cls.app.brands, cls.app.weight)
        project.save()
        cls.app.open_project(project.path)
        cls.scalings.append(("project open", cls.scaling()))
        cls.root.geometry("%dx%d" % (MIN_W, MIN_H))
        cls.root.update_idletasks()
        cls.scalings.append(("laid out", cls.scaling()))
        # The width the main column gets at the minimum size: the window less the sidebar and
        # its 1 px divider. The key hints wrap to the column's width when the window reports
        # its size, which without a redraw happens at some random moment on macOS and never on
        # Windows: lay them out at this width on every system, as the real app would.
        cls.main_w = MIN_W - int(cls.app.sidebar.cget("width")) - 1
        cls.app.layout_hints(cls.main_w)
        cls.root.update_idletasks()

    @classmethod
    def scaling(cls):
        return float(cls.root.tk.call("tk", "scaling"))

    @classmethod
    def tearDownClass(cls):
        # Diagnostic (macOS CI once read 1.001 here after the app set 1.451): when does Tk's
        # scaling change, and do fonts follow? Prints only.
        from tkinter import font as tkfont
        from latchwork.widgets import UI_FONT
        cls.scalings.append(("tests done", cls.scaling()))
        f = tkfont.Font(root=cls.root, font=UI_FONT)
        d = tkfont.nametofont("TkDefaultFont", root=cls.root)
        print("\n  %s scaling: %s" % (sys.platform, ", ".join("%s %.3f" % x for x in cls.scalings)))
        print("  %s fonts now: UI_FONT 'Better match' %d px, linespace %d; TkDefaultFont %s, "
              "'Better match' %d px" % (sys.platform, f.measure("Better match"),
                                        f.metrics("linespace"), d.actual("size"),
                                        d.measure("Better match")))
        # Does tk scaling change font sizes here at all? The same fonts, newly made, at three
        # scalings in one run (points, and pixels as a control that should never change).
        from latchwork.widgets import UI_FAMILY
        for value in (1.0, 1.451, 2.0):
            cls.root.tk.call("tk", "scaling", value)
            pt = tkfont.Font(root=cls.root, family=UI_FAMILY, size=10)
            px = tkfont.Font(root=cls.root, family=UI_FAMILY, size=-13)
            print("  %s at tk scaling %.3f (reads back %.3f): 10 pt 'Better match' %d px, "
                  "linespace %d | -13 px %d px | TkDefaultFont %d px"
                  % (sys.platform, value, cls.scaling(), pt.measure("Better match"),
                     pt.metrics("linespace"), px.measure("Better match"),
                     d.measure("Better match")))
        cls.root.destroy()
        settings.SETTINGS, settings.CRASH_LOG = cls._saved
        cls.tmp.cleanup()

    def test_fits_minimum_width(self):
        """At the minimum size the main button row (up to Assign) fits the main column. The
        row can't shrink; the comparison panels beside it can (so the window's total requested
        width isn't the test), and the sidebar has a fixed width (its tables scroll)."""
        nav = self.app.assign_main.master
        inner = self.app.sidebar.winfo_children()
        print("\n  %s: main column %d px at the minimum; button row %d px %s; window would like "
              "%d px; sidebar %s px, its contents %d px" % (
                  sys.platform, self.main_w, nav.winfo_reqwidth(),
                  [b.winfo_reqwidth() for b in nav.winfo_children()],
                  self.root.winfo_reqwidth(), self.app.sidebar.cget("width"),
                  max(w.winfo_reqwidth() for w in inner if w.winfo_manager())))
        print("  %s: window would like %d px high (minimum %d); key hints on %d line(s)" % (
            sys.platform, self.root.winfo_reqheight(), MIN_H, len(self.app._hint_split)))
        self.assertLessEqual(nav.winfo_reqwidth(), self.main_w)

    def test_zz_size_breakdown(self):
        """Diagnostic, prints only: what every part of the window asks for (width x height),
        as LAYOUT lines. Widget paths are the same on every system, so the lines of two CI
        runs (Windows and macOS) can be matched up to see which parts grow where."""
        def walk(w, depth):
            kids = w.winfo_children()
            mgr = w.winfo_manager() or "-"
            text = ""
            try:
                text = str(w.cget("text"))[:24]
            except tk.TclError:
                pass
            print("LAYOUT %s %s %s %d %d %s %a" % (sys.platform, w, w.winfo_class(),
                                                   w.winfo_reqwidth(), w.winfo_reqheight(),
                                                   mgr, text))
            if depth < 6:
                for k in kids:
                    if k.winfo_manager():          # skip windows and unmanaged widgets
                        walk(k, depth + 1)
        walk(self.root, 0)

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
