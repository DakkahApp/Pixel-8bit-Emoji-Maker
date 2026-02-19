from __future__ import annotations

from pathlib import Path

from emoji8bit.pipeline import output_path_for_svg


def test_filename_mapping_preserves_stem() -> None:
    output = output_path_for_svg(Path("/tmp/icons/1F600.svg"), Path("/tmp/out"))
    assert output.name == "1F600.png"


def test_filename_mapping_uses_svg_extension() -> None:
    output = output_path_for_svg(Path("/tmp/icons/1F600.svg"), Path("/tmp/out"), output_format="svg")
    assert output.name == "1F600.svg"
