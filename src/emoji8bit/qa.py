from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

import numpy as np
from PIL import Image

from emoji8bit.cleanup import count_tiny_color_islands
from emoji8bit.config import ConvertConfig
from emoji8bit.quantize import load_palette, rgb_to_hex


class QaRecord(TypedDict):
    filename: str
    passed: bool
    checks: dict[str, bool]
    metrics: dict[str, int]


def _check_png(
    png_path: Path,
    output_size: int,
    palette_set: set[tuple[int, int, int]],
    palette_len: int,
    fail_on: set[str],
) -> QaRecord:
    image = Image.open(png_path).convert("RGBA")
    rgba = np.array(image, dtype=np.uint8)

    dimension_mismatch = image.size != (output_size, output_size)
    alpha = rgba[:, :, 3]
    alpha_background_nonzero = bool(np.any((alpha == 0) & (np.any(rgba[:, :, :3] != 0, axis=2))))
    alpha_not_binary = bool(np.any((alpha != 0) & (alpha != 255)))

    opaque = alpha > 0
    if np.any(opaque):
        colors = np.unique(rgba[opaque, :3], axis=0)
        color_count = len(colors)
        color_count_exceeds_palette = color_count > palette_len
        color_outside_palette = any(tuple(int(c) for c in rgb) not in palette_set for rgb in colors)
    else:
        color_count = 0
        color_count_exceeds_palette = False
        color_outside_palette = False

    checks = {
        "dimension_mismatch": dimension_mismatch,
        "alpha_background_nonzero": alpha_background_nonzero,
        "alpha_not_binary": alpha_not_binary,
        "color_count_exceeds_palette": color_count_exceeds_palette,
        "color_outside_palette": color_outside_palette,
    }
    tiny_islands = count_tiny_color_islands(image, max_island_px=2)
    passed = not any(checks[key] for key in fail_on if key in checks)
    return QaRecord(
        filename=png_path.name,
        passed=passed,
        checks=checks,
        metrics={
            "opaque_pixel_count": int(np.sum(opaque)),
            "transparent_pixel_count": int(np.sum(~opaque)),
            "unique_opaque_colors": int(color_count),
            "tiny_island_count": int(tiny_islands),
        },
    )


def _read_sample_list(path: Path | None) -> set[str]:
    if path is None:
        return set()
    expected: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            expected.add(f"{Path(stripped).stem}.png")
    return expected


def write_qa_report_markdown(report_path: Path, payload: dict) -> None:
    summary = payload["summary"]
    check_counts = payload["check_counts"]
    expected = payload["naming"].get("expected_count", 0)
    missing = payload["naming"].get("missing_count", 0)
    unexpected = payload["naming"].get("unexpected_count", 0)

    lines = [
        "# QA Report",
        "",
        f"- Generated: {payload['generated_at']}",
        f"- Input dir: `{payload['input_dir']}`",
        "",
        "## Summary",
        "",
        f"- Total files: {summary['total_files']}",
        f"- Passed: {summary['passed']}",
        f"- Failed: {summary['failed']}",
        f"- Tiny islands total (<=2 px): {summary.get('tiny_island_total', 0)}",
        "",
        "## Check Failure Counts",
        "",
    ]
    for key, value in sorted(check_counts.items()):
        lines.append(f"- {key}: {value}")

    lines.extend(
        [
            "",
            "## Naming",
            "",
            f"- Expected names provided: {expected}",
            f"- Missing expected files: {missing}",
            f"- Unexpected files: {unexpected}",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_qa(
    input_dir: Path,
    report_dir: Path,
    config: ConvertConfig,
    palette_path: Path,
    sample_list_path: Path | None = None,
    expected_size: int | None = None,
) -> dict:
    png_files = sorted(input_dir.rglob("*.png"))
    palette_rgb = load_palette(palette_path)
    palette_set = {tuple(int(c) for c in color) for color in palette_rgb}
    fail_on = set(config.qa.fail_on)

    final_expected_size = int(expected_size) if expected_size is not None else int(config.png_size)
    records = [
        _check_png(
            png_path=path,
            output_size=final_expected_size,
            palette_set=palette_set,
            palette_len=len(palette_rgb),
            fail_on=fail_on,
        )
        for path in png_files
    ]

    check_counts: dict[str, int] = {}
    for record in records:
        for key, failed in record["checks"].items():
            if failed:
                check_counts[key] = check_counts.get(key, 0) + 1

    expected = _read_sample_list(sample_list_path)
    produced = {path.name for path in png_files}
    missing = sorted(expected - produced)
    unexpected = sorted(produced - expected) if expected else []

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "input_dir": str(input_dir.resolve()),
        "palette": {
            "path": str(palette_path.resolve()),
            "size": len(palette_rgb),
            "preview": [rgb_to_hex(c) for c in palette_rgb[:8]],
        },
        "summary": {
            "total_files": len(records),
            "passed": sum(1 for r in records if r["passed"]),
            "failed": sum(1 for r in records if not r["passed"]),
            "tiny_island_total": sum(r["metrics"]["tiny_island_count"] for r in records),
        },
        "check_counts": check_counts,
        "naming": {
            "expected_count": len(expected),
            "missing_count": len(missing),
            "unexpected_count": len(unexpected),
            "missing": missing,
            "unexpected": unexpected,
        },
        "records": records,
    }

    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "qa-report.json"
    md_path = report_dir / "qa-report.md"

    with json_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    write_qa_report_markdown(md_path, payload)
    return {"json_report": str(json_path), "md_report": str(md_path), "payload": payload}
