"""The round marks of the player's own quests: wotlk/OpenMap/Media/Marks/Quest*.blp, and the edge of their areas.

    python tools/wotlk/quests.py <Questie-335's folder> <client folder>

They're Questie's (its Icons/poi_*.blp), as they are but for the smaller sizes they lack: drawn at half their size without
them, they'd be ragged. The edge is the game's own (UI-QuestBlob-Outside), which fades outwards from its first row; here
it has clear px all round, for a line of it to be laid at any slant.
"""
import io
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bake  # noqa: E402
import client as wow  # noqa: E402

MARKS = os.path.join(HERE, "..", "..", "wotlk", "OpenMap", "Media", "Marks")
NAMES = {"Quest": "poi_incomplete", "QuestLit": "poi_incomplete_focused", "QuestDone": "poi_complete", "QuestDoneLit": "poi_complete_focused"}


WIDE, HIGH = 64, 32
FROM, CORE, FADE = 5, 8, 13                                 # rows: clear, then solid under the ends of the area's strips, then fading


def rim(edge):
    """the edge's picture: (h, w, 4) of the game's, whose rows go outwards"""
    column = edge[:, edge.shape[1] // 2].astype(float)
    row = np.arange(HIGH) + 0.5
    alpha = np.interp((row - FROM - CORE) / FADE * len(column) * 0.6, np.arange(len(column)) + 0.5, column[:, 3] / column[0, 3])
    alpha *= np.clip(row - FROM + 0.5, 0, 1)
    out = np.empty((HIGH, WIDE, 4))
    out[..., :3] = column[0, :3]
    out[..., 3] = 255 * alpha[:, None]
    out[:, [0, -1], 3] = out[[0, -1], :, 3] = 0
    return out.round().astype(np.uint8)


def main(questie, folder):
    for name, theirs in NAMES.items():
        with Image.open(os.path.join(questie, "Icons", theirs + ".blp")) as picture:
            bake.blp.write(os.path.join(MARKS, name + ".blp"), np.asarray(picture.convert("RGBA")))
    with wow.Client(folder) as client:
        edge = np.asarray(Image.open(io.BytesIO(client.read("Interface\\WorldMap\\UI-QuestBlob-Outside.blp"))).convert("RGBA"))
    bake.blp.write(os.path.join(MARKS, "QuestRim.blp"), rim(edge))
    print("%d marks and an edge" % len(NAMES))


if __name__ == "__main__":
    main(*sys.argv[1:])
