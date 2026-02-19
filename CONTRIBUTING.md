# Contributing

## Development Setup
```bash
uv sync
uv run emoji8bit init
```

## Run Tests
```bash
PYTHONPATH=src uv run --no-project pytest -q
```

## Pull Request Notes
- Keep changes scoped and focused.
- Add or update tests when behavior changes.
- Preserve third-party attributions and licenses.
- Do not add large generated outputs unless required.
- Prefer portable paths and avoid machine-specific absolute paths.
