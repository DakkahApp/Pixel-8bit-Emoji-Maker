from __future__ import annotations

import math

import numpy as np
from PIL import Image


_BAYER_4 = (
    np.array(
        [
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ],
        dtype=np.float32,
    )
    / 16.0
    - 0.5
)


def apply_bayer4_dither(
    image: Image.Image,
    strength: float = 0.10,
    low_gradient: float = 6.0,
    high_gradient: float = 64.0,
) -> Image.Image:
    if strength <= 0:
        return image.convert("RGBA")

    rgba = np.array(image.convert("RGBA"), dtype=np.float32)
    alpha = rgba[:, :, 3]
    rgb = rgba[:, :, :3]

    luma = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
    grad_y, grad_x = np.gradient(luma)
    grad_mag = np.hypot(grad_x, grad_y)

    gradient_mask = (grad_mag >= low_gradient) & (grad_mag <= high_gradient)
    active = gradient_mask & (alpha > 0)
    if not np.any(active):
        return image.convert("RGBA")

    h, w = luma.shape
    tiled = np.tile(_BAYER_4, (math.ceil(h / 4), math.ceil(w / 4)))[:h, :w]
    delta = tiled[:, :, np.newaxis] * (255.0 * float(strength))

    rgb_out = np.where(active[:, :, np.newaxis], rgb + delta, rgb)
    rgba[:, :, :3] = np.clip(rgb_out, 0, 255)
    return Image.fromarray(rgba.astype(np.uint8), mode="RGBA")

