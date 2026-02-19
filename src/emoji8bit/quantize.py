from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    cleaned = value.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {value!r}")
    return tuple(int(cleaned[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_to_hex(rgb: np.ndarray | tuple[int, int, int]) -> str:
    r, g, b = [int(v) for v in rgb]
    return f"#{r:02X}{g:02X}{b:02X}"


def load_palette(palette_path: Path) -> np.ndarray:
    with palette_path.open("r", encoding="utf-8") as handle:
        data: Any = json.load(handle)

    if isinstance(data, dict):
        colors = data.get("colors", [])
    elif isinstance(data, list):
        colors = data
    else:
        raise ValueError("Palette JSON must be either a list or {colors:[...]}.")

    if not colors:
        raise ValueError(f"Palette is empty: {palette_path}")
    rgb = np.array([hex_to_rgb(color) for color in colors], dtype=np.uint8)
    return rgb


def _srgb_to_linear(srgb: np.ndarray) -> np.ndarray:
    return np.where(
        srgb <= 0.04045,
        srgb / 12.92,
        ((srgb + 0.055) / 1.055) ** 2.4,
    )


def rgb_to_lab(rgb_uint8: np.ndarray) -> np.ndarray:
    rgb = rgb_uint8.astype(np.float32) / 255.0
    linear = _srgb_to_linear(rgb)

    x = linear[..., 0] * 0.4124564 + linear[..., 1] * 0.3575761 + linear[..., 2] * 0.1804375
    y = linear[..., 0] * 0.2126729 + linear[..., 1] * 0.7151522 + linear[..., 2] * 0.0721750
    z = linear[..., 0] * 0.0193339 + linear[..., 1] * 0.1191920 + linear[..., 2] * 0.9503041

    x /= 0.95047
    z /= 1.08883

    epsilon = 0.008856
    kappa = 903.3
    fx = np.where(x > epsilon, np.cbrt(x), (kappa * x + 16.0) / 116.0)
    fy = np.where(y > epsilon, np.cbrt(y), (kappa * y + 16.0) / 116.0)
    fz = np.where(z > epsilon, np.cbrt(z), (kappa * z + 16.0) / 116.0)

    l = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([l, a, b], axis=-1)


def _map_to_palette(
    colors: np.ndarray,
    palette_rgb: np.ndarray,
    color_space: str,
) -> np.ndarray:
    if color_space not in {"lab", "rgb"}:
        raise ValueError(f"Unsupported color space: {color_space}")

    if color_space == "lab":
        source = rgb_to_lab(colors)
        target = rgb_to_lab(palette_rgb)
    else:
        source = colors.astype(np.float32)
        target = palette_rgb.astype(np.float32)

    distances = np.sum((source[:, np.newaxis, :] - target[np.newaxis, :, :]) ** 2, axis=2)
    indices = np.argmin(distances, axis=1)
    return palette_rgb[indices]


def quantize_rgba_to_palette(
    image: Image.Image,
    palette_rgb: np.ndarray,
    color_space: str = "lab",
) -> Image.Image:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha_mask = rgba[:, :, 3] > 0
    if not np.any(alpha_mask):
        return image.convert("RGBA")

    opaque_rgb = rgba[alpha_mask, :3]
    unique, inverse = np.unique(opaque_rgb, axis=0, return_inverse=True)
    mapped_unique = _map_to_palette(unique, palette_rgb, color_space=color_space)
    rgba[alpha_mask, :3] = mapped_unique[inverse]
    return Image.fromarray(rgba, mode="RGBA")


def extract_palette_from_image(
    image_path: Path,
    output_path: Path,
    colors: int = 64,
) -> list[str]:
    if colors <= 0:
        raise ValueError("colors must be > 0")

    image = Image.open(image_path).convert("RGBA")
    rgba = np.array(image, dtype=np.uint8)
    alpha_mask = rgba[:, :, 3] > 0
    if not np.any(alpha_mask):
        raise ValueError("Image has no opaque pixels to extract a palette from.")

    opaque_rgb = rgba[alpha_mask, :3]
    unique, counts = np.unique(opaque_rgb, axis=0, return_counts=True)
    top_indices = np.argsort(counts)[::-1][:colors]
    top_colors = unique[top_indices]
    hex_colors = [rgb_to_hex(color) for color in top_colors]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": output_path.stem,
        "colors": hex_colors,
    }
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    return hex_colors

