from datetime import date

import pytest

from seasonwatch.presentation import (
    COMING_SOON_STYLE,
    FAILURE_STYLE,
    PLAIN_STYLE,
    RELEASED_STYLE,
    Presentation,
    Style,
    format_series_table,
    format_table,
    present_season_check,
    present_season_checks,
)
from seasonwatch.season_status import (
    CheckFailed,
    ComingLater,
    ComingSoon,
    NotAnnounced,
    Released,
    SeasonCheck,
    SeasonStatus,
    Unscheduled,
)
from seasonwatch.series import Series


@pytest.mark.parametrize(
    ["status", "expected_message", "expected_style"],
    [
        (
            Released(air_date=date(2019, 12, 13)),
            "Season 4 of The Expanse is out already!",
            RELEASED_STYLE,
        ),
        (
            ComingSoon(air_date=date(2019, 12, 3)),
            "Season 4 of The Expanse is not yet out but will be released on "
            "December 3, 2019.",
            COMING_SOON_STYLE,
        ),
        (
            ComingLater(air_date=date(2019, 12, 13)),
            "Season 4 of The Expanse coming up, in more than 90 days",
            PLAIN_STYLE,
        ),
        (
            Unscheduled(),
            "Season 4 of The Expanse coming up, the release date is unknown",
            PLAIN_STYLE,
        ),
        (
            NotAnnounced(),
            "No season 4 found for The Expanse",
            PLAIN_STYLE,
        ),
        (
            CheckFailed(reason="404 Client Error"),
            "Couldn't check for season 4 of The Expanse: 404 Client Error",
            FAILURE_STYLE,
        ),
    ],
)
def test_present_season_check(
    status: SeasonStatus,
    expected_message: str,
    expected_style: Style,
) -> None:
    season_check = SeasonCheck(
        series_title="The Expanse",
        season_number=4,
        status=status,
    )

    presentation = present_season_check(season_check)

    assert presentation == Presentation(
        series_title="The Expanse",
        message=expected_message,
        style=expected_style,
    )


def test_most_important_checks_are_presented_first() -> None:
    not_announced = SeasonCheck("No Next", 2, NotAnnounced())
    coming_later = SeasonCheck("Out Later", 2, ComingLater(date(2030, 1, 1)))
    coming_soon = SeasonCheck("Out Soon", 2, ComingSoon(date(2024, 2, 1)))
    released = SeasonCheck("Out Already", 2, Released(date(2023, 6, 1)))

    presentations = present_season_checks(
        [not_announced, coming_later, coming_soon, released]
    )

    listed_titles = []
    for presentation in presentations:
        listed_titles.append(presentation.series_title)
    assert listed_titles == ["Out Already", "Out Soon", "No Next", "Out Later"]


def test_failed_checks_are_presented_last() -> None:
    check_failed = SeasonCheck("Mistyped", 2, CheckFailed("404 Client Error"))
    not_announced = SeasonCheck("No Next", 2, NotAnnounced())

    presentations = present_season_checks([check_failed, not_announced])

    assert presentations[-1].series_title == "Mistyped"


def test_format_series_table_links_to_tmdb() -> None:
    series = Series(tmdb_id=63639, title="The Expanse", last_watched_season=3)

    table = format_series_table([series])

    assert table.splitlines() == [
        "Title        Last watched season  Hyperlink",
        "───────────  ───────────────────  ───────────────────────────────────",
        "The Expanse  3                    https://www.themoviedb.org/tv/63639",
    ]


def test_format_table_aligns_columns_after_wide_characters() -> None:
    table = format_table(["Title", "Season"], [["東京", "1"], ["Tokyo", "2"]])

    assert table.splitlines() == [
        "Title  Season",
        "─────  ──────",
        "東京   1",
        "Tokyo  2",
    ]
