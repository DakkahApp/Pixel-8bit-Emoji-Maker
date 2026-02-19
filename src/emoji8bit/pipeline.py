from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, Literal, TypedDict

import numpy as np
from PIL import Image

from emoji8bit.cleanup import cleanup_color_islands
from emoji8bit.config import ConvertConfig
from emoji8bit.dither import apply_bayer4_dither
from emoji8bit.outline import reinforce_outline
from emoji8bit.quantize import load_palette, quantize_rgba_to_palette
from emoji8bit.rasterize import rasterize_svg
from emoji8bit.vectorize import write_pixel_svg


class FileResult(TypedDict):
    input_path: str
    output_path: str
    status: Literal["ok", "skipped", "failed"]
    elapsed_ms: int
    warnings: list[str]
    error: str | None


class BatchSummary(TypedDict):
    total_files: int
    processed: int
    skipped: int
    failed: int
    warning_counts: dict[str, int]
    elapsed_seconds: float
    effective_settings: dict[str, Any]


class _CleanupPreset(TypedDict):
    max_island_px: int
    dominance_ratio: float


_STYLE_PROFILES: dict[str, dict[str, Any]] = {
    "clean": {
        "stroke": False,
        "stroke_dilate_px": 0,
        "dither": False,
        "dither_strength": 0.0,
        "dither_low_gradient": 10.0,
        "dither_high_gradient": 45.0,
        "cleanup": "medium",
    },
    "balanced": {
        "stroke": True,
        "stroke_dilate_px": 1,
        "dither": True,
        "dither_strength": 0.04,
        "dither_low_gradient": 10.0,
        "dither_high_gradient": 45.0,
        "cleanup": "medium",
    },
    "retro": {
        "stroke": True,
        "stroke_dilate_px": 2,
        "dither": True,
        "dither_strength": 0.10,
        "dither_low_gradient": 6.0,
        "dither_high_gradient": 64.0,
        "cleanup": "off",
    },
}


_CLEANUP_PRESETS: dict[str, _CleanupPreset] = {
    "conservative": {"max_island_px": 1, "dominance_ratio": 0.90},
    "medium": {"max_island_px": 2, "dominance_ratio": 0.80},
    "aggressive": {"max_island_px": 3, "dominance_ratio": 0.65},
}

_SUPPORTED_INPUT_EXTENSIONS = {
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".gif",
}


def resolve_effective_options(
    config: ConvertConfig,
    style: str | None = None,
    stroke: str = "auto",
    dither: str = "auto",
    cleanup: str = "auto",
) -> dict[str, Any]:
    style_name = (style or config.style.default or "clean").strip().lower()
    if style_name not in _STYLE_PROFILES:
        raise ValueError(f"Unknown style: {style_name!r}. Choose from {sorted(_STYLE_PROFILES)}.")
    profile = _STYLE_PROFILES[style_name]

    if stroke not in {"auto", "on", "off"}:
        raise ValueError("stroke must be one of: auto, on, off")
    if dither not in {"auto", "on", "off"}:
        raise ValueError("dither must be one of: auto, on, off")
    if cleanup not in {"auto", "off", "conservative", "medium", "aggressive"}:
        raise ValueError("cleanup must be one of: auto, off, conservative, medium, aggressive")

    stroke_enabled = bool(profile["stroke"]) if stroke == "auto" else stroke == "on"
    if stroke == "auto":
        stroke_dilate_px = int(profile["stroke_dilate_px"])
    else:
        stroke_dilate_px = max(1, int(config.outline.dilate_px_at_raster))

    dither_enabled = bool(profile["dither"]) if dither == "auto" else dither == "on"
    if dither == "auto":
        dither_strength = float(profile["dither_strength"])
    else:
        dither_strength = float(config.dither.strength)
    dither_low_gradient = float(profile["dither_low_gradient"])
    dither_high_gradient = float(profile["dither_high_gradient"])

    cleanup_mode = str(profile["cleanup"]) if cleanup == "auto" else cleanup
    cleanup_enabled = cleanup_mode != "off"
    cleanup_max_island_px = int(config.artifact_cleanup.max_island_px)
    cleanup_dominance_ratio = float(config.artifact_cleanup.dominance_ratio)
    if cleanup_enabled:
        preset = _CLEANUP_PRESETS.get(cleanup_mode)
        if preset is None:
            raise ValueError(f"Unsupported cleanup mode: {cleanup_mode}")
        cleanup_max_island_px = int(preset["max_island_px"])
        cleanup_dominance_ratio = float(preset["dominance_ratio"])

    return {
        "style": style_name,
        "stroke_effective": "on" if stroke_enabled else "off",
        "stroke_dilate_px": stroke_dilate_px if stroke_enabled else 0,
        "dither_effective": "on" if dither_enabled else "off",
        "dither_strength": dither_strength if dither_enabled else 0.0,
        "dither_low_gradient": dither_low_gradient,
        "dither_high_gradient": dither_high_gradient,
        "cleanup_effective": cleanup_mode if cleanup_enabled else "off",
        "cleanup_max_island_px": cleanup_max_island_px if cleanup_enabled else 0,
        "cleanup_dominance_ratio": cleanup_dominance_ratio if cleanup_enabled else 0.0,
        "cleanup_protect_dark_details": bool(config.artifact_cleanup.protect_dark_details),
        "cleanup_dark_luma_threshold": int(config.artifact_cleanup.dark_luma_threshold),
    }


def output_path_for_input(
    source_path: Path,
    output_dir: Path,
    input_root: Path,
    output_format: str = "png",
) -> Path:
    extension = ".svg" if output_format == "svg" else ".png"
    if input_root.is_file():
        return output_dir / f"{source_path.stem}{extension}"

    relative = source_path.relative_to(input_root)
    return output_dir / relative.with_suffix(extension)


def output_path_for_svg(svg_path: Path, output_dir: Path, output_format: str = "png") -> Path:
    extension = ".svg" if output_format == "svg" else ".png"
    return output_dir / f"{svg_path.stem}{extension}"


def iter_input_files(input_path: Path, only_glob: str | None = None) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() not in _SUPPORTED_INPUT_EXTENSIONS:
            raise ValueError(
                f"Unsupported input file: {input_path}. "
                f"Supported extensions: {sorted(_SUPPORTED_INPUT_EXTENSIONS)}"
            )
        return [input_path]

    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    files = sorted(
        p for p in input_path.rglob("*") if p.is_file() and p.suffix.lower() in _SUPPORTED_INPUT_EXTENSIONS
    )
    if only_glob is None:
        return files

    filtered: list[Path] = []
    for path in files:
        rel = path.relative_to(input_path).as_posix()
        if fnmatch(rel, only_glob) or fnmatch(path.name, only_glob):
            filtered.append(path)
    return filtered


def load_source_image(input_path: Path, raster_size: int) -> Image.Image:
    suffix = input_path.suffix.lower()
    if suffix == ".svg":
        return rasterize_svg(input_path, raster_size)

    image = Image.open(input_path).convert("RGBA")
    width, height = image.size
    canvas_size = max(width, height)
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    offset = ((canvas_size - width) // 2, (canvas_size - height) // 2)
    canvas.paste(image, offset)
    if canvas_size != raster_size:
        canvas = canvas.resize((raster_size, raster_size), resample=Image.Resampling.LANCZOS)
    return canvas


def threshold_alpha_binary(image: Image.Image, threshold: int = 127) -> Image.Image:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3]
    binary = np.where(alpha > threshold, 255, 0).astype(np.uint8)
    rgba[:, :, 3] = binary
    transparent = binary == 0
    rgba[transparent, :3] = 0
    return Image.fromarray(rgba, mode="RGBA")


def convert_single_source(
    source_path: Path,
    output_path: Path,
    config: ConvertConfig,
    palette_rgb: np.ndarray,
    output_format: str = "png",
    effective_settings: dict[str, Any] | None = None,
) -> FileResult:
    started = time.perf_counter()
    warnings: list[str] = []
    settings = effective_settings or resolve_effective_options(config=config)
    try:
        image = load_source_image(source_path, config.raster_size)
        if settings["stroke_effective"] == "on":
            image = reinforce_outline(
                image=image,
                color=config.outline.color,
                dilate_px=int(settings["stroke_dilate_px"]),
            )
        image = image.resize((config.output_size, config.output_size), resample=Image.Resampling.NEAREST)
        if settings["dither_effective"] == "on":
            image = apply_bayer4_dither(
                image,
                strength=float(settings["dither_strength"]),
                low_gradient=float(settings["dither_low_gradient"]),
                high_gradient=float(settings["dither_high_gradient"]),
            )
        image = quantize_rgba_to_palette(
            image=image,
            palette_rgb=palette_rgb,
            color_space=config.quantization.color_space,
        )
        if settings["cleanup_effective"] != "off":
            image, cleanup_stats = cleanup_color_islands(
                image=image,
                max_island_px=int(settings["cleanup_max_island_px"]),
                dominance_ratio=float(settings["cleanup_dominance_ratio"]),
                protect_dark_details=bool(settings["cleanup_protect_dark_details"]),
                dark_luma_threshold=int(settings["cleanup_dark_luma_threshold"]),
            )
            if cleanup_stats["islands_recolored"] > 0:
                warnings.append(f"cleanup_islands_recolored={cleanup_stats['islands_recolored']}")

        pixel_image = threshold_alpha_binary(image)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_format == "png":
            final_size = max(1, int(config.png_size))
            if final_size != config.output_size:
                final_image = pixel_image.resize((final_size, final_size), resample=Image.Resampling.NEAREST)
            else:
                final_image = pixel_image
            final_image.save(output_path, format="PNG", optimize=False, compress_level=9)
        elif output_format == "svg":
            write_pixel_svg(pixel_image, output_path, render_size=config.png_size)
        else:
            raise ValueError(f"Unsupported output format: {output_format}")

        return FileResult(
            input_path=str(source_path),
            output_path=str(output_path),
            status="ok",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
            warnings=warnings,
            error=None,
        )
    except Exception as exc:  # pragma: no cover
        return FileResult(
            input_path=str(source_path),
            output_path=str(output_path),
            status="failed",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
            warnings=warnings,
            error=f"{type(exc).__name__}: {exc}",
        )


def _convert_worker(
    source_path: str,
    output_path: str,
    config_dict: dict[str, Any],
    palette_list: list[list[int]],
    output_format: str,
    effective_settings: dict[str, Any],
) -> FileResult:
    config = ConvertConfig.from_dict(config_dict)
    palette_rgb = np.array(palette_list, dtype=np.uint8)
    return convert_single_source(
        Path(source_path),
        Path(output_path),
        config,
        palette_rgb,
        output_format=output_format,
        effective_settings=effective_settings,
    )


def convert_batch(
    input_dir: Path,
    output_dir: Path,
    config: ConvertConfig,
    palette_path: Path,
    workers: int = 1,
    limit: int | None = None,
    only_glob: str | None = None,
    skip_existing: bool = False,
    retries: int = 1,
    output_format: str = "png",
    style: str | None = None,
    stroke: str = "auto",
    dither: str = "auto",
    cleanup: str = "auto",
) -> tuple[BatchSummary, list[FileResult]]:
    started = time.perf_counter()
    input_dir = input_dir.resolve()
    palette_rgb = load_palette(palette_path)
    effective_settings = resolve_effective_options(
        config=config,
        style=style,
        stroke=stroke,
        dither=dither,
        cleanup=cleanup,
    )

    all_files = iter_input_files(input_dir, only_glob=only_glob)
    if limit is not None and limit >= 0:
        all_files = all_files[:limit]

    output_dir.mkdir(parents=True, exist_ok=True)

    results: list[FileResult] = []
    jobs: list[tuple[str, str]] = []
    for source_path in all_files:
        out_path = output_path_for_input(
            source_path,
            output_dir,
            input_root=input_dir,
            output_format=output_format,
        )
        if skip_existing and out_path.exists():
            results.append(
                FileResult(
                    input_path=str(source_path),
                    output_path=str(out_path),
                    status="skipped",
                    elapsed_ms=0,
                    warnings=[],
                    error=None,
                )
            )
            continue
        jobs.append((str(source_path), str(out_path)))

    config_dict = config.to_dict()
    palette_list = palette_rgb.tolist()

    if workers <= 1:
        for svg, out in jobs:
            results.append(
                _convert_worker(
                    svg,
                    out,
                    config_dict,
                    palette_list,
                    output_format,
                    effective_settings,
                )
            )
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(
                    _convert_worker,
                    svg,
                    out,
                    config_dict,
                    palette_list,
                    output_format,
                    effective_settings,
                )
                for svg, out in jobs
            ]
            for future in as_completed(futures):
                results.append(future.result())

    for _ in range(max(0, retries)):
        failed = [r for r in results if r["status"] == "failed"]
        if not failed:
            break
        results = [r for r in results if r["status"] != "failed"]
        for fail in failed:
            results.append(
                _convert_worker(
                    fail["input_path"],
                    fail["output_path"],
                    config_dict,
                    palette_list,
                    output_format,
                    effective_settings,
                )
            )

    warning_counts: dict[str, int] = {}
    for result in results:
        for warning in result["warnings"]:
            warning_counts[warning] = warning_counts.get(warning, 0) + 1

    summary: BatchSummary = BatchSummary(
        total_files=len(all_files),
        processed=sum(1 for r in results if r["status"] == "ok"),
        skipped=sum(1 for r in results if r["status"] == "skipped"),
        failed=sum(1 for r in results if r["status"] == "failed"),
        warning_counts=warning_counts,
        elapsed_seconds=round(time.perf_counter() - started, 3),
        effective_settings=effective_settings,
    )
    return summary, sorted(results, key=lambda r: r["input_path"])


def write_convert_report(
    report_dir: Path,
    summary: BatchSummary,
    results: list[FileResult],
) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "convert-report.json"
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "effective_settings": summary["effective_settings"],
        "results": results,
    }
    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    return report_path


def write_outputs_manifest(
    manifest_dir: Path,
    input_path: Path,
    output_path: Path,
    output_format: str,
    summary: BatchSummary,
    results: list[FileResult],
) -> Path:
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / "outputs-manifest.json"
    ok_results = [r for r in results if r["status"] == "ok"]
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "input_path": str(input_path),
        "output_path": str(output_path),
        "output_format": output_format,
        "summary": summary,
        "files": [
            {
                "input_path": r["input_path"],
                "output_path": r["output_path"],
                "elapsed_ms": r["elapsed_ms"],
                "warnings": r["warnings"],
            }
            for r in ok_results
        ],
    }
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    return manifest_path


def write_convert_summary_markdown(
    report_dir: Path,
    summary: BatchSummary,
    input_path: Path,
    output_path: Path,
    output_format: str,
) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = report_dir / "convert-summary.md"
    warning_lines = []
    for warning, count in sorted(summary["warning_counts"].items()):
        warning_lines.append(f"- {warning}: {count}")
    if not warning_lines:
        warning_lines = ["- none"]

    lines = [
        "# Conversion Summary",
        "",
        f"- Generated: {datetime.now(UTC).isoformat()}",
        f"- Input: `{input_path}`",
        f"- Output: `{output_path}`",
        f"- Format: `{output_format}`",
        "",
        "## Results",
        "",
        f"- Total: {summary['total_files']}",
        f"- Processed: {summary['processed']}",
        f"- Skipped: {summary['skipped']}",
        f"- Failed: {summary['failed']}",
        f"- Elapsed seconds: {summary['elapsed_seconds']}",
        "",
        "## Effective Settings",
        "",
    ]
    for key, value in sorted(summary["effective_settings"].items()):
        lines.append(f"- {key}: `{value}`")
    lines.extend(["", "## Warnings", ""])
    lines.extend(warning_lines)
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return markdown_path
