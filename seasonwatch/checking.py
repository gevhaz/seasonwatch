"""Checking the stored series for new seasons."""

from datetime import date

from requests import Session

from seasonwatch.exceptions import TmdbResponseError
from seasonwatch.season_status import (
    CheckFailed,
    SeasonCheck,
    SeasonStatus,
    classify_season,
)
from seasonwatch.series import Series
from seasonwatch.tmdb import fetch_season


def check_for_new_seasons(
    all_series: list[Series],
    tmdb_session: Session,
    today: date,
) -> list[SeasonCheck]:
    """Return the status of the next season of each series, in the same order.

    The next season is the one after the last season that the user has
    watched, and ``today`` is the day that its air date is compared to.

    A series that TMDB responds with an error for gets the status
    ``CheckFailed`` and doesn't stop the remaining series from being
    checked.

    :raises SeasonwatchException: If TMDB can't be reached.
    """
    season_checks: list[SeasonCheck] = []
    for series in all_series:
        next_season_number = series.last_watched_season + 1
        next_season_status: SeasonStatus
        try:
            next_season = fetch_season(tmdb_session, series.tmdb_id, next_season_number)
        except TmdbResponseError as error:
            next_season_status = CheckFailed(reason=str(error))
        else:
            next_season_status = classify_season(next_season, today)
        season_check = SeasonCheck(
            series_title=series.title,
            season_number=next_season_number,
            status=next_season_status,
        )
        season_checks.append(season_check)
    return season_checks
