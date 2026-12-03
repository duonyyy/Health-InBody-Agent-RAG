"""Importer input cannot depend on the package installation directory."""
import pytest

from bodywise_agent.pipelines.import_data import parse_args


def test_cli_requires_explicit_input_before_import():
    with pytest.raises(SystemExit) as error:
        parse_args(["--dry-run"])
    assert error.value.code == 2


def test_explicit_input_is_preserved(tmp_path):
    source = tmp_path / "synthetic.jsonl"
    assert parse_args(["--data-file", str(source), "--dry-run"]).data_file == source
