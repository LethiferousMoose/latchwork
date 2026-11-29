"""Screenshots of Latchwork on a macOS CI runner (temporary: for checking the Mac layout).

    python tools/mac_screenshots.py OUT_FOLDER

Draws a small demo image, makes a project from it in a temporary folder (with temporary
settings), opens it in the app and saves full-screen PNGs with macOS's screencapture: the main
window at 1300x820 and at its minimum size, and the Plan tab. Also prints font facts.
"""
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import font as tkfont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from latchwork import settings  # noqa: E402

TMP = tempfile.mkdtemp()
settings.SETTINGS = os.path.join(TMP, "settings.json")
from latchwork import app as lw  # noqa: E402
from latchwork import widgets  # noqa: E402
from latchwork.project import Project  # noqa: E402

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "shots")
os.makedirs(OUT, exist_ok=True)


def demo_image(root, path):
    """40x30 landscape: sky, sun, hills, a tree and ground, saved as PNG."""
    img = tk.PhotoImage(master=root, width=40, height=30)
    img.put("#AAD2F0", to=(0, 0, 40, 12))
    img.put("#87BEEB", to=(0, 12, 40, 18))
    img.put("#5A9646", to=(0, 18, 40, 26))
    img.put("#966E46", to=(0, 26, 40, 30))
    img.put("#FADC5A", to=(29, 3, 35, 9))
    img.put("#326E32", to=(8, 10, 14, 16))
    img.put("#6E4628", to=(10, 16, 12, 22))
    img.write(path, format="png")


def shoot(name):
    root.update_idletasks()
    root.update()
    path = os.path.join(OUT, name + ".png")
    print("capturing", name, flush=True)
    try:   # may wait for a screen-recording permission nobody can grant: don't hang the job
        r = subprocess.run(["screencapture", "-x", path], timeout=20, capture_output=True,
                           text=True)
        print("screencapture exit", r.returncode, r.stderr.strip(), "| file",
              os.path.getsize(path) if os.path.exists(path) else "none", flush=True)
    except (OSError, subprocess.SubprocessError) as e:   # not on a Mac, or it hung
        print("no screenshot:", e, flush=True)
    print("shot", name, "| window", root.winfo_width(), root.winfo_height(), "at",
          root.winfo_rootx(), root.winfo_rooty(), "| contents want", root.winfo_reqwidth(),
          root.winfo_reqheight(), flush=True)


root = tk.Tk()
png = os.path.join(TMP, "landscape.png")
demo_image(root, png)
app = lw.App(root, os.path.join(ROOT, "data", "palette.csv"), remember=False)
project = Project.from_image_file(png, os.path.join(TMP, "landscape.latchwork"))
project.suggest(app.yarns, app.palette_name, app.brands, app.weight)
project.save()
app.open_project(project.path)
for c in app.project.colors[:4]:      # some assigned, some suggested
    app.select_project_color(c.hex)
    app.assign()
root.geometry("1300x820+40+60")

print("platform", sys.platform, "| Tk", tk.TkVersion, "| scaling", root.tk.call("tk", "scaling"))
print("families", widgets.UI_FAMILY, "/", widgets.MONO_FAMILY)
for name in ("TkDefaultFont", "TkHeadingFont", "TkFixedFont"):
    print(name, tkfont.nametofont(name).actual())
f = tkfont.Font(font=widgets.UI_FONT)
print("UI_FONT", f.actual(), "| linespace", f.metrics("linespace"), "| 'Better match'",
      f.measure("Better match"), "px", flush=True)
# Does tk scaling reach fonts here? Compare point sizes with pixel sizes (negative).
for spec in ((widgets.UI_FAMILY, 10), (widgets.UI_FAMILY, -10), (widgets.UI_FAMILY, -13),
             ("TkDefaultFont",), (".AppleSystemUIFont", 13), (".AppleSystemUIFont", -13)):
    g = tkfont.Font(font=spec) if len(spec) > 1 else tkfont.nametofont(spec[0])
    print("measure %-28r linespace %2d  'Better match' %3d px" % (
        spec, g.metrics("linespace"), g.measure("Better match")), flush=True)
for scaling in (1.0, 2.0):
    root.tk.call("tk", "scaling", scaling)
    g = tkfont.Font(family=widgets.UI_FAMILY, size=10)
    print("with tk scaling %.1f: 10 pt is 'Better match' %d px" % (scaling,
                                                                   g.measure("Better match")))
root.tk.call("tk", "scaling", widgets.WINDOWS_SCALING)

steps = [
    (2500, lambda: shoot("1-main-1300x820")),
    (500, lambda: app.sidebar.tabs.select(1)),
    (1500, lambda: shoot("2-plan-tab")),
    (500, lambda: (app.sidebar.tabs.select(0), root.geometry("1240x780"))),
    (2000, lambda: shoot("3-main-minimum-1240x780")),
    (500, root.destroy),
]


def run(i=0):
    delay, step = steps[i]

    def go():
        step()
        if i + 1 < len(steps):
            run(i + 1)
    root.after(delay, go)


run()
root.after(60000, root.destroy)   # never hang the job
root.mainloop()
