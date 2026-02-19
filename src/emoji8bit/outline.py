from __future__ import annotations

from typing import Iterable

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion


def parse_hex_color(color: str) -> tuple[int, int, int]:
    cleaned = color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Outline color must be 6-digit hex, got {color!r}")
    return tuple(int(cleaned[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def reinforce_outline(
    image: Image.Image,
    color: str | Iterable[int] = "#222222",
    dilate_px: int = 2,
    alpha_threshold: int = 1,
) -> Image.Image:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3] > alpha_threshold
    if not np.any(alpha):
        return image.convert("RGBA")

    iterations = max(1, int(dilate_px))
    expanded = binary_dilation(alpha, iterations=iterations)
    inner = binary_erosion(alpha, iterations=1, border_value=0)
    edge_inside = alpha & ~inner
    edge_outside = expanded & ~alpha
    edge_mask = edge_inside | edge_outside

    if isinstance(color, str):
        rgb = np.array(parse_hex_color(color), dtype=np.uint8)
    else:
        rgb = np.array(list(color), dtype=np.uint8)
    rgba[edge_mask, :3] = rgb
    rgba[edge_mask, 3] = 255
    return Image.fromarray(rgba, mode="RGBA")

