from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from emoji8bit.config import ConvertConfig, DitherConfig, OutlineConfig, QuantizationConfig
from emoji8bit.pipeline import convert_batch
from emoji8bit.rasterize import cairosvg_available


def test_convert_batch_single_svg(tmp_path: Path) -> None:
    if not cairosvg_available():
        pytest.skip("CairoSVG runtime is unavailable in this environment.")

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "out"
    input_dir.mkdir()

    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72">
<circle cx="36" cy="36" r="30" fill="#F0C24A"/>
<circle cx="26" cy="30" r="4" fill="#222222"/>
<circle cx="46" cy="30" r="4" fill="#222222"/>
<rect x="22" y="44" width="28" height="6" fill="#222222"/>
</svg>"""
    (input_dir / "1F600.svg").write_text(svg, encoding="utf-8")

    palette_path = tmp_path / "palette.json"
    palette_path.write_text(
        json.dumps({"colors": ["#222222", "#F0C24A", "#000000", "#FFFFFF"]}),
        encoding="utf-8",
    )

    config = ConvertConfig(
        raster_size=128,
        output_size=32,
        png_size=32,
        outline=OutlineConfig(enabled=True, color="#222222", dilate_px_at_raster=1),
        quantization=QuantizationConfig(palette_file=str(palette_path), color_space="lab"),
        dither=DitherConfig(enabled=False, method="bayer4", strength=0.0),
    )

    summary, results = convert_batch(
        input_dir=input_dir,
        output_dir=output_dir,
        config=config,
        palette_path=palette_path,
        workers=1,
    )

    assert summary["total_files"] == 1
    assert summary["processed"] == 1
    assert summary["failed"] == 0
    assert summary["effective_settings"]["style"] == "clean"
    assert summary["effective_settings"]["stroke_effective"] == "off"
    assert summary["effective_settings"]["dither_effective"] == "off"
    assert len(results) == 1

    png_path = output_dir / "1F600.png"
    assert png_path.exists()
    image = Image.open(png_path)
    assert image.size == (32, 32)
