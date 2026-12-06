"""Photos to yarn pictures: shrink a photo to the rug's size, pick the yarns that cover it best,
and fill in the knots, plainly or dithered. No Tk (the dialog loads the photo).

Everything is measured with the yarn matching (colormath.match_order): L* first, the color
weight letting a/b count too. A knot is the average of the photo pixels it covers, averaged in
linear light; dithering carries what a knot's yarn got wrong, in L*a*b*, to the knots not yet
filled. See DESIGN.md ("New project from a photo").
"""
import math

from .colormath import _DECODE, DEFAULT_COLOR_WEIGHT, rgb_to_lab, srgb_encode
from .pixelart import PixelImage

NONE, FLOYD, RIEMERSMA = "none", "floyd", "riemersma"
DITHERS = (NONE, FLOYD, RIEMERSMA)
GROUP_STEP = 3        # L*a*b* units: the picture's colors are merged on this grid to pick yarns
MAX_GROUPS = 600      # ... widened until there are at most this many
SWAP_ROUNDS = 4       # rounds of improving the picked yarns by swapping (it settles in 1-2)
CANDIDATES = 3        # a yarn is considered if it's among this many nearest to a picture color
RIEMERSMA_QUEUE = 16  # knots that remember their error along the curve
RIEMERSMA_RATIO = 1 / 16   # weight of the oldest remembered error against the newest


def distance(lab, yarn_lab, weight=DEFAULT_COLOR_WEIGHT):
    """The yarn matching's distance (colormath.match_order): dL^2 + (weight * d_ab)^2."""
    return ((yarn_lab[0] - lab[0]) ** 2 +
            weight * weight * ((yarn_lab[1] - lab[1]) ** 2 + (yarn_lab[2] - lab[2]) ** 2))


def rug_height(width, height, holes_wide):
    """Holes high for a photo shrunk to holes_wide, keeping its shape."""
    return max(1, round(height * holes_wide / width))


def shrink(width, height, pixels, holes_wide):
    """(w, h, cells): the photo (row-major (r, g, b) 0..255) shrunk to holes_wide knots across,
    each knot the L*a*b* of the average of the pixels it covers, averaged in linear light."""
    w = max(1, min(holes_wide, width))
    h = max(1, min(rug_height(width, height, w), height))
    dec = _DECODE
    cells = []
    for cy in range(h):
        y0 = cy * height // h
        y1 = max(y0 + 1, (cy + 1) * height // h)
        for cx in range(w):
            x0 = cx * width // w
            x1 = max(x0 + 1, (cx + 1) * width // w)
            sr = sg = sb = 0.0
            for y in range(y0, y1):
                for r, g, b in pixels[y * width + x0:y * width + x1]:
                    sr += dec[r]
                    sg += dec[g]
                    sb += dec[b]
            n = (y1 - y0) * (x1 - x0)
            cells.append(rgb_to_lab(srgb_encode(sr / n), srgb_encode(sg / n),
                                    srgb_encode(sb / n)))
    return w, h, cells


def _groups(cells):
    """(counts, labs): the picture's colors merged on an L*a*b* grid, each group at the mean of
    its knots. A photo's grain makes nearly every knot a different color, so the grid widens
    until there are at most MAX_GROUPS (picking takes time in proportion to them); yarns are
    further apart than that, so it doesn't change which win."""
    step = GROUP_STEP
    while True:
        groups = {}
        for c in cells:
            k = (round(c[0] / step), round(c[1] / step), round(c[2] / step))
            g = groups.get(k)
            if g:
                g[0] += 1
                g[1] += c[0]
                g[2] += c[1]
                g[3] += c[2]
            else:
                groups[k] = [1, c[0], c[1], c[2]]
        if len(groups) <= MAX_GROUPS:
            break
        step *= 1.5
    vals = list(groups.values())
    return [g[0] for g in vals], [(g[1] / g[0], g[2] / g[0], g[3] / g[0]) for g in vals]


def pick_yarns(cells, yarns, most, weight=DEFAULT_COLOR_WEIGHT):
    """Up to `most` of `yarns` that cover the picture best: the lowest total distance from
    every knot to its nearest chosen yarn. Chosen one at a time (the yarn that lowers the total
    most), then improved by swaps. Returns indexes into `yarns`."""
    if not yarns or most < 1:
        return []
    counts, labs = _groups(cells)
    every = [[distance(c, y.lab, weight) for c in labs] for y in yarns]   # yarn x color
    # Only yarns among the CANDIDATES nearest to some color of the picture can be worth
    # picking; the rest (most of a big palette) are skipped, which makes this several times
    # faster.
    near = set()
    for i in range(len(labs)):
        near.update(sorted(range(len(yarns)), key=lambda j: every[j][i])[:CANDIDATES])
    keep = sorted(near)
    cols = [every[j] for j in keep]
    chosen = _pick(counts, cols, min(most, len(keep)))
    return [keep[j] for j in chosen]


def _pick(counts, cols, most):
    """pick_yarns on a distance table: cols[yarn][color], counts[color]."""
    n_colors = len(counts)

    def cost(j, best):       # the total if yarn j joined a set whose nearest distances are best
        return sum(n * (d if d < b else b) for n, d, b in zip(counts, cols[j], best))

    best = [math.inf] * n_colors
    chosen, left = [], list(range(len(cols)))
    for _ in range(most):
        j = min(left, key=lambda j: (cost(j, best), j))     # ties: the earlier yarn
        chosen.append(j)
        left.remove(j)
        best = [d if d < b else b for d, b in zip(cols[j], best)]
    # One at a time can settle on a compromise early (a middle gray between red and blue)
    # that later makes the real colors look not worth adding. So: swap a chosen yarn for an
    # unused one while that lowers the total.
    for _ in range(SWAP_ROUNDS):
        swapped = False
        for pos in range(len(chosen)):
            others = chosen[:pos] + chosen[pos + 1:]
            without = [min((cols[k][i] for k in others), default=math.inf)
                       for i in range(n_colors)]
            now = cost(chosen[pos], without)
            j = min(left, key=lambda j: (cost(j, without), j), default=None)
            if j is not None and cost(j, without) < now * (1 - 1e-9):
                left[left.index(j)] = chosen[pos]
                chosen[pos] = j
                swapped = True
        if not swapped:
            break
    return chosen


def _nearest(lab, labs, w2):
    L, a, b = lab
    best_i, best_d = 0, None
    for i, (yl, ya, yb) in enumerate(labs):
        d = (yl - L) ** 2 + w2 * ((ya - a) ** 2 + (yb - b) ** 2)
        if best_d is None or d < best_d:
            best_i, best_d = i, d
    return best_i


def _plain(w, h, cells, labs, w2, strength):
    return [_nearest(c, labs, w2) for c in cells]


# Floyd-Steinberg: right, below-behind, below, below-ahead (in sixteenths)
_FS = ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1))


def _floyd(w, h, cells, labs, w2, strength):
    """Row by row, alternating direction (fewer diagonal streaks than always left to right)."""
    buf = [list(c) for c in cells]
    out = [0] * len(cells)
    for y in range(h):
        step = -1 if y % 2 else 1
        for x in (range(w - 1, -1, -1) if step < 0 else range(w)):
            i = y * w + x
            c = buf[i]
            k = _nearest(c, labs, w2)
            out[i] = k
            yl = labs[k]
            e0, e1, e2 = ((c[0] - yl[0]) * strength, (c[1] - yl[1]) * strength,
                          (c[2] - yl[2]) * strength)
            for dx, dy, f in _FS:
                nx, ny = x + dx * step, y + dy
                if 0 <= nx < w and ny < h:
                    t = buf[ny * w + nx]
                    t[0] += e0 * f / 16
                    t[1] += e1 * f / 16
                    t[2] += e2 * f / 16
    return out


def hilbert(w, h):
    """(x, y) of every knot of a w x h picture, in the order of a Hilbert curve over the
    smallest power-of-two square that holds it (the rest of the square is skipped)."""
    n = 1
    while n < max(w, h):
        n *= 2
    for d in range(n * n):
        x = y = 0
        t, s = d, 1
        while s < n:
            rx = 1 & (t // 2)
            ry = 1 & (t ^ rx)
            if not ry:
                if rx:
                    x, y = s - 1 - x, s - 1 - y
                x, y = y, x
            x += s * rx
            y += s * ry
            t //= 4
            s *= 2
        if x < w and y < h:
            yield x, y


def _riemersma(w, h, cells, labs, w2, strength):
    """Along a Hilbert curve; each knot gets a share of the last RIEMERSMA_QUEUE knots' errors,
    the newest weighing most. The error kept is the knot's own (photo minus yarn), not what
    it was handed, so nothing builds up along the curve."""
    q = RIEMERSMA_QUEUE
    weights = [RIEMERSMA_RATIO ** ((q - 1 - i) / (q - 1)) for i in range(q)]   # oldest first
    total = sum(weights)
    errs = [(0.0, 0.0, 0.0)] * q
    out = [0] * len(cells)
    for x, y in hilbert(w, h):
        i = y * w + x
        c = cells[i]
        carry = [sum(e[t] * wt for e, wt in zip(errs, weights)) / total * strength
                 for t in range(3)]
        k = _nearest((c[0] + carry[0], c[1] + carry[1], c[2] + carry[2]), labs, w2)
        out[i] = k
        yl = labs[k]
        errs = errs[1:] + [(c[0] - yl[0], c[1] - yl[1], c[2] - yl[2])]
    return out


_METHODS = {NONE: _plain, FLOYD: _floyd, RIEMERSMA: _riemersma}


def fill(w, h, cells, labs, dither=NONE, strength=1.0, weight=DEFAULT_COLOR_WEIGHT):
    """The index into `labs` of each knot. strength 0..1: how much of each knot's error is
    passed on (0 = no dither, whatever the method)."""
    if dither not in _METHODS:
        raise ValueError("unknown dither %r" % dither)
    if not labs:
        raise ValueError("no yarns to fill with")
    method = _METHODS[dither] if strength > 0 else _plain
    return method(w, h, cells, labs, weight * weight, strength)


def to_image(w, h, knots, rgbs):
    """PixelImage, one pixel per knot, in the yarns' colors (rgbs[k] for knot value k)."""
    return PixelImage(w, h, [tuple(rgbs[k]) + (255,) for k in knots])
