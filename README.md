<p align="center">
  <img src="Dakkah%20logo.svg" alt="Dakkah Logo" width="150" />
</p>

<h1 align="center">Pixel 8-bit Emoji Maker</h1>

<p align="center"><strong>Convert emoji assets into crisp 8-bit icon sets for apps, websites, and design systems.</strong></p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-22C55E" />
  <img alt="CLI" src="https://img.shields.io/badge/Interface-CLI-F59E0B" />
  <img alt="Maintained by Dakkah" src="https://img.shields.io/badge/Maintained%20By-Dakkah-0EA5E9" />
</p>

Built by **Dakkah**, open-sourced for the community.

## Showcase
| Original Emoji | 8-bit Output |
|---|---|
| ![Twemoji Gamepad](docs/examples/before/gamepad-twemoji.svg) | ![8-bit Gamepad](docs/examples/after/gamepad-8bit.svg) |
| ![Twemoji Grin](docs/examples/before/grin-twemoji.svg) | ![8-bit Grin](docs/examples/after/grin-8bit.svg) |

## Starter (2 minutes)
```bash
uv sync
uv run emoji8bit init
uv run emoji8bit convert --input <input-folder-or-file> --output runs --format svg
```

If you want a quick demo from this repository:
```bash
uv run emoji8bit convert --input external/twemoji/assets/svg --output runs --format svg
```

Run QA for PNG outputs:
```bash
uv run emoji8bit qa --input runs/<run-folder>/outputs --report runs/<run-folder>/reports/qa --expected-size 192
```

## Visual Presets
- ![Clean](https://img.shields.io/badge/Clean-Flat%20%26%20Sharp-38BDF8) `clean`
- ![Balanced](https://img.shields.io/badge/Balanced-Default%20Look-22C55E) `balanced`
- ![Retro](https://img.shields.io/badge/Retro-Textured%20Pixel%20Style-F97316) `retro`

## Features
- Convert single files or full folders.
- Output `PNG` or `SVG`.
- Controls for outline, dithering, and artifact cleanup.
- Structured run folders with reports and manifests.
- QA validation for generated PNG sets.

## Output Layout
By default, `convert` writes structured runs:

```text
runs/
  run-YYYYMMDD-HHMMSS/
    outputs/      # generated svg/png files
    reports/      # convert-report.json + convert-summary.md
    manifests/    # outputs-manifest.json
```

For legacy single-folder output:
```bash
uv run emoji8bit convert ... --layout flat
```

## CLI Commands
- `emoji8bit init` bootstrap config and palette files in your workspace.
- `emoji8bit convert` run conversion with style and output controls.
- `emoji8bit qa` validate generated PNG datasets.
- `emoji8bit palette` extract top colors from an image.
- `emoji8bit interactive` launch guided interactive mode.

## Requirements
- Python `3.11+`
- Cairo system libraries for SVG rasterization

macOS:
```bash
brew install cairo
```

## Project Structure
```text
src/emoji8bit/          # core package
config/                 # repository config templates
palettes/               # repository palette templates
docs/examples/          # README showcase assets
external/               # third-party source assets
emojis-converted/       # generated/released dataset artifacts
tests/                  # test suite
scripts/                # utility scripts
```

## Data and Attribution
This repository includes third-party emoji assets under `external/` and generated outputs under `emojis-converted/`.

See:
- `THIRD_PARTY_NOTICES.md`
- `external/UPSTREAM_SOURCES.md`

## Contributing
See `CONTRIBUTING.md`.

## License
MIT (`LICENSE`).
