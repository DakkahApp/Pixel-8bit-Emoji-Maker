from __future__ import annotations

import argparse
import json
import os
import shutil
from dataclasses import replace
from pathlib import Path

from emoji8bit.config import (
    DEFAULT_CONFIG_ENV_VAR,
    get_builtin_config_path,
    load_config,
    resolve_palette_path,
)
from emoji8bit.interactive import run_interactive_menu
from emoji8bit.layout import build_output_layout
from emoji8bit.pipeline import (
    convert_batch,
    write_convert_report,
    write_convert_summary_markdown,
    write_outputs_manifest,
)
from emoji8bit.qa import run_qa
from emoji8bit.quantize import extract_palette_from_image
from emoji8bit.rasterize import cairosvg_available


def _default_workers() -> int:
    cpus = os.cpu_count() or 2
    return max(1, cpus - 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="emoji8bit",
        description=(
            "Convert emoji assets to stylized pixel-art outputs, generate run manifests, "
            "and run QA checks."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    convert = subparsers.add_parser("convert", help="Convert supported image sources to pixel-art outputs.")
    convert.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Input file or folder (svg/png/jpg/jpeg/webp/bmp/gif).",
    )
    convert.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Output path. For structured layout this is a parent directory that contains run folders.",
    )
    convert.add_argument(
        "--config",
        type=Path,
        help=(
            f"YAML config path. If omitted, uses built-in defaults or {DEFAULT_CONFIG_ENV_VAR} "
            "when that environment variable is set."
        ),
    )
    convert.add_argument("--workers", type=int, default=_default_workers(), help="Worker processes.")
    convert.add_argument("--limit", type=int, help="Optional limit for number of files.")
    convert.add_argument("--only", type=str, help="Optional glob filter, e.g. '*1F60?.svg'.")
    convert.add_argument("--skip-existing", action="store_true", help="Skip files that already exist.")
    convert.add_argument("--retries", type=int, default=1, help="Retry failed files this many times.")
    convert.add_argument(
        "--style",
        choices=["clean", "balanced", "retro"],
        default=None,
        help="Quality profile. Defaults to config style.default (clean by default).",
    )
    convert.add_argument(
        "--stroke",
        choices=["auto", "on", "off"],
        default="auto",
        help="Toggle reinforced stroke behavior. Default resolves by style.",
    )
    convert.add_argument(
        "--dither",
        choices=["auto", "on", "off"],
        default="auto",
        help="Toggle dithering behavior. Default resolves by style.",
    )
    convert.add_argument(
        "--cleanup",
        choices=["auto", "off", "conservative", "medium", "aggressive"],
        default="auto",
        help="Post-quantization color-island cleanup level. Default resolves by style.",
    )
    convert.add_argument(
        "--format",
        choices=["svg", "png"],
        default="svg",
        help="Output format. Default is svg.",
    )
    convert.add_argument(
        "--pixel-size",
        type=int,
        help="Pixel grid size before final render size (higher means less pixelated).",
    )
    convert.add_argument(
        "--png-size",
        "--resolution",
        dest="png_size",
        type=int,
        help="Final width/height for PNG output and rendered SVG size.",
    )
    convert.add_argument(
        "--layout",
        choices=["structured", "flat"],
        default="structured",
        help="Output layout. structured creates run folders with outputs/reports/manifests.",
    )
    convert.add_argument(
        "--run-name",
        type=str,
        help="Optional run folder name when using structured layout.",
    )

    qa = subparsers.add_parser("qa", help="Run QA checks on generated PNG files.")
    qa.add_argument("--input", required=True, type=Path, help="Directory containing PNG outputs.")
    qa.add_argument("--report", required=True, type=Path, help="Report output directory.")
    qa.add_argument("--sample-list", type=Path, help="Optional txt list of expected filenames.")
    qa.add_argument("--config", type=Path, help="YAML config path.")
    qa.add_argument("--expected-size", type=int, help="Expected PNG width/height for QA checks.")

    palette = subparsers.add_parser("palette", help="Extract top colors from a reference image.")
    palette.add_argument("--extract-from", required=True, type=Path, help="Reference image path.")
    palette.add_argument("--output", required=True, type=Path, help="Output palette JSON path.")
    palette.add_argument("--colors", type=int, default=64, help="How many colors to extract.")

    init = subparsers.add_parser(
        "init",
        help="Create a portable project scaffold with config, palette, and runs directory.",
    )
    init.add_argument(
        "--path",
        type=Path,
        default=Path("."),
        help="Target directory for scaffold files. Defaults to current directory.",
    )
    init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing config/palette files when they already exist.",
    )

    subparsers.add_parser(
        "interactive",
        help="Launch an interactive studio menu for conversion and QA.",
    )
    return parser


def cmd_convert(args: argparse.Namespace) -> int:
    input_path = args.input.resolve()
    requires_cairo = (
        (input_path.is_file() and input_path.suffix.lower() == ".svg")
        or (input_path.is_dir() and any(p.suffix.lower() == ".svg" for p in input_path.rglob("*.svg")))
    )
    if requires_cairo and not cairosvg_available():
        print(
            "CairoSVG runtime is unavailable. Install Cairo system libraries "
            "(example on macOS: `brew install cairo`) and retry."
        )
        return 2

    config, config_path = load_config(args.config)
    if args.pixel_size is not None:
        config = replace(config, output_size=max(1, int(args.pixel_size)))
    if args.png_size is not None:
        config = replace(config, png_size=max(1, int(args.png_size)))

    palette_path = resolve_palette_path(config_path, config.quantization.palette_file)
    layout = build_output_layout(
        base_output=args.output.resolve(),
        mode=args.layout,
        run_name=args.run_name,
    )

    summary, results = convert_batch(
        input_dir=input_path,
        output_dir=layout.outputs,
        config=config,
        palette_path=palette_path,
        workers=args.workers,
        limit=args.limit,
        only_glob=args.only,
        skip_existing=args.skip_existing,
        retries=args.retries,
        output_format=args.format,
        style=args.style,
        stroke=args.stroke,
        dither=args.dither,
        cleanup=args.cleanup,
    )
    report = write_convert_report(layout.reports, summary, results)
    summary_md = write_convert_summary_markdown(
        report_dir=layout.reports,
        summary=summary,
        input_path=input_path,
        output_path=layout.outputs,
        output_format=args.format,
    )
    manifest = write_outputs_manifest(
        manifest_dir=layout.manifests,
        input_path=input_path,
        output_path=layout.outputs,
        output_format=args.format,
        summary=summary,
        results=results,
    )
    payload = {
        "summary": summary,
        "layout": {
            "mode": layout.mode,
            "root": str(layout.root),
            "outputs": str(layout.outputs),
            "reports": str(layout.reports),
            "manifests": str(layout.manifests),
        },
        "reports": {
            "json": str(report),
            "markdown": str(summary_md),
            "manifest": str(manifest),
        },
        "config_path": str(config_path),
        "palette_path": str(palette_path),
    }
    print(json.dumps(payload, indent=2))
    return 1 if summary["failed"] > 0 else 0


def _copy_with_force(source: Path, target: Path, force: bool) -> tuple[bool, bool]:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if not force:
            return False, False
        shutil.copy2(source, target)
        return True, True
    shutil.copy2(source, target)
    return True, False


def cmd_init(args: argparse.Namespace) -> int:
    root = args.path.resolve()
    builtin_config = get_builtin_config_path()
    builtin_palette = builtin_config.parent / "palettes" / "retro64.json"

    config_target = root / "config" / "default.yaml"
    palette_target = root / "palettes" / "retro64.json"
    runs_dir = root / "runs"
    examples_dir = root / "examples"

    created: list[str] = []
    overwritten: list[str] = []
    skipped: list[str] = []

    for source, target in [(builtin_config, config_target), (builtin_palette, palette_target)]:
        changed, was_overwrite = _copy_with_force(source, target, force=args.force)
        if changed and was_overwrite:
            overwritten.append(str(target))
        elif changed:
            created.append(str(target))
        else:
            skipped.append(str(target))

    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / ".gitkeep").touch(exist_ok=True)
    examples_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "root": str(root),
        "created": created,
        "overwritten": overwritten,
        "skipped": skipped,
        "next_steps": [
            f"emoji8bit convert --input <path-to-svg-or-images> --output {runs_dir} --config {config_target}",
            f"Set {DEFAULT_CONFIG_ENV_VAR}={config_target} to make this config the default.",
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


def cmd_qa(args: argparse.Namespace) -> int:
    config, config_path = load_config(args.config)
    palette_path = resolve_palette_path(config_path, config.quantization.palette_file)
    report = run_qa(
        input_dir=args.input.resolve(),
        report_dir=args.report.resolve(),
        config=config,
        palette_path=palette_path,
        sample_list_path=args.sample_list.resolve() if args.sample_list else None,
        expected_size=args.expected_size,
    )
    print(json.dumps(report, indent=2))
    failed = report["payload"]["summary"]["failed"]
    return 1 if failed > 0 else 0


def cmd_palette(args: argparse.Namespace) -> int:
    colors = extract_palette_from_image(
        image_path=args.extract_from.resolve(),
        output_path=args.output.resolve(),
        colors=args.colors,
    )
    print(json.dumps({"count": len(colors), "output": str(args.output.resolve())}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "convert":
        return cmd_convert(args)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "qa":
        return cmd_qa(args)
    if args.command == "palette":
        return cmd_palette(args)
    if args.command == "interactive":
        return run_interactive_menu()
    parser.error(f"Unsupported command: {args.command}")
    return 2
