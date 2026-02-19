from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from emoji8bit.config import ConvertConfig, DitherConfig, OutlineConfig, QuantizationConfig
from emoji8bit.pipeline import convert_batch, iter_input_files


def test_iter_input_files_includes_supported_raster_formats(tmp_path: Path) -> None:
    root = tmp_path / "in"
    root.mkdir()
    Image.new("RGB", (8, 8), (255, 0, 0)).save(root / "a.png")
    Image.new("RGB", (8, 8), (0, 255, 0)).save(root / "b.jpg")
    (root / "ignored.txt").write_text("x", encoding="utf-8")

    files = iter_input_files(root)
    names = sorted(p.name for p in files)
    assert names == ["a.png", "b.jpg"]


def test_convert_batch_single_png_file(tmp_path: Path) -> None:
    source = tmp_path / "photo.png"
    rgba = np.zeros((40, 30, 4), dtype=np.uint8)
    rgba[5:35, 5:25, :] = np.array([240, 194, 74, 255], dtype=np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(source)

    out_dir = tmp_path / "out"
    palette_path = tmp_path / "palette.json"
    palette_path.write_text(
        json.dumps({"colors": ["#000000", "#F0C24A", "#FFFFFF"]}),
        encoding="utf-8",
    )

    config = ConvertConfig(
        raster_size=96,
        output_size=24,
        png_size=48,
        outline=OutlineConfig(enabled=False, dilate_px_at_raster=1),
        quantization=QuantizationConfig(palette_file=str(palette_path), color_space="lab"),
        dither=DitherConfig(enabled=False, method="bayer4", strength=0.0),
    )

    summary, _ = convert_batch(
        input_dir=source,
        output_dir=out_dir,
        config=config,
        palette_path=palette_path,
        workers=1,
        output_format="png",
        style="clean",
        stroke="off",
        dither="off",
        cleanup="off",
    )

    assert summary["total_files"] == 1
    assert summary["processed"] == 1
    assert summary["failed"] == 0
    assert (out_dir / "photo.png").exists()
    assert Image.open(out_dir / "photo.png").size == (48, 48)

