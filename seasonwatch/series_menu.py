"""Interactive commands for changing which shows are checked."""

import apsw

from seasonwatch import sql
from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series import Series


def parse_menu_selection(selection_text: str, number_of_choices: int) -> set[int]:
    """Parse comma-separated menu numbers, e.g. "0, 2," into {0, 2}.

    Spaces around a number and empty parts are ignored, so empty input
    selects nothing.

    :raises SeasonwatchException: If a part isn't a number, or isn't
        between 0 and `number_of_choices` - 1.
    """
    selected_indices: set[int] = set()
    for part in selection_text.split(","):
        stripped_part = part.strip()
        if stripped_part == "":
            continue
        try:
            index = int(stripped_part)
        except ValueError:
            raise SeasonwatchException(f"'{stripped_part}' isn't a number in the menu")
        if not 0 <= index < number_of_choices:
            raise SeasonwatchException(f"{index} isn't a number in the menu")
        selected_indices.add(index)
    return selected_indices


def step_up_series(connection: apsw.Connection) -> None:
    """Increase 'current season' of a TV show by 1."""
    all_series = sql.read_all_series(connection)
    for index, series in enumerate(all_series):
        print(f"[{index}] {series.title}")
    selection_text = input(
        "Select the shows you want to step up the current season of, separated by "
        "commas: "
    )
    selected_indices = parse_menu_selection(selection_text, len(all_series))

    for index in sorted(selected_indices):
        series = all_series[index]
        sql.step_up_series(connection, series.tmdb_id)
        print(f"Successfully stepped up '{series.title}'.")


def remove_series(connection: apsw.Connection) -> None:
    """Remove a TV show."""
    all_series = sql.read_all_series(connection)
    for index, series in enumerate(all_series):
        print(f"[{index}] {series.title}")
    selection_text = input("Select the shows you want to remove, separated by commas: ")
    selected_indices = parse_menu_selection(selection_text, len(all_series))

    for index in sorted(selected_indices):
        series = all_series[index]
        sql.remove_series(connection, series.tmdb_id)
        print(f"Successfully deleted '{series.title}'.")


def add_series(connection: apsw.Connection) -> None:
    """Interactively add one or more TV-shows to the database.

    Asks the user for the title, the TMDB ID and the last watched
    season of each show, and for confirmation before storing it.

    :raises SeasonwatchException: If the ID or the season that the
        user enters isn't a number.
    """
    add_more = True
    while add_more:
        title = input("What the show should be called: ")
        tmdb_id_text = input("ID of the show (after 'tv/' in the URL on TMDB): ")
        last_season_text = input("Last watched season: ")

        try:
            tmdb_id = int(tmdb_id_text)
        except ValueError:
            raise SeasonwatchException(
                f"Couldn't parse '{tmdb_id_text}' as a TMDB ID. It is the "
                "number after 'tv/' in the URL, without the name after it."
            )
        try:
            last_watched_season = int(last_season_text)
        except ValueError:
            raise SeasonwatchException(f"Couldn't parse '{last_season_text}' as an int")

        print(f"title: {title}")
        print(f"TMDB ID: {tmdb_id}")
        print(f"Last watched season: {last_watched_season}")
        ok = False if input("Does this look ok? (Y/n) ") == "n" else True

        if ok:
            series = Series(
                tmdb_id=tmdb_id,
                title=title,
                last_watched_season=last_watched_season,
            )
            sql.add_series(connection, series)
        else:
            print("Data was not saved")

        print("")
        add_more = True if input("Add more shows? (y/N) ") == "y" else False
