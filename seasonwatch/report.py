"""Telling the user what checking for new seasons resulted in."""

import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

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
    # Cron starts commands without DBUS_SESSION_BUS_ADDRESS and
    # XDG_RUNTIME_DIR, so notify-send can't find the session bus by
    # itself. With systemd, the user's bus is at this path.
    user_bus_path = Path(f"/run/user/{os.getuid()}/bus")
    notify_send_environment = add_session_bus_if_missing(os.environ, user_bus_path)
    for notify_send_command in notify_send_commands:
        try:
            notify_send = subprocess.run(
                notify_send_command,
                capture_output=True,
                text=True,
                env=notify_send_environment,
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


def add_session_bus_if_missing(
    environment: Mapping[str, str], user_bus_path: Path
) -> dict[str, str]:
    """Return a copy of the environment that names the session bus if it didn't.

    The copy sets DBUS_SESSION_BUS_ADDRESS to the socket at
    ``user_bus_path`` if the variable isn't set and the socket exists.
    """
    environment_with_session_bus = dict(environment)
    if "DBUS_SESSION_BUS_ADDRESS" not in environment and user_bus_path.exists():
        environment_with_session_bus["DBUS_SESSION_BUS_ADDRESS"] = (
            f"unix:path={user_bus_path}"
        )
    return environment_with_session_bus
