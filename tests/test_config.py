from pathlib import Path

import pytest

from seasonwatch.config import TOKENS_SECTION, load_configuration
from seasonwatch.constants import Constants


def test_load_configuration_adds_tokens_section_only_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config_path = tmp_path / "seasonwatchrc"
    config_path.write_text("# My settings\n[Other]\nkey = value")
    monkeypatch.setattr(Constants, "CONFIG_DIRECTORY", tmp_path)
    monkeypatch.setattr(Constants, "CONFIG_PATH", config_path)

    load_configuration()
    configuration_on_second_run = load_configuration()

    assert configuration_on_second_run.sections() == ["Other", TOKENS_SECTION]
    assert config_path.read_text().startswith("# My settings\n")
