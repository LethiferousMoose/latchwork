"""Write known results of Latchwork's color math and matching to a JSON file, for the web
version's tests: it must compute the same numbers as this app.

    python tools/export_reference.py OUT.json

Uses data/palette.csv (the real palette, including its GIMP L* column) and fixed inputs; the
random inputs are seeded, so the results only change when the math or the palette does (the
"source" field records which commit made the file).
"""
import csv
import json
import os
import random
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from latchwork import colormath as cm  # noqa: E402
from latchwork.palette import active, load_bank  # noqa: E402

PALETTE = os.path.join(ROOT, "data", "palette.csv")
WEIGHTS = (0.0, cm.DEFAULT_COLOR_WEIGHT, 1.0)
TOP = 10          # matches kept per target and weight


def source_version():
    try:
        return subprocess.run(["git", "describe", "--always", "--dirty"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def sample_rgbs(rng):
    """A coarse grid over the whole cube, then seeded random colors."""
    levels = (0, 36, 73, 109, 146, 182, 219, 255)
    grid = [(r, g, b) for r in levels for g in levels for b in levels]
    return grid + [tuple(rng.randrange(256) for _ in range(3)) for _ in range(300)]


def main(out):
    rng = random.Random(20261206)
    with open(PALETTE, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    yarns, brands = load_bank(PALETTE)
    act = active(yarns)
    act_labs = [y.lab for y in act]

    rgbs = sample_rgbs(rng)
    targets = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(200)]
    targets += [y.rgb for y in act]           # every yarn must land on itself first

    doc = {
        "about": "Known results from the Latchwork desktop app (tools/export_reference.py). "
                 "Colors are sRGB 0-255; Lab is CIE L*a*b* (D50) as GIMP 2.10 shows it.",
        "source": source_version(),
        "defaultColorWeight": cm.DEFAULT_COLOR_WEIGHT,
        "palette": {
            # The CSV rows as stored (lightest first), with GIMP's own L* for each.
            "rows": [{"name": r["sku"], "brand": r["brand"], "rgb": [int(r["r"]), int(r["g"]), int(r["b"])],
                      "hex": r["hex"], "L_gimp": float(r["L_gimp"]),
                      "retired": bool((r.get("retired") or "").strip())} for r in rows],
            "brands": [{"name": b.name, "pack": b.pack} for b in brands],
            # The yarns matching ranks against: active ones, lightest first (stable sort).
            "active": [{"name": y.sku, "brand": y.brand, "hex": y.hex} for y in act],
        },
        "colors": [{"rgb": list(c), "L": cm.lightness(*c), "lab": list(cm.rgb_to_lab(*c)),
                    "lch": list(cm.rgb_to_lch(*c))} for c in rgbs],
        "lchToRgb": [{"lch": list(lch), "rgb": list(cm.lch_to_rgb(*lch))} for lch in
                     [(L, C, h) for L in (0, 5, 25, 50, 75, 97.5, 100) for C in (0, 20, 60, 120)
                      for h in (0, 45, 100.4, 180, 232.7, 300)]],
        "grayForLightness": [{"L": L, "v": cm.gray_for_lightness(L)}
                             for L in (0, 1, 4.1, 8, 8.1, 25, 50, 62.6, 97.5, 100)],
        "averageRgb": [{"pixels": px, "rgb": list(cm.average_rgb(px))} for px in (
            [[0, 0, 0], [255, 255, 255]],
            [[255, 0, 0], [0, 0, 255]],
            [[10, 20, 30]],
            [list(rng.randrange(256) for _ in range(3)) for _ in range(50)],
        )],
        "suggestFromPhoto": [{"rgb": list(c), "suggested": list(cm.suggest_from_photo(c))}
                             for c in rgbs[::7]],
        # Python rounds halves to even: 0.5 -> 0, 1.5 -> 2, 2.5 -> 2.
        "toHex": [{"rgb": list(c), "hex": cm.to_hex(*c)} for c in (
            (0, 0, 0), (255, 255, 255), (0.5, 1.5, 2.5), (254.5, 253.5, 127.5),
            (12.49, 12.51, 99.999), (136, 160, 72))],
        "parseHex": [{"text": t, "rgb": None if cm.parse_hex(t) is None else list(cm.parse_hex(t))}
                     for t in ("#88A048", "88a048", " #88A048 ", "# 88A048", "#88A04", "#88A0481",
                               "#GGGGGG", "", "#")],
        "matchOrder": [{"rgb": list(t), "weight": w,
                        "top": cm.match_order(cm.rgb_to_lab(*t), act_labs, w)[:TOP]}
                       for t in targets for w in WEIGHTS],
        "nearestIndex": [{"L": L, "Ls": Ls, "index": cm.nearest_index(L, Ls)} for L, Ls in (
            (50, [10, 40, 60, 90]), (50, [40, 60]), (0, [5, 1, 1]), (100, [99.5, 100.5]))],
    }
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print("wrote %s: %d colors, %d match targets x %d weights, from %s"
          % (out, len(rgbs), len(targets), len(WEIGHTS), doc["source"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
