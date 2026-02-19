from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def write_pixel_svg(image: Image.Image, output_path: Path, render_size: int) -> None:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    height, width = rgba.shape[:2]
    render = max(1, int(render_size))

    lines: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{render}" height="{render}" viewBox="0 0 {width} {height}" '
        'shape-rendering="crispEdges">',
    ]

    for y in range(height):
        x = 0
        while x < width:
            r, g, b, a = [int(v) for v in rgba[y, x]]
            if a == 0:
                x += 1
                continue

            run_end = x + 1
            while run_end < width:
                if np.array_equal(rgba[y, run_end], rgba[y, x]):
                    run_end += 1
                else:
                    break

            attrs = [f'x="{x}"', f'y="{y}"', f'width="{run_end - x}"', 'height="1"']
            attrs.append(f'fill="{_rgb_to_hex(r, g, b)}"')
            if a != 255:
                attrs.append(f'fill-opacity="{a / 255:.4f}"')
            lines.append(f"  <rect {' '.join(attrs)} />")
            x = run_end

    lines.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

