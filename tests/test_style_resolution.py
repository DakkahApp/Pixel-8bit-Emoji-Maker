from __future__ import annotations

from emoji8bit.config import (
    ArtifactCleanupConfig,
    ConvertConfig,
    DitherConfig,
    OutlineConfig,
    StyleConfig,
)
from emoji8bit.pipeline import resolve_effective_options


def test_style_resolution_cli_precedence_over_style_defaults() -> None:
    config = ConvertConfig(
        outline=OutlineConfig(enabled=True, dilate_px_at_raster=3),
        dither=DitherConfig(enabled=True, strength=0.2),
        style=StyleConfig(default="retro"),
    )
    settings = resolve_effective_options(
        config=config,
        style="balanced",
        stroke="off",
        dither="auto",
        cleanup="auto",
    )

    assert settings["style"] == "balanced"
    assert settings["stroke_effective"] == "off"
    assert settings["dither_effective"] == "on"
    assert settings["dither_strength"] == 0.04
    assert settings["cleanup_effective"] == "medium"


def test_style_resolution_cli_enables_dither_using_config_strength() -> None:
    config = ConvertConfig(
        dither=DitherConfig(enabled=True, strength=0.17),
        style=StyleConfig(default="clean"),
        artifact_cleanup=ArtifactCleanupConfig(enabled=True, max_island_px=2, dominance_ratio=0.8),
    )
    settings = resolve_effective_options(
        config=config,
        style="clean",
        stroke="auto",
        dither="on",
        cleanup="aggressive",
    )

    assert settings["stroke_effective"] == "off"
    assert settings["dither_effective"] == "on"
    assert settings["dither_strength"] == 0.17
    assert settings["cleanup_effective"] == "aggressive"
    assert settings["cleanup_max_island_px"] == 3
    assert settings["cleanup_dominance_ratio"] == 0.65

