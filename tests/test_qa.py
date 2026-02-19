from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from emoji8bit.config import ConvertConfig
from emoji8bit.qa import run_qa


def test_qa_report_generation(tmp_path: Path) -> None:
    input_dir = tmp_path / "pngs"
    report_dir = tmp_path / "reports"
    input_dir.mkdir()

    rgba = np.zeros((32, 32, 4), dtype=np.uint8)
    rgba[8:24, 8:24, :] = np.array([240, 194, 74, 255], dtype=np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(input_dir / "1F600.png")

    palette_path = tmp_path / "palette.json"
    palette_path.write_text(json.dumps({"colors": ["#000000", "#F0C24A"]}), encoding="utf-8")

    result = run_qa(
        input_dir=input_dir,
        report_dir=report_dir,
        config=ConvertConfig(output_size=32, png_size=32),
        palette_path=palette_path,
        sample_list_path=None,
    )

    assert Path(result["json_report"]).exists()
    assert Path(result["md_report"]).exists()
    assert result["payload"]["summary"]["total_files"] == 1
    assert result["payload"]["summary"]["failed"] == 0
    assert "tiny_island_total" in result["payload"]["summary"]
    assert "tiny_island_count" in result["payload"]["records"][0]["metrics"]
