"""Access to the parts of the TMDB API that Seasonwatch needs."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from requests import HTTPError, RequestException, Session

from seasonwatch.constants import Constants
from seasonwatch.exceptions import SeasonwatchException, TmdbResponseError

# requests waits forever by default. This limits both how long it waits
# for a connection and how long it waits for each part of the response.
REQUEST_TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class Season:
    """One season of a TV show, with what TMDB knows about it."""

    number: int
    # None for as long as TMDB has no air date for the season.
    air_date: date | None


def parse_season(season_data: Any) -> Season:
    """Return the season described by one entry in TMDB's list of seasons.

    A missing or empty air date means that TMDB doesn't know it yet, and
    gives a season without an air date.

    :raises TmdbResponseError: If the entry has no season number, or
        an air date that isn't written as YYYY-MM-DD.
    """
    if not isinstance(season_data, dict):
        raise TmdbResponseError(f"Can't parse season from TMDB: {season_data}")

    season_number = season_data.get("season_number")
    if not isinstance(season_number, int):
        raise TmdbResponseError(
            f"Malformed season number returned from TMDB: {season_number}"
        )

    air_date_text = season_data.get("air_date")
    if air_date_text is None or air_date_text == "":
        return Season(number=season_number, air_date=None)
    if not isinstance(air_date_text, str):
        raise TmdbResponseError(
            f"Malformed air date returned from TMDB: {air_date_text}"
        )
    try:
        air_date = date.fromisoformat(air_date_text)
    except ValueError:
        raise TmdbResponseError(
            f"Malformed air date returned from TMDB: {air_date_text}"
        )
    return Season(number=season_number, air_date=air_date)


def find_season(series_data: Any, season_number: int) -> Season | None:
    """Return one season from TMDB's details of a series.

    Returns None if the series has no season with that number.

    :raises TmdbResponseError: If the details don't have the expected
        structure. Only the requested season is parsed, so malformed
        data for other seasons is not an error.
    """
    if not isinstance(series_data, dict):
        raise TmdbResponseError(f"Can't parse series from TMDB: {series_data}")
    all_seasons_data = series_data.get("seasons")
    if not isinstance(all_seasons_data, list):
        raise TmdbResponseError("No list of seasons in series data from TMDB.")

    for season_data in all_seasons_data:
        if not isinstance(season_data, dict):
            continue
        if season_data.get("season_number") == season_number:
            return parse_season(season_data)
    return None


def fetch_series_details(session: Session, series_id: int) -> Any:
    """Return TMDB's details of a series, as parsed from JSON.

    :raises TmdbResponseError: If TMDB responds with an error, e.g.
        because it has no series with the ID.
    :raises SeasonwatchException: If TMDB can't be reached.
    """
    url = f"{Constants.API_BASE_URL}/tv/{series_id}"
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            raise TmdbResponseError(f"TMDB has no TV show with the ID {series_id}.")
        raise TmdbResponseError(f"TMDB answered with an error: {e}")
    except RequestException as e:
        raise SeasonwatchException(f"There was an error fetching {url}: {e}")


def fetch_season(
    session: Session,
    series_id: int,
    season_number: int,
) -> Season | None:
    """Return one season of a series, or None if TMDB doesn't list it.

    :raises TmdbResponseError: If TMDB responds with an error or with
        data that can't be parsed.
    :raises SeasonwatchException: If TMDB can't be reached.
    """
    series_data = fetch_series_details(session, series_id)
    return find_season(series_data, season_number)


def parse_series_name(series_data: Any) -> str:
    """Return the name of a series from TMDB's details of it.

    :raises TmdbResponseError: If the details have no name.
    """
    if not isinstance(series_data, dict):
        raise TmdbResponseError(f"Can't parse series from TMDB: {series_data}")
    series_name = series_data.get("name")
    if not isinstance(series_name, str) or series_name == "":
        raise TmdbResponseError(
            f"Malformed series name returned from TMDB: {series_name}"
        )
    return series_name


def fetch_series_name(session: Session, series_id: int) -> str:
    """Return the name that TMDB has for a series.

    :raises TmdbResponseError: If TMDB has no series with the ID, or
        responds with data that can't be parsed.
    :raises SeasonwatchException: If TMDB can't be reached.
    """
    series_data = fetch_series_details(session, series_id)
    return parse_series_name(series_data)


def create_session(tmdb_token: str) -> Session:
    """Return a session that authenticates its requests with the token."""
    session = Session()
    session.headers.update(
        {
            "accept": "application/json",
            "Authorization": f"Bearer {tmdb_token}",
        }
    )
    return session


def check_token(tmdb_token: str) -> None:
    """Make a request to TMDB to find out if it accepts the token.

    :raises SeasonwatchException: If TMDB rejects the token, or if the
        request fails for another reason.
    """
    # Any resource that needs authentication will do, this is a movie.
    url = f"{Constants.API_BASE_URL}/movie/11"
    try:
        session = create_session(tmdb_token)
        response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
    except HTTPError as e:
        if e.response is not None and e.response.status_code == 401:
            raise SeasonwatchException("Invalid token. Please correct it.")
        raise SeasonwatchException(f"Error testing token: '{e}'")
    except RequestException as e:
        raise SeasonwatchException(f"There was an error fetching {url}: {e}")
