from __future__ import annotations

import numpy as np
from PIL import Image

from emoji8bit.cleanup import cleanup_color_islands


def test_cleanup_removes_small_color_island() -> None:
    rgba = np.zeros((6, 6, 4), dtype=np.uint8)
    rgba[:, :, :] = np.array([240, 194, 74, 255], dtype=np.uint8)
    rgba[2, 2, :] = np.array([50, 150, 230, 255], dtype=np.uint8)
    image = Image.fromarray(rgba, mode="RGBA")

    out, stats = cleanup_color_islands(
        image=image,
        max_island_px=2,
        dominance_ratio=0.8,
        protect_dark_details=True,
        dark_luma_threshold=48,
    )
    out_arr = np.array(out, dtype=np.uint8)

    assert tuple(int(v) for v in out_arr[2, 2, :3]) == (240, 194, 74)
    assert stats["islands_recolored"] == 1
    assert stats["pixels_recolored"] == 1


def test_cleanup_preserves_dark_small_detail_when_enabled() -> None:
    rgba = np.zeros((6, 6, 4), dtype=np.uint8)
    rgba[:, :, :] = np.array([240, 194, 74, 255], dtype=np.uint8)
    rgba[2, 2, :] = np.array([0, 0, 0, 255], dtype=np.uint8)
    image = Image.fromarray(rgba, mode="RGBA")

    out, stats = cleanup_color_islands(
        image=image,
        max_island_px=2,
        dominance_ratio=0.8,
        protect_dark_details=True,
        dark_luma_threshold=48,
    )
    out_arr = np.array(out, dtype=np.uint8)

    assert tuple(int(v) for v in out_arr[2, 2, :3]) == (0, 0, 0)
    assert stats["islands_recolored"] == 0
    assert stats["pixels_recolored"] == 0

