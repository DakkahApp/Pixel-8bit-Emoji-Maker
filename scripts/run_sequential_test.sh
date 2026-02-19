#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT_DIR="${1:-"$ROOT_DIR/external/twemoji/assets/svg"}"
RUNS_DIR="${2:-"$ROOT_DIR/runs"}"
CONFIG_PATH="${3:-"$ROOT_DIR/config/default.yaml"}"
OUTPUT_FORMAT="${4:-png}"
PIXEL_SIZE="${5:-48}"
PNG_SIZE="${6:-192}"

# Help cairosvg/cairocffi locate Homebrew cairo on macOS.
if [[ -d "/opt/homebrew/lib" ]]; then
  export DYLD_FALLBACK_LIBRARY_PATH="/opt/homebrew/lib:${DYLD_FALLBACK_LIBRARY_PATH:-}"
fi

if [[ ! -d "$INPUT_DIR" ]]; then
  echo "Input directory not found: $INPUT_DIR" >&2
  exit 2
fi

mkdir -p "$RUNS_DIR"

LAST_RUN_NUM="$(
  find "$RUNS_DIR" -mindepth 1 -maxdepth 1 -type d -name 'run-*' \
    | sed -E 's|.*/run-([0-9]+)$|\1|' \
    | sort -n \
    | tail -1
)"
if [[ -z "${LAST_RUN_NUM:-}" ]]; then
  LAST_RUN_NUM=0
fi

NEXT_RUN_NUM=$((10#$LAST_RUN_NUM + 1))
RUN_NAME="$(printf "run-%04d" "$NEXT_RUN_NUM")"
RUN_DIR="$RUNS_DIR/$RUN_NAME"
OUTPUT_DIR="$RUN_DIR/output"
QA_DIR="$RUN_DIR/qa"
EXPECTED_LIST="$RUN_DIR/expected.txt"

mkdir -p "$OUTPUT_DIR" "$QA_DIR"

find "$INPUT_DIR" -type f -name '*.svg' -print \
  | sed -E 's|.*/||; s|\.svg$||' \
  | sort > "$EXPECTED_LIST"

set +e
emoji8bit convert \
  --input "$INPUT_DIR" \
  --output "$OUTPUT_DIR" \
  --layout flat \
  --config "$CONFIG_PATH" \
  --workers 1 \
  --format "$OUTPUT_FORMAT" \
  --pixel-size "$PIXEL_SIZE" \
  --png-size "$PNG_SIZE"
CONVERT_EXIT=$?
QA_EXIT=0

QA_NOTE=""
if [[ $CONVERT_EXIT -eq 0 && "$OUTPUT_FORMAT" == "png" ]]; then
  emoji8bit qa \
    --input "$OUTPUT_DIR" \
    --report "$QA_DIR" \
    --config "$CONFIG_PATH" \
    --expected-size "$PNG_SIZE" \
    --sample-list "$EXPECTED_LIST"
  QA_EXIT=$?
elif [[ $CONVERT_EXIT -ne 0 ]]; then
  QA_EXIT=99
else
  QA_NOTE="QA skipped (output format is $OUTPUT_FORMAT)"
fi
set -e

echo "Run folder: $RUN_DIR"
echo "Output folder: $OUTPUT_DIR"
echo "QA folder: $QA_DIR"
echo "Convert exit code: $CONVERT_EXIT"
echo "QA exit code: $QA_EXIT"
echo "Convert report: $OUTPUT_DIR/convert-report.json"
echo "QA report: $QA_DIR/qa-report.json"
if [[ -n "$QA_NOTE" ]]; then
  echo "$QA_NOTE"
fi
echo "Format: $OUTPUT_FORMAT"
echo "Pixel size: $PIXEL_SIZE"
echo "Render/PNG size: $PNG_SIZE"

if [[ $CONVERT_EXIT -ne 0 ]]; then
  exit $CONVERT_EXIT
fi
if [[ $QA_EXIT -ne 0 ]]; then
  exit $QA_EXIT
fi
