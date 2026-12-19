from pathlib import Path

import pytest

from seasonwatch.report import (
    add_session_bus_if_missing,
    build_notify_send_command,
    show_notifications,
)


def test_build_notify_send_command_sets_timeout_only_when_given() -> None:
    assert build_notify_send_command("Severance", "Season 3 is out", 10000) == [
        "notify-send",
        "--app-name=Seasonwatch",
        "--expire-time=10000",
        "--",
        "Severance",
        "Season 3 is out",
    ]
    assert build_notify_send_command("-Severance-", "Season 3 is out", None) == [
        "notify-send",
        "--app-name=Seasonwatch",
        "--",
        "-Severance-",
        "Season 3 is out",
    ]


def install_fake_notify_send(
    monkeypatch: pytest.MonkeyPatch, directory: Path, script_body: str
) -> None:
    fake_notify_send = directory / "notify-send"
    fake_notify_send.write_text(f"#!/bin/sh\n{script_body}\n")
    fake_notify_send.chmod(0o755)
    monkeypatch.setenv("PATH", str(directory))


def test_show_notifications_runs_every_command(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls_path = tmp_path / "calls"
    install_fake_notify_send(monkeypatch, tmp_path, f'echo "$@" >> {calls_path}')

    show_notifications(
        [
            build_notify_send_command("Severance", "Season 3 is out", None),
            build_notify_send_command("Andor", "Season 3 is out", None),
        ]
    )

    assert calls_path.read_text() == (
        "--app-name=Seasonwatch -- Severance Season 3 is out\n"
        "--app-name=Seasonwatch -- Andor Season 3 is out\n"
    )


def test_show_notifications_warns_once_when_notify_send_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    install_fake_notify_send(
        monkeypatch, tmp_path, 'echo "Cannot autolaunch D-Bus" >&2; exit 1'
    )
    notify_send_command = build_notify_send_command("Severance", "Out", None)

    show_notifications([notify_send_command, notify_send_command])

    assert capsys.readouterr().err == (
        "Warning: Can't show notifications: Cannot autolaunch D-Bus\n"
    )


def test_show_notifications_warns_once_without_notify_send(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    notify_send_command = build_notify_send_command("Severance", "Out", None)

    show_notifications([notify_send_command, notify_send_command])

    assert capsys.readouterr().err == (
        "Warning: Can't show notifications, because notify-send isn't installed.\n"
    )


def test_add_session_bus_if_missing_sets_address_of_existing_socket(
    tmp_path: Path,
) -> None:
    user_bus_path = tmp_path / "bus"
    user_bus_path.touch()

    environment = add_session_bus_if_missing({"HOME": "/home/me"}, user_bus_path)

    assert environment == {
        "HOME": "/home/me",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={user_bus_path}",
    }


def test_add_session_bus_if_missing_keeps_address_that_is_set(tmp_path: Path) -> None:
    user_bus_path = tmp_path / "bus"
    user_bus_path.touch()
    environment = {"DBUS_SESSION_BUS_ADDRESS": "unix:path=/elsewhere"}

    assert add_session_bus_if_missing(environment, user_bus_path) == environment


def test_add_session_bus_if_missing_needs_the_socket(tmp_path: Path) -> None:
    environment = {"HOME": "/home/me"}

    assert add_session_bus_if_missing(environment, tmp_path / "bus") == environment
