# Pixel 8-bit Emoji Maker

![Dakkah Logo](Dakkah%20logo.svg)

Pixel 8-bit Emoji Maker is a CLI toolkit by **Dakkah** for converting emoji assets (SVG or raster inputs) into stylized 8-bit outputs for product UI, icon packs, and design systems.

## Why this project
- Built to power icon workflows in Dakkah products.
- Open-sourced as a community contribution.
- Designed to be portable: no machine-specific paths required.

## Features
- Convert one file or full folders.
- Output PNG or SVG pixel art.
- Style presets: `clean`, `balanced`, `retro`.
- Optional outline, dithering, and artifact cleanup controls.
- QA checks for generated PNG datasets.
- Structured run outputs with reports and manifests.

## Requirements
- Python `3.11+`
- Cairo system libraries for SVG rasterization paths.

macOS example:
```bash
brew install cairo
```

## Quick Start
1. Install dependencies:
```bash
uv sync
```

2. Create local scaffold files (`config/default.yaml`, `palettes/retro64.json`, `runs/`):
```bash
uv run emoji8bit init
```

3. Convert assets:
```bash
uv run emoji8bit convert \
  --input <input-folder-or-file> \
  --output runs \
  --format svg
```

If you are running from this repository and want to try bundled sample assets, use:
`--input external/twemoji/assets/svg`.

4. Run QA on generated PNGs:
```bash
uv run emoji8bit qa \
  --input runs/<run-folder>/outputs \
  --report runs/<run-folder>/reports/qa \
  --expected-size 192
```

## Output Layout
`convert` uses a structured output layout by default:

```text
runs/
  run-YYYYMMDD-HHMMSS/
    outputs/      # generated svg/png files
    reports/      # convert-report.json + convert-summary.md
    manifests/    # outputs-manifest.json
```

If you need legacy single-folder behavior:
```bash
uv run emoji8bit convert ... --layout flat
```

## Before and After Examples
| Source | 8-bit Output |
|---|---|
| ![Twemoji Gamepad](docs/examples/before/gamepad-twemoji.svg) | ![8-bit Gamepad](docs/examples/after/gamepad-8bit.svg) |
| ![Twemoji Grin](docs/examples/before/grin-twemoji.svg) | ![8-bit Grin](docs/examples/after/grin-8bit.svg) |

## CLI Commands
- `emoji8bit init`: bootstrap config and palette files in your workspace.
- `emoji8bit convert`: run conversion pipeline with style and output controls.
- `emoji8bit qa`: validate generated PNG datasets.
- `emoji8bit palette`: extract top colors from an image.
- `emoji8bit interactive`: launch menu-based guided workflow.

## Project Structure
```text
src/emoji8bit/          # core package
config/                 # repository config templates
palettes/               # repository palette templates
docs/examples/          # README visual examples
external/               # third-party source assets
emojis-converted/       # generated/released dataset artifacts
tests/                  # test suite
scripts/                # utility scripts
```

## Data and Attribution
This repository includes third-party emoji assets under `external/` and generated outputs under `emojis-converted/`.

Attribution and license details:
- `THIRD_PARTY_NOTICES.md`
- `external/UPSTREAM_SOURCES.md`

## Contributing
See `CONTRIBUTING.md`.

## License
Project code is licensed under MIT (`LICENSE`).
