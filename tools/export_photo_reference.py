"""Write known results of Latchwork's yarn-photo colors to a JSON file, for the web version's
tests: the average and suggested color of a photo, as the Add/Edit yarn window shows them.

    python tools/export_photo_reference.py OUT.json

Shop photos aren't ours to share, so the photos are made up: seeded noise over gradients, in
sizes that need no shrinking, one whole step and several (thin, to keep the file small). Tk reads them, as the app does.
"""
import base64
import json
import os
import random
import sys
import tkinter as tk

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from latchwork import photos  # noqa: E402
from test_project import make_png  # noqa: E402

from export_reference import source_version  # noqa: E402


def photo(rng, w, h, base):
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            for i, c in enumerate(base):
                v = c + (x * (i + 1) - y * (2 - i)) // 9 + rng.randint(-12, 12)
                row.append(max(0, min(255, v)))
        rows.append(bytes(row))
    return make_png(w, h, rows, 2)


def main(out):
    rng = random.Random(1280)
    root = tk.Tk()
    root.withdraw()
    cases = []
    for w, h, base in ((300, 120, (90, 140, 200)), (801, 37, (200, 60, 40)),
                       (1203, 29, (60, 110, 50)), (400, 50, (240, 230, 210))):
        data = photo(rng, w, h, base)
        path = os.path.join(os.path.dirname(os.path.abspath(out)), "_photo.png")
        with open(path, "wb") as fh:
            fh.write(data)
        avg, suggested = photos.colors(photos.load(path, master=root))
        os.remove(path)
        cases.append({"png": base64.b64encode(data).decode("ascii"), "width": w, "height": h,
                      "average": list(avg), "suggested": list(suggested)})
    root.destroy()
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"source": source_version(), "photos": cases}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
