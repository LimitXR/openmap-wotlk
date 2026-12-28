import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import mend  # noqa: E402

K = 8


class Mend(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.paper = 0.5 + rng.normal(size=(40 * K, 60 * K, 1)).astype(np.float32) * 0.03 + np.zeros(3, np.float32)

    def test_two_papers_run_into_each_other_where_they_met_in_a_line(self):
        cut = self.paper.copy()
        cut[20 * K:] -= (0.12, 0.1, 0.05)
        got = mend.join(cut, (10, 50, 20), 0, 0, K)

        def step(a):
            return np.abs(a[19 * K:20 * K, 25 * K:35 * K].mean((0, 1)) - a[20 * K:21 * K, 25 * K:35 * K].mean((0, 1))).max()
        self.assertGreater(step(cut), 0.1)
        self.assertLess(step(got), 0.02)
        far = np.r_[0:5 * K, 35 * K:40 * K]
        np.testing.assert_allclose(got[far], cut[far], atol=1e-3)
        self.assertGreater(got[15 * K:25 * K].std(), 0.02)                      # (still paper, not a blur)
        np.testing.assert_allclose(mend.join(got, (10, 50, 20), 0, 0, K), got, atol=0.03)      # (twice does no more)

    def test_a_cut_off_name_goes_and_the_paper_stays(self):
        inked = self.paper.copy()
        inked[18 * K:20 * K, 20 * K:30 * K:4] = 0.1
        got = mend.clean(inked, (19, 17, 31, 21, 6), 0, 0, K)
        self.assertGreater(got[18 * K:20 * K, 20 * K:30 * K].min(), 0.3)
        np.testing.assert_array_equal(got[:12 * K], inked[:12 * K])

    def test_a_name_is_put_back_whole_in_the_tones_there(self):
        k = 16
        here = np.full((12 * k, 24 * k, 3), 0.4, np.float32)
        theirs = np.full_like(here, 0.7)
        theirs[5 * k:6 * k, ::k] = 0.3                    # (its letters' strokes)
        got = mend.graft(here, theirs, (4, 3, 20, 9), 0, 0, k)
        self.assertLess(got[5 * k + 8, 10 * k].mean(), 0.2)
        self.assertAlmostEqual(float(got[3 * k + 14, 10 * k + 8].mean()), 0.4, delta=0.03)
        self.assertTrue((got[:, :3 * k] == here[:, :3 * k]).all())


if __name__ == "__main__":
    unittest.main()
