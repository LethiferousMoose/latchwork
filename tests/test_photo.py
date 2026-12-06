import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from latchwork import photo  # noqa: E402
from latchwork.colormath import match_order, rgb_to_lab  # noqa: E402
from latchwork.palette import Yarn  # noqa: E402

RED, GREEN, BLUE, WHITE = (200, 30, 30), (30, 160, 60), (40, 60, 200), (245, 245, 240)


def yarns(*rgbs):
    return [Yarn("Y%d" % i, rgb) for i, rgb in enumerate(rgbs)]


def picture(rows):
    """(w, h, pixels) from rows of rgb tuples."""
    return len(rows[0]), len(rows), [p for row in rows for p in row]


class ShrinkTest(unittest.TestCase):
    def test_size_and_shape(self):
        self.assertEqual(photo.rug_height(400, 300, 80), 60)
        w, h, cells = photo.shrink(*picture([[RED] * 8] * 6), 4)
        self.assertEqual((w, h, len(cells)), (4, 3, 12))

    def test_never_enlarges(self):
        w, h, _ = photo.shrink(*picture([[RED] * 3] * 2), 50)
        self.assertEqual((w, h), (3, 2))

    def test_averages_in_linear_light(self):
        # black and white side by side: the average of the light, not of the numbers (128)
        w, h, cells = photo.shrink(*picture([[(0, 0, 0), (255, 255, 255)]]), 1)
        self.assertAlmostEqual(cells[0][0], rgb_to_lab(188, 188, 188)[0], delta=0.5)


class PickTest(unittest.TestCase):
    def test_picks_the_colors_that_are_there(self):
        bank = yarns(WHITE, RED, GREEN, BLUE, (120, 120, 120))
        w, h, cells = photo.shrink(*picture([[RED, RED, BLUE, WHITE]] * 4), 4)
        self.assertEqual(sorted(photo.pick_yarns(cells, bank, 3)), [0, 1, 3])

    def test_most_used_first_and_at_most(self):
        bank = yarns(WHITE, RED, BLUE)
        w, h, cells = photo.shrink(*picture([[RED, RED, RED, BLUE]] * 2), 4)
        self.assertEqual(photo.pick_yarns(cells, bank, 1), [1])
        self.assertEqual(len(photo.pick_yarns(cells, bank, 10)), 3)

    def test_left_out_yarn_never_used(self):
        # excluding a yarn is giving pick_yarns the bank without it: the next best takes over
        bank = yarns(RED, (190, 40, 40), BLUE)
        w, h, cells = photo.shrink(*picture([[RED, BLUE]]), 2)
        picks = photo.pick_yarns(cells, bank[1:], 2)
        self.assertEqual(sorted(bank[1:][i].sku for i in picks), ["Y1", "Y2"])


class FillTest(unittest.TestCase):
    def setUp(self):
        rnd = random.Random(7)
        self.rows = [[tuple(rnd.randrange(256) for _ in range(3)) for _ in range(12)]
                     for _ in range(9)]
        self.bank = yarns(WHITE, RED, GREEN, BLUE, (0, 0, 0), (128, 128, 128))
        self.labs = [y.lab for y in self.bank]
        self.w, self.h, self.cells = photo.shrink(*picture(self.rows), 12)

    def test_plain_is_the_yarn_matching(self):
        knots = photo.fill(self.w, self.h, self.cells, self.labs)
        for c, k in zip(self.cells, knots):
            self.assertEqual(k, match_order(c, self.labs)[0])

    def test_strength_zero_is_no_dither(self):
        plain = photo.fill(self.w, self.h, self.cells, self.labs)
        for method in (photo.FLOYD, photo.RIEMERSMA):
            self.assertEqual(photo.fill(self.w, self.h, self.cells, self.labs, method, 0), plain)

    def test_flat_color_never_speckles(self):
        # a yarn's own color: nothing is left over to pass on
        w, h, cells = photo.shrink(*picture([[RED] * 10] * 7), 10)
        for method in photo.DITHERS:
            self.assertEqual(set(photo.fill(w, h, cells, self.labs, method)), {1})

    def test_dither_mixes_between_yarns(self):
        # a gray halfway between black and white comes out as both, about half each
        mid = [(118, 118, 118)]
        w, h, cells = photo.shrink(*picture([mid * 16] * 16), 16)
        labs = [rgb_to_lab(0, 0, 0), rgb_to_lab(255, 255, 255)]
        for method in (photo.FLOYD, photo.RIEMERSMA):
            knots = photo.fill(w, h, cells, labs, method)
            self.assertTrue(0.3 < sum(knots) / len(knots) < 0.7, method)
        self.assertEqual(len(set(photo.fill(w, h, cells, labs))), 1)

    def test_hilbert_visits_every_knot_once(self):
        for w, h in ((1, 1), (5, 3), (12, 9), (16, 16)):
            seen = list(photo.hilbert(w, h))
            self.assertEqual(sorted(seen), [(x, y) for x in range(w) for y in range(h)])

    def test_to_image(self):
        img = photo.to_image(2, 1, [1, 0], [(1, 2, 3), (4, 5, 6)])
        self.assertEqual(img.pixels, [(4, 5, 6, 255), (1, 2, 3, 255)])


if __name__ == "__main__":
    unittest.main()
