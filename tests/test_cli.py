import pytest

from seasonwatch.cli import (
    CheckForNewSeasons,
    Command,
    ConfigureToken,
    TvAction,
    WorkWithTvShows,
    parse_command,
)


@pytest.mark.parametrize(
    "command_line_arguments, expected_command",
    [
        ([], CheckForNewSeasons()),
        (["configure"], ConfigureToken()),
        (["tv"], WorkWithTvShows(tv_actions=())),
        (["tv", "--list"], WorkWithTvShows(tv_actions=(TvAction.LIST,))),
        (
            ["tv", "-l", "-s", "-r", "-a"],
            WorkWithTvShows(
                tv_actions=(
                    TvAction.ADD,
                    TvAction.REMOVE,
                    TvAction.STEP_UP,
                    TvAction.LIST,
                )
            ),
        ),
    ],
)
def test_parse_command(
    command_line_arguments: list[str], expected_command: Command
) -> None:
    assert parse_command(command_line_arguments) == expected_command


def test_parse_command_exits_on_unknown_subcommand() -> None:
    with pytest.raises(SystemExit):
        parse_command(["films"])
