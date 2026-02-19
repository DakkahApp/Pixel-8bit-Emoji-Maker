from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG_ENV_VAR = "EMOJI8BIT_CONFIG"
_PACKAGE_ROOT = Path(__file__).resolve().parent
_BUILTIN_CONFIG_PATH = _PACKAGE_ROOT / "resources" / "default.yaml"


@dataclass(frozen=True)
class OutlineConfig:
    enabled: bool = True
    method: str = "alpha_edge_dilate"
    color: str = "#222222"
    dilate_px_at_raster: int = 2


@dataclass(frozen=True)
class QuantizationConfig:
    palette_file: str = "palettes/retro64.json"
    color_space: str = "lab"


@dataclass(frozen=True)
class DitherConfig:
    enabled: bool = True
    method: str = "bayer4"
    strength: float = 0.10


@dataclass(frozen=True)
class StyleConfig:
    default: str = "clean"


@dataclass(frozen=True)
class ArtifactCleanupConfig:
    enabled: bool = True
    max_island_px: int = 2
    dominance_ratio: float = 0.80
    protect_dark_details: bool = True
    dark_luma_threshold: int = 48


@dataclass(frozen=True)
class QaConfig:
    fail_on: tuple[str, ...] = (
        "dimension_mismatch",
        "alpha_background_nonzero",
        "color_count_exceeds_palette",
    )


@dataclass(frozen=True)
class ConvertConfig:
    raster_size: int = 512
    output_size: int = 48
    png_size: int = 192
    outline: OutlineConfig = field(default_factory=OutlineConfig)
    quantization: QuantizationConfig = field(default_factory=QuantizationConfig)
    dither: DitherConfig = field(default_factory=DitherConfig)
    style: StyleConfig = field(default_factory=StyleConfig)
    artifact_cleanup: ArtifactCleanupConfig = field(default_factory=ArtifactCleanupConfig)
    qa: QaConfig = field(default_factory=QaConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConvertConfig":
        outline = OutlineConfig(**data.get("outline", {}))
        quantization = QuantizationConfig(**data.get("quantization", {}))
        dither = DitherConfig(**data.get("dither", {}))
        style = StyleConfig(**data.get("style", {}))
        artifact_cleanup = ArtifactCleanupConfig(**data.get("artifact_cleanup", {}))
        qa_dict = data.get("qa", {})
        fail_on = tuple(qa_dict.get("fail_on", QaConfig().fail_on))
        qa = QaConfig(fail_on=fail_on)
        return cls(
            raster_size=int(data.get("raster_size", 512)),
            output_size=int(data.get("output_size", 48)),
            png_size=int(data.get("png_size", 192)),
            outline=outline,
            quantization=quantization,
            dither=dither,
            style=style,
            artifact_cleanup=artifact_cleanup,
            qa=qa,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def get_builtin_config_path() -> Path:
    return _BUILTIN_CONFIG_PATH.resolve()


def get_default_config_path() -> Path:
    env_value = os.getenv(DEFAULT_CONFIG_ENV_VAR, "").strip()
    if env_value:
        return Path(env_value).expanduser().resolve()
    return get_builtin_config_path()


def load_config(config_path: Path | None = None) -> tuple[ConvertConfig, Path]:
    resolved_path = config_path or get_default_config_path()
    resolved_path = resolved_path.expanduser().resolve()
    if not resolved_path.exists():
        raise FileNotFoundError(
            f"Config not found at {resolved_path}. "
            f"Pass --config, set {DEFAULT_CONFIG_ENV_VAR}, or run `emoji8bit init`."
        )

    with resolved_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    if not isinstance(data, dict):
        raise ValueError("Config root must be a mapping/dictionary.")
    return ConvertConfig.from_dict(data), resolved_path


def resolve_palette_path(config_path: Path, palette_file: str) -> Path:
    palette = Path(palette_file)
    if palette.is_absolute():
        return palette

    config_relative = config_path.parent / palette
    if config_relative.exists():
        return config_relative.resolve()

    cwd_candidate = Path.cwd() / palette
    if cwd_candidate.exists():
        return cwd_candidate.resolve()

    return config_relative.resolve()
