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

    def test_portals_are_those_always_there(self):
        rows = ["INSERT INTO `gameobject` VALUES\n",
                "(1,183325,530,3703,3703,1,1,-1792.78,5406.54,-12.4,0,0,0,0,0,180,255,1,'',0,NULL),\n",
                "(2, 193772, 571, 0, 0, 1, 1, 5686.8, 773.1, 647.7, 0),\n", "(3,193772,571,0,0,1,1,5923.9,570.5,661,0),\n",
                "(4,193425,1,1637,1637,1,1,1932.9,-4145.6,40.5,0),\n",
                "(5,187056,530,0,0,1,1,-1839.8,5500.6,-12,0),\n", "(6,187335,530,4080,4086,1,1,12807.2,-6911.9,41,0),\n",
                "(7,184503,0,0,0,1,1,1805.8,348.8,70,0),\n", "(8,184502,530,3487,3487,1,1,10032.4,-7000.2,61,0),\n"]
        found = folk.portals(rows, lambda game_map, north, west: (north, west))
        self.assertEqual(folk.portals(["(9,195142,1,0,0,1,1,188.64,397.1,111,0),\n"], lambda m, x, y: (x, y))[2][6:], folk.MOUTH)
        self.assertEqual([p[3] for p in found[:2]], ["Hellfire", "BlastedLands"])
        self.assertEqual(found[0][:2] + found[1][:2], found[1][4:] + found[0][4:])           # (each comes out at the other)
        self.assertEqual(found[2:5], [(-1792.78, 5406.54, "A", "Stormwind"), (5686.8, 773.1, "A", "LakeWintergrasp"), (5923.9, 570.5, "H", "LakeWintergrasp")])
        self.assertEqual(found[5:], [(-1839.8, 5500.6, "AH", "Sunwell", 12807.2, -6911.9), (1805.8, 348.8, "H", "SilvermoonCity", 10032.4, -7000.2),
                                     (10032.4, -7000.2, "H", "Undercity", 1805.8, 348.8)])


if __name__ == "__main__":
    unittest.main()
