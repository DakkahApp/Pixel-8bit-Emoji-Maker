from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from emoji8bit.config import get_default_config_path, load_config, resolve_palette_path
from emoji8bit.file_browser import browse_path, can_use_file_browser
from emoji8bit.layout import build_output_layout
from emoji8bit.pipeline import (
    convert_batch,
    write_convert_report,
    write_convert_summary_markdown,
    write_outputs_manifest,
)
from emoji8bit.qa import run_qa
from emoji8bit.rasterize import cairosvg_available


class _Ansi:
    reset = "\033[0m"
    bold = "\033[1m"
    dim = "\033[2m"
    cyan = "\033[96m"
    magenta = "\033[95m"
    green = "\033[92m"
    yellow = "\033[93m"
    red = "\033[91m"


def _styled(text: str, *styles: str) -> str:
    return "".join(styles) + text + _Ansi.reset


def _banner() -> None:
    print(_styled("\n╔══════════════════════════════════════════════╗", _Ansi.cyan, _Ansi.bold))
    print(_styled("║               Emoji8bit Studio              ║", _Ansi.cyan, _Ansi.bold))
    print(_styled("║      Interactive Pixel Conversion CLI       ║", _Ansi.cyan, _Ansi.bold))
    print(_styled("╚══════════════════════════════════════════════╝", _Ansi.cyan, _Ansi.bold))


def _prompt_choice(title: str, options: list[tuple[str, str]], default_index: int = 0) -> str:
    while True:
        print(_styled(f"\n{title}", _Ansi.bold, _Ansi.magenta))
        for idx, (label, _) in enumerate(options, start=1):
            marker = " (default)" if idx - 1 == default_index else ""
            print(f"  {idx}. {label}{marker}")
        raw = input(_styled("Choose option: ", _Ansi.cyan)).strip()
        if not raw:
            return options[default_index][1]
        if raw.isdigit():
            choice = int(raw)
            if 1 <= choice <= len(options):
                return options[choice - 1][1]
        print(_styled("Invalid choice. Try again.", _Ansi.red))


def _prompt_yes_no(title: str, default_yes: bool = True) -> bool:
    prompt = "Y/n" if default_yes else "y/N"
    while True:
        raw = input(_styled(f"{title} [{prompt}]: ", _Ansi.cyan)).strip().lower()
        if not raw:
            return default_yes
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print(_styled("Please type y or n.", _Ansi.red))


def _prompt_path(title: str, default: Path | None = None, must_exist: bool = True) -> Path:
    while True:
        suffix = f" [{default}]" if default else ""
        raw = input(_styled(f"{title}{suffix}: ", _Ansi.cyan)).strip()
        path = Path(raw).expanduser() if raw else (default or Path())
        if not path:
            print(_styled("Path is required.", _Ansi.red))
            continue
        if must_exist and not path.exists():
            print(_styled(f"Path not found: {path}", _Ansi.red))
            continue
        return path.resolve()


def _prompt_path_with_browser(
    title: str,
    mode: str,
    default: Path | None = None,
    must_exist: bool = True,
    allowed_extensions: set[str] | None = None,
) -> Path:
    if can_use_file_browser() and _prompt_yes_no(f"{title}: open interactive file browser?", default_yes=True):
        start = (default or Path.cwd()).expanduser()
        selected = browse_path(
            start_path=start,
            mode=mode,  # type: ignore[arg-type]
            allowed_extensions=allowed_extensions,
            title=title,
        )
        if selected is not None:
            if must_exist and not selected.exists():
                print(_styled(f"Selected path no longer exists: {selected}", _Ansi.red))
            else:
                print(_styled(f"Selected: {selected}", _Ansi.dim))
                return selected.resolve()
        print(_styled("File browser canceled. Falling back to manual path input.", _Ansi.yellow))
    return _prompt_path(title, default=default, must_exist=must_exist)


def _prompt_int(title: str, default: int, minimum: int = 1) -> int:
    while True:
        raw = input(_styled(f"{title} [{default}]: ", _Ansi.cyan)).strip()
        if not raw:
            return default
        if raw.isdigit():
            value = int(raw)
            if value >= minimum:
                return value
        print(_styled(f"Please enter an integer >= {minimum}.", _Ansi.red))


def _prompt_float(title: str, default: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    while True:
        raw = input(_styled(f"{title} [{default}]: ", _Ansi.cyan)).strip()
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError:
            print(_styled("Please enter a valid number.", _Ansi.red))
            continue
        if minimum <= value <= maximum:
            return value
        print(_styled(f"Please enter a number between {minimum} and {maximum}.", _Ansi.red))


def _contains_svg(input_path: Path) -> bool:
    if input_path.is_file():
        return input_path.suffix.lower() == ".svg"
    return any(p.suffix.lower() == ".svg" for p in input_path.rglob("*.svg"))


def _default_output_dir() -> Path:
    root = Path.cwd() / "runs"
    stamp = datetime.now().strftime("interactive-%Y%m%d-%H%M%S")
    return root / stamp


def _default_input_dir() -> Path:
    candidate = Path("external/twemoji/assets/svg")
    return candidate if candidate.exists() else Path.cwd()


def _choose_output_folder(default_output: Path) -> Path:
    if can_use_file_browser() and _prompt_yes_no("Choose output folder with file browser?", default_yes=True):
        parent = browse_path(
            start_path=default_output.parent,
            mode="directory",
            title="Select output parent directory",
        )
        if parent is not None:
            name_raw = input(_styled(f"Output folder name [{default_output.name}]: ", _Ansi.cyan)).strip()
            name = name_raw or default_output.name
            return (parent / name).resolve()
        print(_styled("File browser canceled. Falling back to manual output path.", _Ansi.yellow))
    return _prompt_path("Output folder", default=default_output, must_exist=False)


def run_interactive_menu() -> int:
    _banner()
    print(_styled("Configure conversion with menus, then run instantly.\n", _Ansi.dim))

    config_path = _prompt_path_with_browser(
        "Config file",
        mode="file",
        default=get_default_config_path(),
        must_exist=True,
        allowed_extensions={".yaml", ".yml"},
    )
    config, resolved_config_path = load_config(config_path)
    palette_path = resolve_palette_path(resolved_config_path, config.quantization.palette_file)

    input_mode = _prompt_choice(
        "Input mode",
        [
            ("Folder (batch convert)", "folder"),
            ("Single image file", "single"),
        ],
        default_index=0,
    )
    if input_mode == "folder":
        input_path = _prompt_path_with_browser(
            "Input folder",
            mode="directory",
            default=_default_input_dir(),
            must_exist=True,
        )
    else:
        input_path = _prompt_path_with_browser(
            "Input image file",
            mode="file",
            default=Path.cwd(),
            must_exist=True,
            allowed_extensions={".svg", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"},
        )

    output_path = _choose_output_folder(_default_output_dir())
    output_format = _prompt_choice("Output format", [("PNG", "png"), ("SVG", "svg")], default_index=0)
    style = _prompt_choice(
        "Visual style",
        [("Clean (flat, no extra noise)", "clean"), ("Balanced", "balanced"), ("Retro textured", "retro")],
        default_index=0,
    )
    stroke = _prompt_choice(
        "Reinforced stroke",
        [("Auto (from style)", "auto"), ("On", "on"), ("Off", "off")],
        default_index=0,
    )
    dither = _prompt_choice(
        "Dithering",
        [("Auto (from style)", "auto"), ("On", "on"), ("Off", "off")],
        default_index=0,
    )
    cleanup = _prompt_choice(
        "Artifact cleanup",
        [
            ("Auto (from style)", "auto"),
            ("Off", "off"),
            ("Conservative", "conservative"),
            ("Medium", "medium"),
            ("Aggressive", "aggressive"),
        ],
        default_index=0,
    )

    pixel_size = _prompt_int("Pixel size (grid resolution)", default=config.output_size, minimum=8)
    png_size = _prompt_int("Final render size (PNG/SVG viewport)", default=config.png_size, minimum=16)
    raster_size = _prompt_int("Rasterization size (processing detail)", default=config.raster_size, minimum=64)
    workers_default = max(1, (os.cpu_count() or 2) - 1)
    workers = _prompt_int("Worker processes", default=workers_default, minimum=1)
    retries = _prompt_int("Retries on failure", default=1, minimum=0)
    only_glob: str | None = None
    if input_mode == "folder" and _prompt_yes_no("Filter with filename glob?", default_yes=False):
        only_glob_raw = input(_styled("Glob pattern (example: *1F60?.svg): ", _Ansi.cyan)).strip()
        only_glob = only_glob_raw or None
    skip_existing = _prompt_yes_no("Skip existing outputs?", default_yes=False)

    if _prompt_yes_no("Open advanced settings?", default_yes=False):
        palette_path = _prompt_path_with_browser(
            "Palette file",
            mode="file",
            default=palette_path,
            must_exist=True,
            allowed_extensions={".json"},
        )
        outline_color = input(_styled(f"Outline color [{config.outline.color}]: ", _Ansi.cyan)).strip()
        outline_color = outline_color or config.outline.color
        outline_dilate = _prompt_int(
            "Outline dilate px (used when stroke on)",
            default=config.outline.dilate_px_at_raster,
            minimum=1,
        )
        dither_strength = _prompt_float(
            "Default dither strength for manual '--dither on' (0..1)",
            default=config.dither.strength,
        )
        color_space = _prompt_choice(
            "Quantization color space",
            [("Lab (recommended)", "lab"), ("RGB", "rgb")],
            default_index=0 if config.quantization.color_space == "lab" else 1,
        )

        config = replace(
            config,
            outline=replace(config.outline, color=outline_color, dilate_px_at_raster=outline_dilate),
            dither=replace(config.dither, strength=dither_strength),
            quantization=replace(config.quantization, color_space=color_space),
        )

    config = replace(config, output_size=pixel_size, png_size=png_size, raster_size=raster_size)

    summary_preview = {
        "input": str(input_path),
        "output": str(output_path),
        "format": output_format,
        "style": style,
        "stroke": stroke,
        "dither": dither,
        "cleanup": cleanup,
        "pixel_size": pixel_size,
        "png_size": png_size,
        "raster_size": raster_size,
        "workers": workers,
        "retries": retries,
        "only_glob": only_glob,
        "skip_existing": skip_existing,
        "palette_path": str(palette_path),
    }
    print(_styled("\nRun configuration:", _Ansi.bold, _Ansi.magenta))
    print(json.dumps(summary_preview, indent=2))

    if _contains_svg(input_path) and not cairosvg_available():
        print(
            _styled(
                "CairoSVG runtime unavailable. Install cairo (example: brew install cairo) before SVG conversion.",
                _Ansi.red,
            )
        )
        return 2

    if not _prompt_yes_no("Start conversion now?", default_yes=True):
        print(_styled("Canceled.", _Ansi.yellow))
        return 0

    layout = build_output_layout(
        base_output=output_path.parent,
        mode="structured",
        run_name=output_path.name,
    )
    summary, results = convert_batch(
        input_dir=input_path,
        output_dir=layout.outputs,
        config=config,
        palette_path=palette_path,
        workers=workers,
        only_glob=only_glob,
        skip_existing=skip_existing,
        retries=retries,
        output_format=output_format,
        style=style,
        stroke=stroke,
        dither=dither,
        cleanup=cleanup,
    )
    report_json = write_convert_report(layout.reports, summary, results)
    report_md = write_convert_summary_markdown(
        report_dir=layout.reports,
        summary=summary,
        input_path=input_path,
        output_path=layout.outputs,
        output_format=output_format,
    )
    manifest_json = write_outputs_manifest(
        manifest_dir=layout.manifests,
        input_path=input_path,
        output_path=layout.outputs,
        output_format=output_format,
        summary=summary,
        results=results,
    )

    convert_payload = {"summary": summary, "results_count": len(results)}
    print(_styled("\nConversion result:", _Ansi.bold, _Ansi.green))
    print(json.dumps(convert_payload, indent=2))
    print(_styled(f"Report JSON: {report_json}", _Ansi.dim))
    print(_styled(f"Report MD:   {report_md}", _Ansi.dim))
    print(_styled(f"Manifest:    {manifest_json}", _Ansi.dim))

    if output_format == "png" and _prompt_yes_no("Run QA now?", default_yes=True):
        report_dir = layout.reports / "qa"
        qa_result = run_qa(
            input_dir=layout.outputs,
            report_dir=report_dir,
            config=config,
            palette_path=palette_path,
            sample_list_path=None,
            expected_size=png_size,
        )
        print(_styled("\nQA report:", _Ansi.bold, _Ansi.green))
        print(json.dumps(qa_result["payload"]["summary"], indent=2))
        print(_styled(f"QA JSON: {qa_result['json_report']}", _Ansi.dim))
        print(_styled(f"QA MD:   {qa_result['md_report']}", _Ansi.dim))

    print(_styled(f"\nDone. Run folder: {layout.root}", _Ansi.bold, _Ansi.cyan))
    return 0 if summary["failed"] == 0 else 1
