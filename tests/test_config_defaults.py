from __future__ import annotations

from pathlib import Path

from emoji8bit.config import DEFAULT_CONFIG_ENV_VAR, get_default_config_path


def test_default_config_path_uses_env(monkeypatch, tmp_path: Path) -> None:
    config_path = tmp_path / "custom.yaml"
    config_path.write_text("output_size: 32\n", encoding="utf-8")
    monkeypatch.setenv(DEFAULT_CONFIG_ENV_VAR, str(config_path))
    assert get_default_config_path() == config_path.resolve()


def test_default_config_path_falls_back_to_builtin(monkeypatch) -> None:
    monkeypatch.delenv(DEFAULT_CONFIG_ENV_VAR, raising=False)
    assert get_default_config_path().name == "default.yaml"
