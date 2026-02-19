from __future__ import annotations

from pathlib import Path

from emoji8bit.file_browser import list_browser_entries


def _labels(entries: list) -> list[str]:
    return [entry.label for entry in entries]


def test_list_browser_entries_directory_mode_contains_select_folder(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    entries = list_browser_entries(tmp_path, mode="directory")
    labels = _labels(entries)
    assert "[select this folder]" in labels
    assert any(label.startswith("[D] a") for label in labels)
    assert any(label.startswith("[D] b") for label in labels)


def test_list_browser_entries_file_mode_filters_extensions(tmp_path: Path) -> None:
    (tmp_path / "x.png").write_text("x", encoding="utf-8")
    (tmp_path / "y.jpg").write_text("x", encoding="utf-8")
    (tmp_path / "z.txt").write_text("x", encoding="utf-8")

    entries = list_browser_entries(tmp_path, mode="file", allowed_extensions={".png", ".jpg"})
    labels = _labels(entries)

    assert any(label.endswith("x.png") for label in labels)
    assert any(label.endswith("y.jpg") for label in labels)
    assert not any(label.endswith("z.txt") for label in labels)

