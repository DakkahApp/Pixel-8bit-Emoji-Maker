from __future__ import annotations

import numpy as np
from PIL import Image

from emoji8bit.quantize import quantize_rgba_to_palette


def test_palette_mapping_stays_in_palette() -> None:
    palette = np.array(
        [
            [0, 0, 0],
            [255, 255, 255],
            [255, 0, 0],
            [0, 255, 0],
        ],
        dtype=np.uint8,
    )
    rgba = np.array(
        [
            [[10, 20, 30, 255], [250, 10, 20, 255]],
            [[3, 250, 7, 255], [200, 200, 200, 255]],
        ],
        dtype=np.uint8,
    )
    image = Image.fromarray(rgba, mode="RGBA")

    out = quantize_rgba_to_palette(image, palette_rgb=palette, color_space="rgb")
    out_arr = np.array(out, dtype=np.uint8)
    colors = np.unique(out_arr[:, :, :3].reshape(-1, 3), axis=0)
    palette_set = {tuple(int(v) for v in row) for row in palette}
    assert all(tuple(int(v) for v in row) in palette_set for row in colors)

