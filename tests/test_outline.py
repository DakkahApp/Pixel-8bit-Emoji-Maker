from __future__ import annotations

import numpy as np
from PIL import Image

from emoji8bit.outline import reinforce_outline


def test_outline_reinforcement_increases_opaque_edge_pixels() -> None:
    rgba = np.zeros((32, 32, 4), dtype=np.uint8)
    rgba[8:24, 16, :] = np.array([255, 255, 255, 255], dtype=np.uint8)
    image = Image.fromarray(rgba, mode="RGBA")

    before = int(np.sum(np.array(image)[:, :, 3] > 0))
    out = reinforce_outline(image, color="#000000", dilate_px=1)
    out_arr = np.array(out, dtype=np.uint8)
    after = int(np.sum(out_arr[:, :, 3] > 0))

    assert after > before

