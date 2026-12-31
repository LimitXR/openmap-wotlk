"""Who's who among the game's people, and where they're put."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import folk  # noqa: E402


class Folk(unittest.TestCase):
    def test_what_someone_is(self):
        for want, (name, sub, bits, rank) in {
                ("vendor", "innkeeper"): ("Farley", "Innkeeper", 128 + 65536, 0),
                ("rare",): ("Mother Fang", "", 0, 4),
                ("class Mage",): ("Zaldimar", "Mage Trainer", 16, 0),
                ("pet",): ("Claude Erksine", "Pet Trainer", 16, 0),
                ("tailoring",): ("Eldrin", "Tailoring Trainer", 16, 0),
                ("other",): ("Woo Ping", "Weapon Master", 16, 0)}.items():
            self.assertEqual(tuple(folk.kinds(1, name, sub, bits, rank, set(), {})), want)
        self.assertEqual(folk.kinds(5, "Argus", "Expert", 16, 0, {5}, {5: "blacksmithing"}), ["ammo", "blacksmithing"])

    def test_the_makers_own_are_left_out(self):
        for name in ("[DND] TAR Pedestal - Gems", "Weapons Vendor"):
            self.assertEqual(folk.kinds(1, name, "", 4096, 0, set(), {}), [])

    def test_one_who_walks_about_is_at_one_place(self):
        rects = {1429: (100, 200, 200, 300)}
        walk = {12: {i: {1: 10.0 * i, 2: 50.0} for i in range(1, 8)}, 999: {1: {1: 1, 2: 1}}}
        self.assertEqual(folk.spots(walk, {12: 1429}, rects), [(140, 250)])
        self.assertEqual(len(folk.spots({12: {i: walk[12][i] for i in (1, 2)}}, {12: 1429}, rects)), 2)


if __name__ == "__main__":
    unittest.main()
