"""Write known results of Latchwork's project handling to a JSON file, for the web version's
tests: it must read, change and write .latchwork files exactly as this app does.

    python tools/export_project_reference.py OUT.json

A small made-up image (seeded, so the output only changes when the code or the palette does)
goes through the same steps the app takes: a new project, suggestions, assigning, carrying
over, candidates, a project saved before brands existed, and assigning from a yarn image.
Everything happens in memory or a temporary folder; no real project or palette is written.
"""
import base64
import json
import os
import random
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from latchwork import pixelart  # noqa: E402
from latchwork.colormath import DEFAULT_COLOR_WEIGHT  # noqa: E402
from latchwork.palette import active, load_bank  # noqa: E402
from latchwork.project import Project  # noqa: E402

from export_reference import PALETTE, source_version  # noqa: E402

W, H = 12, 9


def make_image(rng, yarns):
    """Pixel art: a few exact yarn colors, a few others, transparent corners, an alpha edge."""
    picks = [y.rgb for y in rng.sample(yarns, 5)]
    others = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(6)]
    colors = picks + others
    px = []
    for yy in range(H):
        for xx in range(W):
            if (xx, yy) in ((0, 0), (W - 1, 0)):
                px.append((0, 0, 0, 0))
            elif (xx, yy) == (1, 0):
                px.append(colors[0] + (127,))      # just transparent
            elif (xx, yy) == (2, 0):
                px.append(colors[1] + (128,))      # just opaque
            else:
                px.append(colors[(xx // 2 + yy // 3 * 6) % len(colors)] + (255,))
    return pixelart.PixelImage(W, H, px)


def frozen(project):
    """The file as it is now (to_json shares the settings dict with the project)."""
    return json.loads(json.dumps(project.to_json()))


def pixels_json(img):
    return {"width": img.width, "height": img.height, "data": [v for p in img.pixels for v in p]}


def main(out):
    rng = random.Random(20261207)
    yarns, brands = load_bank(PALETTE)
    act = active(yarns)
    name = os.path.basename(PALETTE)

    img = make_image(rng, act)
    png = pixelart.encode_png(img)
    p = Project.from_image_bytes(png, "made-up.png", "made-up.latchwork")
    fresh = frozen(p)

    p.suggest(act, name, brands, DEFAULT_COLOR_WEIGHT)
    suggested = frozen(p)

    c = p.colors
    p.assign(c[0].hex, act[3], name, brands)
    p.carry(c[1].hex, Project.snapshot(act[10], name, brands), "Valley rug")
    p.assign(c[2].hex, act[20], name, brands)
    p.unassign(c[2].hex)
    p.toggle_candidate(c[3].hex, act[5])
    p.toggle_candidate(c[3].hex, act[6])
    p.toggle_candidate(c[3].hex, act[5])        # unmarked again
    p.settings.update({"holes_per_inch": 3.33, "sort": {"colors": ["count", True]}})
    p.suggest(act, name, brands, 0.0)           # only unassigned colors change
    edited = frozen(p)

    # earlier projects to carry over from, newest first
    older = Project.from_image_bytes(png, "made-up.png", "older.latchwork")
    older.assign(c[4].hex, act[30], name, brands)
    older.assign(c[5].hex, act[31], name, brands)
    newer = Project.from_image_bytes(png, "made-up.png", "newer.latchwork")
    newer.assign(c[5].hex, act[32], name, brands)
    newer.assign(c[0].hex, act[33], name, brands)   # assigned in p already: not offered
    options = p.carry_options([("Newer rug", newer), ("Older rug", older)])

    # a file saved before brands existed: names carried the brand as a suffix
    legacy_doc = json.loads(json.dumps(edited))
    for col, old in zip(legacy_doc["colors"], ("Gold RH", "Sage L&T", "Brass", None)):
        if old:
            col["yarn"] = {"name": old, "hex": "#808040", "palette": "palette.csv"}
            col["confirmed"] = True
    legacy_doc["colors"].append({"hex": "#123456", "count": 9, "yarn": None, "confirmed": False})
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "legacy.latchwork")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(legacy_doc, fh)
        legacy_loaded = frozen(Project.load(path))

    # a yarn image: this rug recolored with yarn colors
    yarn_of = {c[0].hex: act[0].rgb, c[1].hex: act[1].rgb, c[2].hex: (1, 2, 3)}
    split_hex = c[3].hex
    ypx = []
    for i, (r, g, b, a) in enumerate(img.pixels):
        h = "#%02X%02X%02X" % (r, g, b)
        if a < pixelart.TRANSPARENT_BELOW:
            ypx.append((0, 0, 0, 0))
        elif h == split_hex:
            ypx.append(act[2].rgb + (255,) if i % 3 else (0, 0, 0, 0))
        elif h in yarn_of:
            ypx.append(tuple(yarn_of[h]) + (255,))
        else:
            ypx.append((0, 0, 0, 0))
        if h == c[4].hex:
            ypx[-1] = act[7].rgb + (255,)
    yarn_img = pixelart.PixelImage(W, H, ypx)
    read = p.read_yarn_image(yarn_img, yarns)

    def result(r):
        kind, v = r
        if kind == "yarn":
            return {"kind": kind, "yarn": {"name": v.sku, "brand": v.brand, "hex": v.hex}}
        if kind == "split":
            return {"kind": kind, "colors": [[h, n] for h, n in v]}
        if kind == "unknown":
            return {"kind": kind, "hex": v}
        return {"kind": kind}

    doc = {
        "about": "Known results of the Latchwork desktop app's project handling "
                 "(tools/export_project_reference.py).",
        "source": source_version(),
        "palette": name,
        "weight": DEFAULT_COLOR_WEIGHT,
        "pixels": pixels_json(img),
        "png": base64.b64encode(png).decode("ascii"),
        "fresh": fresh,
        "suggested": suggested,
        "steps": {"assign": [c[0].hex, act[3].sku, act[3].brand],
                  "carry": [c[1].hex, act[10].sku, act[10].brand, "Valley rug"],
                  "assignThenUnassign": [c[2].hex, act[20].sku, act[20].brand],
                  "candidates": [c[3].hex, [act[5].sku, act[5].brand], [act[6].sku, act[6].brand]],
                  "settings": {"holes_per_inch": 3.33, "sort": {"colors": ["count", True]}},
                  "resuggestWeight": 0.0},
        "edited": edited,
        "carry": {
            "sources": [{"name": "Newer rug", "assign": [[c[5].hex, act[32].sku, act[32].brand],
                                                         [c[0].hex, act[33].sku, act[33].brand]]},
                        {"name": "Older rug", "assign": [[c[4].hex, act[30].sku, act[30].brand],
                                                         [c[5].hex, act[31].sku, act[31].brand]]}],
            "options": {h: [{"source": s, "yarn": y} for s, y in opts] for h, opts in options.items()},
        },
        "legacy": {"file": legacy_doc, "loaded": legacy_loaded},
        "yarnImage": {"pixels": pixels_json(yarn_img),
                      "results": {h: result(r) for h, r in read.items()}},
    }
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("wrote %s: %d colors, from %s" % (out, len(p.colors), doc["source"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
