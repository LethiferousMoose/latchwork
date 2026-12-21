"""Write known results of Latchwork's planning to a JSON file, for the web version's tests:
yarn quantities, packs, sizes and the yarn list CSV.

    python tools/export_plan_reference.py OUT.json

Uses the same made-up image as export_project_reference.py, with yarns shared by several
colors, one yarn the palette doesn't have, unassigned colors, and several settings.
Everything happens in memory or a temporary folder; no real project or palette is written.
"""
import json
import os
import random
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from latchwork import pixelart  # noqa: E402
from latchwork import palette as pal  # noqa: E402
from latchwork import plan as pl  # noqa: E402
from latchwork.project import Project  # noqa: E402

from export_project_reference import frozen, make_image  # noqa: E402
from export_reference import PALETTE, source_version  # noqa: E402

SETTINGS = [
    {},
    {"spare_percent": 10},
    {"spare_percent": 12.5, "holes_per_inch": 3.33, "border_side": 2, "border_top": 5, "border_bottom": 0},
    {"spare_percent": None, "holes_per_inch": 0, "border_side": "x", "border_top": "6"},
]


def plan_json(plan):
    return {
        "lines": [{"name": l.name, "brand": l.brand, "hex": l.hex, "pack": l.pack, "count": l.count,
                   "colors": l.colors, "need": l.need(plan.spare)} for l in plan.lines],
        "unassigned": [c.hex for c in plan.unassigned],
        "assigned_count": plan.assigned_count, "unassigned_count": plan.unassigned_count,
        "total_packs": plan.total_packs, "total_pieces_to_cut": plan.total_pieces_to_cut,
        "canvas": plan.canvas, "finished_in": plan.finished_in,
        "canvas_cells": plan.canvas_cells, "canvas_in": plan.canvas_in,
    }


def main(out):
    yarns, brands = pal.load_bank(PALETTE)
    act = pal.active(yarns)
    name = os.path.basename(PALETTE)
    by_key = {y.key: y for y in yarns}

    def resolve(yarn, brand):
        y = by_key.get(pal.yarn_key(yarn, brand))
        return (True, pal.effective_pack(y, brands)) if y else (False, None)

    png = pixelart.encode_png(make_image(random.Random(20261213), act))
    p = Project.from_image_bytes(png, "made-up.png", "made-up.latchwork")
    cut = next(y for y in act if not pal.effective_pack(y, brands))
    packed = next(y for y in act if pal.effective_pack(y, brands))
    for c, y in zip(p.colors, (cut, packed, cut, packed, act[40], act[90], act[91])):
        p.assign(c.hex, y, name, brands)
    # a yarn the palette doesn't have keeps its own pack size, one it has takes the palette's
    p.entry(p.colors[4].hex).yarn.update({"name": "Long gone", "brand": "Elsewhere", "pack": 4})
    p.entry(p.colors[1].hex).yarn["pack"] = 7
    p.entry(p.colors[3].hex).yarn["pack"] = 7

    cases = []
    for settings in SETTINGS:
        p.settings = dict(settings)
        plan = pl.Plan(p, resolve)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "list.csv")
            pl.write_yarn_list(plan, path)
            with open(path, newline="", encoding="utf-8-sig") as fh:
                csv_text = fh.read()
        cases.append({"project": frozen(p), "plan": plan_json(plan), "csv": csv_text})

    # all of them together: the same yarns with different spare %, pooled
    names = ["case %d" % i for i in range(len(cases))]
    plans = []
    for case in cases:
        p.settings = dict(case["project"]["settings"])
        plans.append(pl.Plan(p, resolve))
    shared = pl.SharedPlan(list(zip(names, plans)))
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "shared.csv")
        pl.write_shared_list(shared, path)
        with open(path, newline="", encoding="utf-8-sig") as fh:
            shared_csv = fh.read()
    shared_json = {
        "names": names,
        "lines": [{"name": l.name, "brand": l.brand, "hex": l.hex, "pack": l.pack, "count": l.count,
                   "per": [l.per.get(i) for i in range(len(names))], "need": list(l.need())}
                  for l in shared.lines],
        "total_packs": shared.total_packs, "total_pieces_to_cut": shared.total_pieces_to_cut,
        "csv": shared_csv,
    }

    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"source": source_version(), "cases": cases, "shared": shared_json}, fh, indent=1)
        fh.write("\n")
    print("wrote %s: %d cases" % (out, len(cases)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
