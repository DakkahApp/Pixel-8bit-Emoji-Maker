from __future__ import annotations

import numpy as np
from PIL import Image

from emoji8bit.dither import apply_bayer4_dither


def test_dither_does_not_change_transparent_pixels() -> None:
    rgba = np.zeros((8, 8, 4), dtype=np.uint8)
    for x in range(8):
        rgba[:, x, :3] = x * 30
    rgba[:, :, 3] = 255
    rgba[0, 0] = np.array([10, 20, 30, 0], dtype=np.uint8)

    original = rgba.copy()
    out = apply_bayer4_dither(Image.fromarray(rgba, mode="RGBA"), strength=0.15)
    out_arr = np.array(out, dtype=np.uint8)

    assert np.array_equal(out_arr[0, 0], original[0, 0])

