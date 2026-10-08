#!/usr/bin/env python3
"""test_calc_lr_interval.py: unit tests for the likelihood-ratio assembly in calc_lr_interval.py.

The notebooks only ever reach three of the eight dispatch cases (point value, finite interval,
competitor refuted), so the remaining five are exercised here. Every case is also checked against
an independent transcription of the paper's Definition 9 over an exhaustive grid of inputs.

Run:  python3 computation/scripts/test_calc_lr_interval.py   (standard library only, no stormpy)
"""
import itertools
import os
import sys
import unittest
from fractions import Fraction as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calc_lr_interval as lr  # noqa: E402


def definition_9(n_min, n_max, d_min, d_max):
    """The paper's Definition 9, transcribed independently of assemble_lr: (LR^min, LR^max) for an
    E-relevant model (Definition 8: n_max > 0 or d_max > 0), with +inf as lr.INF."""
    if d_max > 0:
        lr_min = n_min / d_max
    else:
        lr_min = lr.INF
    if d_min > 0:
        lr_max = n_max / d_min
    elif n_max > 0:
        lr_max = lr.INF
    else:
        lr_max = F(0)
    return lr_min, lr_max


class Cases(unittest.TestCase):
    def check(self, args, case, floor, ceiling, point=None, se=None):
        r = lr.assemble_lr(*map(F, args))
        self.assertEqual(r.case, case)
        self.assertEqual(r.floor, floor)
        self.assertEqual(r.ceiling, ceiling)
        self.assertEqual(r.point, point)
        self.assertEqual(r.boolean_se_for, se)

    def test_model_flawed(self):
        self.check((0, 0, 0, 0), "model_flawed", None, None)

    def test_sigma2_refuted_inf(self):
        self.check((F(1, 2), 1, 0, 0), "sigma2_refuted_inf", lr.INF, lr.INF, lr.INF, "sigma1")

    def test_sigma1_refuted_zero(self):
        self.check((0, 0, F(1, 2), 1), "sigma1_refuted_zero", F(0), F(0), F(0), "sigma2")

    def test_uninformative(self):
        self.check((0, F(1, 2), 0, F(1, 4)), "uninformative", F(0), lr.INF)

    def test_half_open_ceiling_inf(self):
        self.check((F(1, 2), 1, 0, F(1, 4)), "half_open_ceiling_inf", F(2), lr.INF)

    def test_half_open_floor_zero(self):
        self.check((0, F(1, 2), F(1, 4), 1), "half_open_floor_zero", F(0), F(2))

    def test_finite_interval(self):
        # Example 1 of the paper: eps = 1/1000, phi = 1/2 gives [999/2, 1998].
        eps, phi = F(1, 1000), F(1, 2)
        self.check(((1 - eps) * (1 - phi), 1 - eps, eps * (1 - phi), eps),
                   "finite_interval", F(999, 2), F(1998))

    def test_point_value(self):
        self.check((F(999, 1000), F(999, 1000), F(1, 1000), F(1, 1000)),
                   "point_value", F(999), F(999), F(999))

    def test_every_case_reached(self):
        reached = set()
        grid = (F(0), F(1, 3), F(1, 2), F(1))
        for n_min, n_max, d_min, d_max in itertools.product(grid, repeat=4):
            if n_min <= n_max and d_min <= d_max:
                reached.add(lr.assemble_lr(n_min, n_max, d_min, d_max).case)
        self.assertEqual(reached, set(lr.CASES))


class AgainstDefinition9(unittest.TestCase):
    def test_grid(self):
        grid = (F(0), F(1, 7), F(1, 3), F(1, 2), F(2, 3), F(1))
        n = 0
        for n_min, n_max, d_min, d_max in itertools.product(grid, repeat=4):
            if n_min > n_max or d_min > d_max:
                continue
            r = lr.assemble_lr(n_min, n_max, d_min, d_max)
            if n_max == 0 and d_max == 0:
                self.assertEqual(r.case, "model_flawed")
                continue
            self.assertEqual((r.floor, r.ceiling), definition_9(n_min, n_max, d_min, d_max),
                             (n_min, n_max, d_min, d_max))
            n += 1
        self.assertGreater(n, 0)


class Validation(unittest.TestCase):
    def test_rejects_float(self):
        with self.assertRaises(ValueError):
            lr.assemble_lr(0.5, F(1), F(1), F(1))

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            lr.assemble_lr(F(0), F(3, 2), F(0), F(1))

    def test_rejects_min_above_max(self):
        with self.assertRaises(ValueError):
            lr.assemble_lr(F(1), F(1, 2), F(0), F(1))
        with self.assertRaises(ValueError):
            lr.assemble_lr(F(0), F(1), F(1), F(1, 2))


class Bands(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(lr.enfsi_band(F(999)), "moderately strong support")
        self.assertEqual(lr.enfsi_band(F(1000)), "strong support")
        self.assertEqual(lr.enfsi_band(F(3, 2)), "no support")
        self.assertEqual(lr.enfsi_band(F(1, 1000)),
                         "strong support (for the competing proposition)")
        self.assertIsNone(lr.enfsi_band(lr.INF))
        self.assertIsNone(lr.enfsi_band(F(0)))


if __name__ == "__main__":
    unittest.main(verbosity=1)
