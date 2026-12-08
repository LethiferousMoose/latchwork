"""Write known results of Latchwork's image reading to a JSON file, for the web version's tests:
it must read every PNG, GIF and BMP to exactly the same pixels as this app (or refuse the same
ones).

    python tools/export_image_reference.py OUT.json

Builds small images of every kind (seeded, so the output only changes when the code does) and
records what pixelart.decode makes of them. GIFs are read through Tk, as the app does.
"""
import base64
import json
import os
import random
import struct
import sys
import tkinter as tk
import zlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from latchwork import pixelart  # noqa: E402
from test_bmp import make_bmp  # noqa: E402
from test_project import _chunk, make_png  # noqa: E402

from export_reference import source_version  # noqa: E402


# ---------- PNG ----------
def png_cases(rng):
    w, h = 7, 5
    out = []
    for ct, depths in ((0, (1, 2, 4, 8, 16)), (2, (8, 16)), (3, (1, 2, 4, 8)), (4, (8, 16)),
                       (6, (8, 16))):
        for depth in depths:
            channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
            stride = (w * channels * depth + 7) // 8
            plte = None
            if ct == 3:
                n = min(1 << depth, 20)
                plte = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(n)]
                maxi = n - 1
                rows = []
                for _ in range(h):          # palette indexes, packed
                    bits = "".join(format(rng.randint(0, maxi), "0%db" % depth) for _ in range(w))
                    bits += "0" * (stride * 8 - len(bits))
                    rows.append(bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)))
            elif depth < 8:
                rows = []
                for _ in range(h):
                    bits = "".join(format(rng.randrange(1 << depth), "0%db" % depth) for _ in range(w))
                    bits += "0" * (stride * 8 - len(bits))
                    rows.append(bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)))
            else:
                rows = [bytes(rng.randrange(256) for _ in range(stride)) for _ in range(h)]
            name = "png type %d depth %d" % (ct, depth)
            out.append((name, make_png(w, h, rows, ct, depth, plte, filters=(0, 1, 2, 3, 4))))
            # with transparency
            trns = None
            if ct == 3:
                trns = bytes(rng.choice((0, 127, 128, 255)) for _ in range(len(plte) - 3))
            elif ct == 0:
                if depth == 16:
                    trns = rows[1][0:2]
                elif depth == 8:
                    trns = struct.pack(">H", rows[1][0])
                else:
                    trns = struct.pack(">H", rows[1][0] >> (8 - depth))
            elif ct == 2:
                trns = rows[2][0:6] if depth == 16 else struct.pack(">HHH", *rows[2][0:3])
            if trns is not None:
                out.append((name + " tRNS", make_png(w, h, rows, ct, depth, plte, trns,
                                                     filters=(4, 3, 2, 1, 0))))
    # the image data split over several IDAT chunks, and unknown chunks in between
    one = make_png(w, h, [bytes(rng.randrange(256) for _ in range(w * 3)) for _ in range(h)], 2)
    i = one.index(b"IDAT") - 4
    n = struct.unpack(">I", one[i:i + 4])[0]
    body = one[i + 8:i + 8 + n]
    split = one[:i] + _chunk(b"gAMA", struct.pack(">I", 45455)) + _chunk(b"IDAT", body[:10]) + \
        _chunk(b"tEXt", b"Comment\0hi") + _chunk(b"IDAT", body[10:]) + one[i + 12 + n:]
    out.append(("png split IDAT", split))
    # refused
    good = make_png(2, 2, [b"\x01\x02\x03\x04\x05\x06"] * 2, 2)
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 1)
    out.append(("png interlaced", pixelart.PNG_SIG + _chunk(b"IHDR", ihdr) + good[33:]))
    out.append(("png truncated", good[:-30] + _chunk(b"IEND", b"")))
    out.append(("png no header", pixelart.PNG_SIG + _chunk(b"IEND", b"")))
    bad = bytearray(good)
    j = bad.index(b"IDAT") + 6
    bad[j:j + 4] = b"\xff\xff\xff\xff"
    out.append(("png damaged data", bytes(bad)))
    out.append(("png bad filter", pixelart.PNG_SIG + _chunk(b"IHDR", struct.pack(
        ">IIBBBBB", 2, 1, 8, 2, 0, 0, 0)) + _chunk(b"IDAT", zlib.compress(b"\x07" + b"\0" * 6)) +
        _chunk(b"IEND", b"")))
    out.append(("png palette index out of range",
                make_png(3, 1, [bytes([0, 1, 5])], 3, 8, [(1, 2, 3), (4, 5, 6)])))
    out.append(("png bad depth", pixelart.PNG_SIG + _chunk(
        b"IHDR", struct.pack(">IIBBBBB", 1, 1, 3, 0, 0, 0, 0)) + _chunk(b"IEND", b"")))
    return out


# ---------- GIF ----------
def lzw(indices, min_code):
    """GIF LZW data that never grows the code width: a clear code before the table fills."""
    clear = 1 << min_code
    end, width = clear + 1, min_code + 1
    run = clear - 2
    codes = []
    for k in range(0, len(indices), run):
        codes.append(clear)
        codes.extend(indices[k:k + run])
    codes.append(end)
    bits, nbits, out = 0, 0, bytearray()
    for c in codes:
        bits |= c << nbits
        nbits += width
        while nbits >= 8:
            out.append(bits & 255)
            bits >>= 8
            nbits -= 8
    if nbits:
        out.append(bits & 255)
    blocks = bytearray()
    for k in range(0, len(out), 255):
        part = out[k:k + 255]
        blocks.append(len(part))
        blocks.extend(part)
    return bytes([min_code]) + bytes(blocks) + b"\0"


def table_bits(n):
    b = 1
    while (1 << b) < n:
        b += 1
    return b


def make_gif(sw, sh, frames, global_table=None, bg=0):
    """frames: dicts with w, h, left, top, indexes (row-major), table (local), trans, interlace."""
    head = b"GIF89a" + struct.pack("<HH", sw, sh)
    if global_table:
        bits = table_bits(len(global_table))
        head += bytes([0x80 | ((bits - 1) << 4) | (bits - 1), bg, 0])
        head += b"".join(bytes(c) for c in global_table) + b"\0\0\0" * ((1 << bits) - len(global_table))
    else:
        head += bytes([0, 0, 0])
    body = b""
    for f in frames:
        if f.get("trans") is not None:
            body += b"\x21\xf9\x04" + bytes([1]) + b"\0\0" + bytes([f["trans"]]) + b"\0"
        packed = 0x40 if f.get("interlace") else 0
        table = f.get("table")
        tb = 0
        if table:
            tb = table_bits(len(table))
            packed |= 0x80 | (tb - 1)
        body += b"\x2c" + struct.pack("<HHHH", f.get("left", 0), f.get("top", 0), f["w"], f["h"])
        body += bytes([packed])
        if table:
            body += b"".join(bytes(c) for c in table) + b"\0\0\0" * ((1 << tb) - len(table))
        rows = [f["indexes"][y * f["w"]:(y + 1) * f["w"]] for y in range(f["h"])]
        if f.get("interlace"):
            order = list(range(0, f["h"], 8)) + list(range(4, f["h"], 8)) + \
                list(range(2, f["h"], 4)) + list(range(1, f["h"], 2))
            rows = [rows[y] for y in order]
        ncolors = len(table or global_table)
        body += lzw([i for r in rows for i in r], max(2, table_bits(ncolors)))
    return head + body + b"\x3b"


def gif_cases(rng):
    def colors(n):
        return [tuple(rng.randrange(256) for _ in range(3)) for _ in range(n)]

    def idx(w, h, n):
        return [rng.randrange(n) for _ in range(w * h)]

    out = []
    g = colors(8)
    out.append(("gif global table", make_gif(9, 6, [dict(w=9, h=6, indexes=idx(9, 6, 8))], g)))
    out.append(("gif transparent index", make_gif(9, 6, [dict(w=9, h=6, indexes=idx(9, 6, 8),
                                                              trans=3)], g)))
    out.append(("gif local table only", make_gif(5, 4, [dict(w=5, h=4, indexes=idx(5, 4, 5),
                                                             table=colors(5))])))
    out.append(("gif interlaced", make_gif(6, 19, [dict(w=6, h=19, indexes=idx(6, 19, 8),
                                                        interlace=True)], g)))
    out.append(("gif two colors", make_gif(4, 3, [dict(w=4, h=3, indexes=idx(4, 3, 2))],
                                           colors(2))))
    big = colors(256)
    out.append(("gif 256 colors", make_gif(20, 20, [dict(w=20, h=20, indexes=idx(20, 20, 256))],
                                           big)))
    out.append(("gif two frames", make_gif(5, 5, [dict(w=5, h=5, indexes=idx(5, 5, 8)),
                                                  dict(w=5, h=5, indexes=idx(5, 5, 8))], g)))
    out.append(("gif frame smaller than the screen", make_gif(
        8, 6, [dict(w=4, h=3, left=2, top=1, indexes=idx(4, 3, 8))], g)))
    out.append(("gif local table and global table", make_gif(
        5, 4, [dict(w=5, h=4, indexes=idx(5, 4, 6), table=colors(6), trans=0)], g)))
    return out


# ---------- BMP ----------
def bmp_cases(rng):
    w, h = 5, 3
    px = [[tuple(rng.randrange(256) for _ in range(3)) for _ in range(w)] for _ in range(h)]
    rows24 = [b"".join(bytes((b, g, r)) for r, g, b in row) for row in px]
    out = [("bmp 24-bit bottom-up", make_bmp(w, h, 24, rows24[::-1])),
           ("bmp 24-bit top-down", make_bmp(w, h, 24, rows24, top_down=True))]
    for bpp in (1, 2, 4, 8):
        n = 1 << bpp if bpp < 8 else 12
        pal = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(n)]
        rows = []
        stride = (w * bpp + 7) // 8
        for _ in range(h):
            bits = "".join(format(rng.randrange(n), "0%db" % bpp) for _ in range(w))
            bits += "0" * (stride * 8 - len(bits))
            rows.append(bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)))
        out.append(("bmp %d-bit palette" % bpp, make_bmp(w, h, bpp, rows, pal)))
    rows32 = [b"".join(bytes((b, g, r, 0)) for r, g, b in row) for row in px]
    out.append(("bmp 32-bit empty alpha", make_bmp(w, h, 32, rows32)))
    rows32a = [b"".join(bytes((b, g, r, rng.choice((0, 127, 128, 255)))) for r, g, b in row)
               for row in px]
    masks = (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    out.append(("bmp 32-bit alpha V4", make_bmp(w, h, 32, rows32a, hsize=108, comp=3, masks=masks)))
    out.append(("bmp 32-bit alpha V3 bitfields", make_bmp(w, h, 32, rows32a, comp=3, masks=masks[:3])))
    rows16 = [b"".join(struct.pack("<H", rng.randrange(1 << 16)) for _ in range(w)) for _ in range(h)]
    out.append(("bmp 16-bit 555", make_bmp(w, h, 16, rows16)))
    out.append(("bmp 16-bit 565", make_bmp(w, h, 16, rows16, comp=3, masks=(0xF800, 0x07E0, 0x001F))))
    # old OS/2 header: 12 bytes, 3-byte palette entries
    pal = [(1, 2, 3), (250, 120, 7)]
    body = b"".join(bytes([0b10100000]) + b"\0\0\0" for _ in range(2))
    head = struct.pack("<IHHHH", 12, 3, 2, 1, 1)
    palb = b"".join(bytes((b, g, r)) for r, g, b in pal)
    off = 14 + 12 + len(palb)
    out.append(("bmp OS/2 header", b"BM" + struct.pack("<IHHI", off + len(body), 0, 0, off) +
                head + palb + body))
    # refused
    out.append(("bmp RLE", make_bmp(3, 2, 8, [b"\0\0\0"] * 2, [(0, 0, 0)], comp=1)))
    out.append(("bmp truncated", make_bmp(w, h, 24, rows24)[:-10]))
    out.append(("bmp palette index out of range", make_bmp(3, 1, 8, [bytes([0, 1, 9])],
                                                           [(0, 0, 0), (9, 9, 9)])))
    return out


def other_cases():
    return [("jpeg", b"\xff\xd8\xff\xe0" + b"\0" * 20), ("unknown", b"hello"), ("empty", b"")]


def main(out):
    rng = random.Random(20261207)
    root = tk.Tk()          # GIFs are read through Tk, as the app does
    root.withdraw()
    cases = png_cases(rng) + gif_cases(rng) + bmp_cases(rng) + other_cases()
    results = []
    for name, data in cases:
        r = {"name": name, "data": base64.b64encode(data).decode("ascii"),
             "kind": pixelart.sniff(data)}
        try:
            img = pixelart.decode(data)
            r["pixels"] = {"width": img.width, "height": img.height,
                           "data": [v for p in img.pixels for v in p]}
        except (ValueError, tk.TclError) as e:
            r["error"] = str(e)
        results.append(r)
    root.destroy()
    # PNGs the app writes (a BMP is kept as PNG): what it encodes must decode the same
    enc = pixelart.PixelImage(3, 2, [(1, 2, 3, 255), (4, 5, 6, 0), (7, 8, 9, 128),
                                     (250, 251, 252, 255), (0, 0, 0, 255), (9, 9, 9, 255)])
    doc = {
        "about": "Known results of the Latchwork desktop app's image reading "
                 "(tools/export_image_reference.py).",
        "source": source_version(),
        "transparentBelow": pixelart.TRANSPARENT_BELOW,
        "cases": results,
        "encoded": {"pixels": {"width": 3, "height": 2, "data": [v for p in enc.pixels for v in p]},
                    "png": base64.b64encode(pixelart.encode_png(enc)).decode("ascii")},
    }
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    errors = sum(1 for r in results if "error" in r)
    print("wrote %s: %d images (%d refused), from %s" % (out, len(results), errors, doc["source"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
