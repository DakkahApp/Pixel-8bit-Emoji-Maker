from __future__ import annotations

import io
import os
import platform
from pathlib import Path

from PIL import Image


def _ensure_macos_cairo_path() -> None:
    if platform.system() != "Darwin":
        return
    homebrew_lib = "/opt/homebrew/lib"
    if not os.path.isdir(homebrew_lib):
        return
    existing = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    parts = [p for p in existing.split(":") if p]
    if homebrew_lib not in parts:
        parts.insert(0, homebrew_lib)
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(parts)


def cairosvg_available() -> bool:
    _ensure_macos_cairo_path()
    try:
        import cairosvg  # noqa: F401
    except Exception:
        return False
    return True


def rasterize_svg(svg_path: Path, raster_size: int) -> Image.Image:
    _ensure_macos_cairo_path()
    try:
        import cairosvg
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "CairoSVG is unavailable. Install Cairo system libraries first "
            "(e.g. `brew install cairo` on macOS)."
        ) from exc

    png_bytes = cairosvg.svg2png(
        url=str(svg_path),
        output_width=raster_size,
        output_height=raster_size,
    )
    image = Image.open(io.BytesIO(png_bytes))
    return image.convert("RGBA")
