import socket
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from requests import Session

from seasonwatch import tmdb
from seasonwatch.constants import Constants
from seasonwatch.exceptions import SeasonwatchException, TmdbResponseError
from seasonwatch.tmdb import (
    Season,
    fetch_season,
    fetch_series_name,
    find_season,
    parse_season,
    parse_series_name,
)


def test_parse_season_with_air_date() -> None:
    season = parse_season({"season_number": 4, "air_date": "2019-12-13"})

    assert season == Season(number=4, air_date=date(2019, 12, 13))


@pytest.mark.parametrize("air_date_from_tmdb", [None, ""])
def test_parse_season_without_air_date(air_date_from_tmdb: str | None) -> None:
    season = parse_season({"season_number": 4, "air_date": air_date_from_tmdb})

    assert season == Season(number=4, air_date=None)


def test_parse_season_where_air_date_is_left_out() -> None:
    season = parse_season({"season_number": 4})

    assert season == Season(number=4, air_date=None)


@pytest.mark.parametrize(
    "malformed_season_data",
    [
        "not a season",
        {"air_date": "2019-12-13"},
        {"season_number": "4", "air_date": "2019-12-13"},
        {"season_number": 4, "air_date": "December 13, 2019"},
        {"season_number": 4, "air_date": 20191213},
    ],
)
def test_parse_season_rejects_malformed_data(malformed_season_data: object) -> None:
    with pytest.raises(SeasonwatchException):
        parse_season(malformed_season_data)


def test_find_season_returns_the_requested_season() -> None:
    series_data = {
        "seasons": [
            {"season_number": 0, "air_date": "2015-11-23"},
            {"season_number": 1, "air_date": "2015-12-14"},
            {"season_number": 2, "air_date": "2017-02-01"},
        ]
    }

    season = find_season(series_data, season_number=2)

    assert season == Season(number=2, air_date=date(2017, 2, 1))


def test_find_season_returns_none_for_unlisted_season() -> None:
    series_data = {"seasons": [{"season_number": 1, "air_date": "2015-12-14"}]}

    assert find_season(series_data, season_number=2) is None


def test_find_season_ignores_malformed_data_for_other_seasons() -> None:
    series_data = {
        "seasons": [
            {"season_number": 1, "air_date": "not a date"},
            {"season_number": 2, "air_date": "2017-02-01"},
        ]
    }

    season = find_season(series_data, season_number=2)

    assert season == Season(number=2, air_date=date(2017, 2, 1))


@pytest.mark.parametrize("malformed_series_data", [[], {}, {"seasons": None}])
def test_find_season_rejects_malformed_series(malformed_series_data: object) -> None:
    with pytest.raises(SeasonwatchException):
        find_season(malformed_series_data, season_number=1)


def test_fetch_season_gives_up_when_tmdb_does_not_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The kernel accepts connections to a listening socket by itself, so
    # requests can connect but never gets a response.
    with socket.create_server(("127.0.0.1", 0)) as server_that_never_answers:
        host, port = server_that_never_answers.getsockname()
        monkeypatch.setattr(Constants, "API_BASE_URL", f"http://{host}:{port}")
        monkeypatch.setattr(tmdb, "REQUEST_TIMEOUT_SECONDS", 0.1)

        with pytest.raises(SeasonwatchException, match="timed out") as raised:
            fetch_season(Session(), series_id=63639, season_number=4)

    # Not getting an answer ends the whole check, like not reaching TMDB.
    assert not isinstance(raised.value, TmdbResponseError)


def test_parse_series_name() -> None:
    assert parse_series_name({"name": "The Expanse", "seasons": []}) == "The Expanse"


@pytest.mark.parametrize("malformed_series_data", [None, {}, {"name": ""}, {"name": 1}])
def test_parse_series_name_rejects_malformed_data(
    malformed_series_data: object,
) -> None:
    with pytest.raises(TmdbResponseError):
        parse_series_name(malformed_series_data)


class NotFoundHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


def test_fetch_series_name_says_when_tmdb_has_no_show_with_the_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with HTTPServer(("127.0.0.1", 0), NotFoundHandler) as server_without_shows:
        port = server_without_shows.server_port
        monkeypatch.setattr(Constants, "API_BASE_URL", f"http://127.0.0.1:{port}")
        server_thread = threading.Thread(target=server_without_shows.handle_request)
        server_thread.start()

        with pytest.raises(TmdbResponseError, match="no TV show with the ID 1"):
            fetch_series_name(Session(), series_id=1)
        server_thread.join()
