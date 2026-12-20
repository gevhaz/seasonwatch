"""Parsing the command line into the command to run."""

from argparse import ArgumentParser
from dataclasses import dataclass


@dataclass(frozen=True)
class CheckForNewSeasons:
    """Check the stored TV shows for new seasons: ``seasonwatch``."""


@dataclass(frozen=True)
class ConfigureToken:
    """Ask for and store the TMDB token: ``seasonwatch configure``."""


@dataclass(frozen=True)
class AddSeries:
    """Ask for TV shows and store them: ``seasonwatch tv add``."""


@dataclass(frozen=True)
class RemoveSeries:
    """Ask which TV shows to remove: ``seasonwatch tv remove``."""


@dataclass(frozen=True)
class StepUpSeries:
    """Ask which TV shows to step up: ``seasonwatch tv step-up``."""


@dataclass(frozen=True)
class ListSeries:
    """Show the stored TV shows: ``seasonwatch tv list``."""


Command = (
    CheckForNewSeasons
    | ConfigureToken
    | AddSeries
    | RemoveSeries
    | StepUpSeries
    | ListSeries
)


def parse_command(command_line_arguments: list[str]) -> Command:
    """Parse the arguments after the program name, e.g. ["tv", "add"].

    Exits with a usage message if the arguments aren't valid, as
    argparse does.
    """
    parser = ArgumentParser(prog="seasonwatch")
    # Each parser sets the command that it stands for, and the deepest
    # one that is given wins.
    parser.set_defaults(command=CheckForNewSeasons())
    subparsers = parser.add_subparsers()

    configure_parser = subparsers.add_parser(
        "configure", help="Configure Seasonwatch for use"
    )
    configure_parser.set_defaults(command=ConfigureToken())

    tv_parser = subparsers.add_parser("tv", help="Work with the stored TV shows")
    tv_subparsers = tv_parser.add_subparsers(metavar="action", required=True)
    add_parser = tv_subparsers.add_parser("add", help="Add TV shows")
    add_parser.set_defaults(command=AddSeries())
    remove_parser = tv_subparsers.add_parser("remove", help="Remove TV shows")
    remove_parser.set_defaults(command=RemoveSeries())
    step_up_parser = tv_subparsers.add_parser(
        "step-up", help="Increase the last watched season of TV shows by one"
    )
    step_up_parser.set_defaults(command=StepUpSeries())
    list_parser = tv_subparsers.add_parser("list", help="List the stored TV shows")
    list_parser.set_defaults(command=ListSeries())

    arguments = parser.parse_args(command_line_arguments)
    command: Command = arguments.command
    return command
