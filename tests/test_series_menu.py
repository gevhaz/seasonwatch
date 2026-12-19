import pytest

from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series_menu import (
    parse_menu_selection,
    parse_season_number,
    parse_tmdb_id,
)


@pytest.mark.parametrize(
    "selection_text, expected_indices",
    [
        ("", set()),
        ("1", {1}),
        ("0,2", {0, 2}),
        (" 0 , 2 ", {0, 2}),
        ("0,,2,", {0, 2}),
        ("2,2", {2}),
    ],
)
def test_parse_menu_selection_returns_selected_indices(
    selection_text: str, expected_indices: set[int]
) -> None:
    assert parse_menu_selection(selection_text, 3) == expected_indices


@pytest.mark.parametrize("selection_text", ["x", "1,x", "1.5", "3", "-1"])
def test_parse_menu_selection_rejects_numbers_not_in_menu(selection_text: str) -> None:
    with pytest.raises(SeasonwatchException):
        parse_menu_selection(selection_text, 3)


def test_parse_tmdb_id_allows_spaces_around_number() -> None:
    assert parse_tmdb_id(" 63639 ") == 63639


@pytest.mark.parametrize("tmdb_id_text", ["", "63639-the-expanse", "x"])
def test_parse_tmdb_id_rejects_text_that_is_not_a_number(tmdb_id_text: str) -> None:
    with pytest.raises(SeasonwatchException):
        parse_tmdb_id(tmdb_id_text)


def test_parse_season_number_allows_spaces_around_number() -> None:
    assert parse_season_number("3 ") == 3


@pytest.mark.parametrize("season_number_text", ["", "three", "2.5"])
def test_parse_season_number_rejects_text_that_is_not_a_number(
    season_number_text: str,
) -> None:
    with pytest.raises(SeasonwatchException):
        parse_season_number(season_number_text)
