from __future__ import annotations

from pathlib import Path

from emoji8bit.layout import build_output_layout


def test_build_output_layout_structured(tmp_path: Path) -> None:
    layout = build_output_layout(tmp_path / "runs", mode="structured", run_name="demo-run")
    assert layout.root == (tmp_path / "runs" / "demo-run").resolve()
    assert layout.outputs.name == "outputs"
    assert layout.reports.name == "reports"
    assert layout.manifests.name == "manifests"


def test_build_output_layout_flat(tmp_path: Path) -> None:
    base = (tmp_path / "out").resolve()
    layout = build_output_layout(base, mode="flat")
    assert layout.root == base
    assert layout.outputs == base
    assert layout.reports == base
    assert layout.manifests == base
