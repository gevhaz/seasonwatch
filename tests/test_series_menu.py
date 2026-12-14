import pytest

from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series_menu import parse_menu_selection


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
