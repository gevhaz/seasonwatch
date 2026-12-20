import pytest

from seasonwatch.cli import (
    AddSeries,
    CheckForNewSeasons,
    Command,
    ConfigureToken,
    ListSeries,
    RemoveSeries,
    StepUpSeries,
    parse_command,
)


@pytest.mark.parametrize(
    "command_line_arguments, expected_command",
    [
        ([], CheckForNewSeasons()),
        (["configure"], ConfigureToken()),
        (["tv", "add"], AddSeries()),
        (["tv", "remove"], RemoveSeries()),
        (["tv", "step-up"], StepUpSeries()),
        (["tv", "list"], ListSeries()),
    ],
)
def test_parse_command(
    command_line_arguments: list[str], expected_command: Command
) -> None:
    assert parse_command(command_line_arguments) == expected_command


@pytest.mark.parametrize(
    "command_line_arguments", [["films"], ["tv"], ["tv", "--add"], ["tv", "add", "x"]]
)
def test_parse_command_exits_on_invalid_arguments(
    command_line_arguments: list[str],
) -> None:
    with pytest.raises(SystemExit):
        parse_command(command_line_arguments)
