"""Parsing the command line into the command to run."""

from argparse import ArgumentParser
from dataclasses import dataclass
from enum import Enum, auto


class TvAction(Enum):
    """Something that ``seasonwatch tv`` does with the stored TV shows."""

    ADD = auto()
    REMOVE = auto()
    STEP_UP = auto()
    LIST = auto()


@dataclass(frozen=True)
class CheckForNewSeasons:
    """Check the stored TV shows for new seasons: ``seasonwatch``."""


@dataclass(frozen=True)
class ConfigureToken:
    """Ask for and store the TMDB token: ``seasonwatch configure``."""


@dataclass(frozen=True)
class WorkWithTvShows:
    """Work with the stored TV shows: ``seasonwatch tv``."""

    # In the order that they are to be done, which is always the order
    # of TvAction, whatever the order of the options.
    tv_actions: tuple[TvAction, ...]


Command = CheckForNewSeasons | ConfigureToken | WorkWithTvShows


def parse_command(command_line_arguments: list[str]) -> Command:
    """Parse the arguments after the program name, e.g. ["tv", "--add"].

    Exits with a usage message if the arguments aren't valid, as
    argparse does.
    """
    parser = ArgumentParser(prog="Seasonwatch")

    subparsers = parser.add_subparsers(dest="subcommand")

    tv = subparsers.add_parser(
        "tv",
        help="Subcommand for working with TV shows",
    )

    subparsers.add_parser(
        "configure",
        help="Configure Seasonwatch for use",
    )

    tv.add_argument(
        "-r",
        "--remove",
        help="Interactively remove a TV show",
        action="store_true",
    )

    tv.add_argument(
        "-s",
        "--step-up",
        help="Step up last watched season number of TV shows",
        action="store_true",
    )

    tv.add_argument(
        "-a",
        "--add",
        help="Add tv-shows",
        action="store_true",
    )

    tv.add_argument(
        "-l",
        "--list",
        help="List stored tv-shows",
        action="store_true",
    )

    arguments = parser.parse_args(command_line_arguments)

    if arguments.subcommand == "configure":
        return ConfigureToken()
    if arguments.subcommand is None:
        return CheckForNewSeasons()

    is_requested = {
        TvAction.ADD: arguments.add,
        TvAction.REMOVE: arguments.remove,
        TvAction.STEP_UP: arguments.step_up,
        TvAction.LIST: arguments.list,
    }
    requested_tv_actions = []
    for tv_action in TvAction:
        if is_requested[tv_action]:
            requested_tv_actions.append(tv_action)
    return WorkWithTvShows(tv_actions=tuple(requested_tv_actions))
