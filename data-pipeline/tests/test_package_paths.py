"""Installed pipeline paths require operator-selected data roots."""
import pytest

from data_pipeline import config


def test_installed_package_without_explicit_root_cannot_start_work(monkeypatch, tmp_path):
    monkeypatch.delenv("DATA_PIPELINE_ROOT", raising=False)
    monkeypatch.setattr(config, "_SOURCE_ROOT", tmp_path)
    with pytest.raises(ValueError, match="Set DATA_PIPELINE_ROOT"):
        config.require_data_root()


def test_explicit_existing_root_is_accepted(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_PIPELINE_ROOT", str(tmp_path))
    monkeypatch.setattr(config, "DATA_PIPELINE_ROOT", tmp_path)
    config.require_data_root()
