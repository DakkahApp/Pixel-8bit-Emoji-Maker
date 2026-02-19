from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class OutputLayout:
    mode: str
    root: Path
    outputs: Path
    reports: Path
    manifests: Path


def default_run_name(prefix: str = "run") -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{prefix}-{stamp}"


def build_output_layout(
    base_output: Path,
    mode: str = "structured",
    run_name: str | None = None,
) -> OutputLayout:
    resolved_base = base_output.resolve()
    if mode == "flat":
        return OutputLayout(
            mode=mode,
            root=resolved_base,
            outputs=resolved_base,
            reports=resolved_base,
            manifests=resolved_base,
        )

    if mode != "structured":
        raise ValueError(f"Unsupported output layout mode: {mode!r}")

    final_run_name = (run_name or "").strip() or default_run_name()
    run_root = resolved_base / final_run_name
    return OutputLayout(
        mode=mode,
        root=run_root,
        outputs=run_root / "outputs",
        reports=run_root / "reports",
        manifests=run_root / "manifests",
    )
