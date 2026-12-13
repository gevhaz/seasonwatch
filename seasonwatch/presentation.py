"""How the result of checking for new seasons is worded and displayed.

Nothing here prints or notifies, so it can be used without the desktop
notification library.
"""

import unicodedata
from dataclasses import dataclass
from operator import attrgetter
from typing import Final

from colorama import Fore

from seasonwatch.season_status import (
    DAYS_COUNTED_AS_SOON,
    CheckFailed,
    ComingLater,
    ComingSoon,
    NotAnnounced,
    Released,
    SeasonCheck,
    Unscheduled,
    assert_never,
)
from seasonwatch.series import Series


@dataclass(frozen=True)
class Style:
    """How prominently a season check is shown to the user."""

    # Season checks are listed by rank, the lowest first.
    rank: int
    terminal_color: str
    shows_notification: bool
    notification_timeout_in_milliseconds: int | None = None
    reports_an_error: bool = False


RELEASED_STYLE: Final[Style] = Style(
    rank=1,
    terminal_color=Fore.BLUE,
    shows_notification=True,
    notification_timeout_in_milliseconds=10000,
)
COMING_SOON_STYLE: Final[Style] = Style(
    rank=2,
    terminal_color=Fore.GREEN,
    shows_notification=True,
)
PLAIN_STYLE: Final[Style] = Style(
    rank=3,
    terminal_color=Fore.RESET,
    shows_notification=False,
)
FAILURE_STYLE: Final[Style] = Style(
    rank=4,
    terminal_color=Fore.RED,
    shows_notification=False,
    reports_an_error=True,
)


@dataclass(frozen=True)
class Presentation:
    """What the user is told about one season check, and how."""

    series_title: str
    message: str
    style: Style


def present_season_check(season_check: SeasonCheck) -> Presentation:
    """Return what to tell the user about a checked season, and how.

    For example, the message "Season 4 of The Expanse is out already!"
    in blue and with a desktop notification.
    """
    season_name = f"Season {season_check.season_number} of {season_check.series_title}"
    status = season_check.status

    match status:
        case Released():
            message = f"{season_name} is out already!"
            style = RELEASED_STYLE
        case ComingSoon(air_date=air_date):
            air_date_text = air_date.strftime("%B %-d, %Y")
            message = f"{season_name} is not yet out but will be released on "
            message += f"{air_date_text}."
            style = COMING_SOON_STYLE
        case ComingLater():
            message = f"{season_name} coming up, in more than "
            message += f"{DAYS_COUNTED_AS_SOON} days"
            style = PLAIN_STYLE
        case Unscheduled():
            message = f"{season_name} coming up, the release date is unknown"
            style = PLAIN_STYLE
        case NotAnnounced():
            series_title = season_check.series_title
            message = f"No season {season_check.season_number} found for {series_title}"
            style = PLAIN_STYLE
        case CheckFailed(reason=reason):
            season_number = season_check.season_number
            series_title = season_check.series_title
            message = f"Couldn't check for season {season_number} of "
            message += f"{series_title}: {reason}"
            style = FAILURE_STYLE
        case _:
            assert_never(status)

    return Presentation(
        series_title=season_check.series_title,
        message=message,
        style=style,
    )


def present_season_checks(season_checks: list[SeasonCheck]) -> list[Presentation]:
    """Return what to tell the user about each check, the most important first.

    Checks that are equally important keep the order they are given in.
    """
    presentations = []
    for season_check in season_checks:
        presentations.append(present_season_check(season_check))
    presentations.sort(key=attrgetter("style.rank"))
    return presentations


def format_series_table(all_series: list[Series]) -> str:
    """Return a table of the given series with a link to each one on TMDB."""
    rows = []
    for series in all_series:
        hyperlink = f"https://www.themoviedb.org/tv/{series.tmdb_id}"
        rows.append([series.title, str(series.last_watched_season), hyperlink])
    return format_table(["Title", "Last watched season", "Hyperlink"], rows)


def format_table(header: list[str], rows: list[list[str]]) -> str:
    """Return the rows as left-aligned columns under an underlined header.

    For example:

        Title        Season
        ───────────  ──────
        The Expanse  3
    """
    column_widths = []
    for column in zip(header, *rows):
        cell_widths = [display_width(cell) for cell in column]
        column_widths.append(max(cell_widths))
    header_underline = ["─" * width for width in column_widths]

    lines = []
    for row in [header, header_underline, *rows]:
        padded_cells = []
        for cell, column_width in zip(row, column_widths):
            padded_cells.append(cell + " " * (column_width - display_width(cell)))
        lines.append("  ".join(padded_cells).rstrip())
    return "\n".join(lines)


def display_width(text: str) -> int:
    """Return how many columns of a terminal the text takes up.

    Wide characters, such as the ones in "東京", take up two columns each.
    """
    width = 0
    for character in text:
        if unicodedata.east_asian_width(character) in ("W", "F"):
            width += 2
        else:
            width += 1
    return width
