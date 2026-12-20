"""Interactive commands for changing which shows are checked."""

from requests import Session

from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series import Series
from seasonwatch.sql import SeriesLibrary
from seasonwatch.tmdb import fetch_series_name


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


def parse_tmdb_id(tmdb_id_text: str) -> int:
    """Parse the ID of a show on TMDB, e.g. " 63639" into 63639.

    :raises SeasonwatchException: If the text isn't a whole number.
    """
    try:
        return int(tmdb_id_text)
    except ValueError:
        raise SeasonwatchException(
            f"Couldn't parse '{tmdb_id_text}' as a TMDB ID. It is the "
            "number after 'tv/' in the URL, without the name after it."
        )


def parse_season_number(season_number_text: str) -> int:
    """Parse a season number, e.g. "3 " into 3.

    :raises SeasonwatchException: If the text isn't a whole number.
    """
    try:
        return int(season_number_text)
    except ValueError:
        raise SeasonwatchException(
            f"Couldn't parse '{season_number_text}' as a season number"
        )


def ask_user_to_select_series(all_series: list[Series], question: str) -> list[Series]:
    """Show a numbered menu of the series and return the ones the user selects.

    The selected series are returned in the order of the menu.

    :raises SeasonwatchException: If the answer isn't a list of numbers
        in the menu.
    """
    for index, series in enumerate(all_series):
        print(f"[{index}] {series.title}")
    selection_text = input(f"{question}, separated by commas: ")
    selected_indices = parse_menu_selection(selection_text, len(all_series))

    selected_series = []
    for index in sorted(selected_indices):
        selected_series.append(all_series[index])
    return selected_series


def step_up_series_the_user_selects(library: SeriesLibrary) -> None:
    """Ask which series to step up, and increase their last watched season."""
    all_series = library.read_all_series()
    selected_series = ask_user_to_select_series(
        all_series, "Select the shows you want to step up the current season of"
    )
    for series in selected_series:
        library.step_up(series)
        print(f"Successfully stepped up '{series.title}'.")


def remove_series_the_user_selects(library: SeriesLibrary) -> None:
    """Ask which series to remove, and remove them."""
    all_series = library.read_all_series()
    selected_series = ask_user_to_select_series(
        all_series, "Select the shows you want to remove"
    )
    for series in selected_series:
        library.remove(series)
        print(f"Successfully deleted '{series.title}'.")


def add_series_the_user_enters(library: SeriesLibrary, tmdb_session: Session) -> None:
    """Ask for one or more series and add them to the library.

    Asks the user for the TMDB ID of each show, looks it up on TMDB,
    and asks for the title, which is TMDB's name for it if left empty,
    and the last watched season. Asks for confirmation before storing
    the show.

    :raises SeasonwatchException: If the ID or the season that the
        user enters isn't a number, or TMDB has no show with the ID.
    """
    add_more = True
    while add_more:
        tmdb_id_text = input("ID of the show (after 'tv/' in the URL on TMDB): ")
        tmdb_id = parse_tmdb_id(tmdb_id_text)
        tmdb_name = fetch_series_name(tmdb_session, tmdb_id)
        title = input(f"What the show should be called (empty for '{tmdb_name}'): ")
        if title == "":
            title = tmdb_name
        last_season_text = input("Last watched season: ")
        series = Series(
            tmdb_id=tmdb_id,
            title=title,
            last_watched_season=parse_season_number(last_season_text),
        )

        print(f"title: {series.title}")
        print(f"TMDB ID: {series.tmdb_id}")
        print(f"Last watched season: {series.last_watched_season}")
        if input("Does this look ok? (Y/n) ") == "n":
            print("Data was not saved")
        else:
            library.add(series)

        print("")
        add_more = input("Add more shows? (y/N) ") == "y"
