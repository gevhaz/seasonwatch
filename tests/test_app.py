from pathlib import Path

import pytest

from seasonwatch import app
from seasonwatch.constants import Constants


@pytest.mark.parametrize(
    "quitting_exception, expected_exit_status",
    [(KeyboardInterrupt, 130), (EOFError, 1)],
)
def test_main_exits_without_traceback_when_user_quits_at_prompt(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    quitting_exception: type[BaseException],
    expected_exit_status: int,
) -> None:
    def raise_quitting_exception(prompt: str) -> str:
        raise quitting_exception

    monkeypatch.setattr(Constants, "CONFIG_DIRECTORY", tmp_path)
    monkeypatch.setattr(Constants, "CONFIG_PATH", tmp_path / "seasonwatchrc")
    monkeypatch.setattr("sys.argv", ["seasonwatch", "configure"])
    monkeypatch.setattr("builtins.input", raise_quitting_exception)

    assert app.main() == expected_exit_status
