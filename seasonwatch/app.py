"""The entry point of the command-line application."""

import sys
from argparse import Namespace
from configparser import ConfigParser
from datetime import date

from colorama import init
from requests import Session

from seasonwatch import series_menu, sql
from seasonwatch.checking import check_for_new_seasons
from seasonwatch.cli import parse_arguments
from seasonwatch.config import load_configuration, read_tmdb_token, store_tmdb_token
from seasonwatch.constants import Constants
from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.presentation import format_series_table
from seasonwatch.report import report_season_checks
from seasonwatch.season_status import CheckFailed
from seasonwatch.sql import SeriesLibrary
from seasonwatch.tmdb import check_token, create_session

init(autoreset=True)


def configure_tmdb_token(configuration: ConfigParser) -> int:
    """Ask the user for a TMDB token, test it and store it.

    Returns the exit status.

    :raises SeasonwatchException: If the token doesn't work.
    """
    new_tmdb_token = input("TMDB API Read Access Token: ")
    print("Testing token...")
    check_token(new_tmdb_token)
    print("Token is valid!")

    overwrite_config = input("Write new config file, losing all comments? (Y/n): ")
    if overwrite_config == "n" or overwrite_config == "N":
        print(
            f"Please manually update '{Constants.CONFIG_PATH}' with 'tmdb_token' "
            "under [Tokens]"
        )
        return 0
    store_tmdb_token(configuration, new_tmdb_token)
    print("Successfully set TMDB token!")
    return 0


def create_configured_tmdb_session(configuration: ConfigParser) -> Session:
    """Return a TMDB session that uses the configured token.

    :raises SeasonwatchException: If no token is configured.
    """
    tmdb_token = read_tmdb_token(configuration)
    if tmdb_token is None:
        raise SeasonwatchException(
            "You need to set a TMDB token. Run 'seasonwatch configure'"
        )
    return create_session(tmdb_token)


def manage_series(
    arguments: Namespace, library: SeriesLibrary, configuration: ConfigParser
) -> int:
    """Run the actions of the ``tv`` subcommand that the arguments ask for.

    Returns the exit status.

    :raises SeasonwatchException: If the user enters something that
        the menus can't use, or adding a show needs TMDB and that fails.
    """
    if arguments.add:
        tmdb_session = create_configured_tmdb_session(configuration)
        series_menu.add_series(library, tmdb_session)
    if arguments.remove:
        series_menu.remove_series(library)
    if arguments.step_up:
        series_menu.step_up_series(library)
    if arguments.list_shows:
        all_series = library.read_all_series()
        print(format_series_table(all_series))
    return 0


def check_series(library: SeriesLibrary, configuration: ConfigParser) -> int:
    """Check all series for new seasons and tell the user the result.

    Returns the exit status, which is 1 if any series couldn't be checked.

    :raises SeasonwatchException: If no TMDB token is configured, or
        TMDB can't be reached.
    """
    tmdb_session = create_configured_tmdb_session(configuration)
    all_series = library.read_all_series()
    today = date.today()
    season_checks = check_for_new_seasons(all_series, tmdb_session, today)

    report_season_checks(season_checks)

    for season_check in season_checks:
        if isinstance(season_check.status, CheckFailed):
            return 1
    return 0


def run_subcommand(arguments: Namespace) -> int:
    """Run the subcommand that the arguments ask for and return the exit status.

    :raises SeasonwatchException: If the subcommand can't be completed.
    """
    configuration = load_configuration()
    if arguments.subparser_name == "configure":
        return configure_tmdb_token(configuration)

    # The database is only touched by the subcommands that use it, and
    # only after the arguments are known to be valid.
    old_database_path = sql.move_database_from_old_location(sql.DATABASE_PATH)
    if old_database_path is not None:
        print(f"Moved the database from {old_database_path} to {sql.DATABASE_PATH}")
    sql.backup_database(sql.DATABASE_PATH)
    connection = sql.open_database(sql.DATABASE_PATH)
    library = SeriesLibrary(connection)
    try:
        if arguments.subparser_name == "tv":
            return manage_series(arguments, library, configuration)
        return check_series(library, configuration)
    finally:
        connection.close()


def main() -> int:
    """Run the application and return its exit status.

    This is the one place that turns an error into a message for the
    user and a failing exit status. Quitting with Ctrl-C or Ctrl-D, e.g.
    at a prompt, exits with status 130 or 1 without a traceback.
    """
    arguments = parse_arguments()
    try:
        return run_subcommand(arguments)
    except SeasonwatchException as error:
        print(error, file=sys.stderr)
        return 1
    # Each change to the database is its own transaction, which apsw
    # rolls back if it is interrupted, so the database stays consistent.
    except KeyboardInterrupt:
        # End the line that the terminal echoed ^C on. 130 is 128 plus
        # the number of SIGINT, which shells use for a process that
        # Ctrl-C stopped.
        print(file=sys.stderr)
        return 130
    except EOFError:
        # input() raises it when Ctrl-D ends the input.
        print(file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
