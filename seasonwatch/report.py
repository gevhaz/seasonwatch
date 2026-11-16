"""Telling the user what checking for new seasons resulted in."""

import sys

import gi

gi.require_version("Notify", "0.7")

from gi.repository import Notify

from seasonwatch.presentation import present_season_checks
from seasonwatch.season_status import SeasonCheck


def report_season_checks(season_checks: list[SeasonCheck]) -> None:
    """Print all season checks and show notifications for the urgent ones."""
    Notify.init("Seasonwatch")

    for presentation in present_season_checks(season_checks):
        colored_message = presentation.style.terminal_color + presentation.message
        if presentation.style.reports_an_error:
            print(colored_message, file=sys.stderr)
        else:
            print(colored_message)

        if not presentation.style.shows_notification:
            continue
        notification = Notify.Notification.new(
            presentation.series_title,
            presentation.message,
        )
        timeout = presentation.style.notification_timeout_in_milliseconds
        if timeout is not None:
            notification.set_timeout(timeout)
        notification.show()
