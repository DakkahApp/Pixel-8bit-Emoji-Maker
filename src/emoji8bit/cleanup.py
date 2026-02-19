from __future__ import annotations

from typing import TypedDict

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, label


_STRUCTURE_8 = np.ones((3, 3), dtype=np.uint8)


class CleanupStats(TypedDict):
    islands_recolored: int
    pixels_recolored: int


def _luma(rgb: np.ndarray) -> float:
    return float(rgb[0] * 0.299 + rgb[1] * 0.587 + rgb[2] * 0.114)


def cleanup_color_islands(
    image: Image.Image,
    max_island_px: int,
    dominance_ratio: float,
    protect_dark_details: bool,
    dark_luma_threshold: int,
) -> tuple[Image.Image, CleanupStats]:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    rgb = rgba[:, :, :3]
    opaque = rgba[:, :, 3] > 0

    if not np.any(opaque):
        return image.convert("RGBA"), CleanupStats(islands_recolored=0, pixels_recolored=0)

    islands_recolored = 0
    pixels_recolored = 0
    unique_colors = np.unique(rgb[opaque], axis=0)

    for color in unique_colors:
        color_mask = opaque & np.all(rgb == color, axis=2)
        labeled, count = label(color_mask, structure=_STRUCTURE_8)
        if count == 0:
            continue

        for component_id in range(1, int(count) + 1):
            component_mask = labeled == component_id
            size = int(np.sum(component_mask))
            if size == 0 or size > max_island_px:
                continue
            if protect_dark_details and _luma(color.astype(np.float32)) < dark_luma_threshold:
                continue

            neighbor_mask = (
                binary_dilation(component_mask, structure=_STRUCTURE_8) & opaque & ~component_mask
            )
            if not np.any(neighbor_mask):
                continue

            neighbors = rgb[neighbor_mask]
            neighbor_colors, counts = np.unique(neighbors, axis=0, return_counts=True)
            dominant_idx = int(np.argmax(counts))
            dominant_color = neighbor_colors[dominant_idx]
            ratio = float(counts[dominant_idx] / np.sum(counts))

            if ratio < dominance_ratio:
                continue
            if np.array_equal(dominant_color, color):
                continue

            rgb[component_mask] = dominant_color
            islands_recolored += 1
            pixels_recolored += size

    rgba[:, :, :3] = rgb
    return (
        Image.fromarray(rgba, mode="RGBA"),
        CleanupStats(islands_recolored=islands_recolored, pixels_recolored=pixels_recolored),
    )


def count_tiny_color_islands(image: Image.Image, max_island_px: int = 2) -> int:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    rgb = rgba[:, :, :3]
    opaque = rgba[:, :, 3] > 0
    if not np.any(opaque):
        return 0

    count = 0
    for color in np.unique(rgb[opaque], axis=0):
        color_mask = opaque & np.all(rgb == color, axis=2)
        labeled, components = label(color_mask, structure=_STRUCTURE_8)
        if components == 0:
            continue

        sizes = np.bincount(labeled.ravel())[1:]
        count += int(np.sum(sizes <= max_island_px))
    return count

