"""Telling the user what checking for new seasons resulted in."""

import subprocess
import sys

from seasonwatch.presentation import present_season_checks
from seasonwatch.season_status import SeasonCheck


def report_season_checks(season_checks: list[SeasonCheck]) -> None:
    """Print all season checks and show notifications for the urgent ones."""
    notify_send_commands = []
    for presentation in present_season_checks(season_checks):
        colored_message = presentation.style.terminal_color + presentation.message
        if presentation.style.reports_an_error:
            print(colored_message, file=sys.stderr)
        else:
            print(colored_message)

        if presentation.style.shows_notification:
            notify_send_command = build_notify_send_command(
                presentation.series_title,
                presentation.message,
                presentation.style.notification_timeout_in_milliseconds,
            )
            notify_send_commands.append(notify_send_command)

    show_notifications(notify_send_commands)


def build_notify_send_command(
    title: str, message: str, timeout_in_milliseconds: int | None
) -> list[str]:
    """Return the notify-send command that shows a notification.

    Without a timeout, the notification daemon decides how long the
    notification is shown.
    """
    command = ["notify-send", "--app-name=Seasonwatch"]
    if timeout_in_milliseconds is not None:
        command.append(f"--expire-time={timeout_in_milliseconds}")
    # "--" ends the options, so that a title that starts with "-" isn't
    # taken for one.
    command.extend(["--", title, message])
    return command


def show_notifications(notify_send_commands: list[list[str]]) -> None:
    """Run the notify-send commands, stopping with a warning at the first failure.

    A failure isn't an error, since everything that the notifications
    say has been printed too.
    """
    for notify_send_command in notify_send_commands:
        try:
            notify_send = subprocess.run(
                notify_send_command, capture_output=True, text=True
            )
        except FileNotFoundError:
            print(
                "Warning: Can't show notifications, because notify-send isn't "
                "installed.",
                file=sys.stderr,
            )
            return
        if notify_send.returncode != 0:
            print(
                f"Warning: Can't show notifications: {notify_send.stderr.strip()}",
                file=sys.stderr,
            )
            return
