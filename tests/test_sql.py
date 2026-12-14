from datetime import datetime, tzinfo
from pathlib import Path

import apsw
import pytest

from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series import Series
from seasonwatch.sql import (
    N_BACKUPS,
    SCHEMA_MIGRATIONS,
    add_series,
    backup_database,
    find_data_directory,
    migrate_schema,
    move_database_from_old_location,
    parse_backup_time,
    read_all_series,
    read_schema_version,
    remove_series,
    step_up_series,
)

THE_EXPANSE = Series(tmdb_id=63639, title="The Expanse", last_watched_season=3)
GAME_OF_THRONES = Series(tmdb_id=1399, title="Game of Thrones", last_watched_season=8)


def create_empty_database() -> apsw.Connection:
    return apsw.Connection(":memory:")


def read_column_names(connection: apsw.Connection, table: str) -> list[str]:
    column_names = []
    for row in connection.cursor().execute(f"PRAGMA table_info({table})"):
        column_names.append(row[1])
    return column_names


def test_migrating_new_database_reaches_latest_schema_version() -> None:
    connection = create_empty_database()

    migrate_schema(connection)

    assert read_schema_version(connection) == len(SCHEMA_MIGRATIONS)
    assert "title" in read_column_names(connection, "series")


def test_migrating_twice_changes_nothing() -> None:
    connection = create_empty_database()
    migrate_schema(connection)
    connection.cursor().execute(
        "INSERT INTO series (tmdb_id, title, last_watched_season) "
        "VALUES (63639, 'The Expanse', 3)"
    )

    migrate_schema(connection)

    all_titles = list(connection.cursor().execute("SELECT title FROM series"))
    assert all_titles == [("The Expanse",)]


def test_migrating_database_from_newer_version_is_refused() -> None:
    connection = create_empty_database()
    newer_schema_version = len(SCHEMA_MIGRATIONS) + 1
    connection.cursor().execute(f"PRAGMA user_version = {newer_schema_version}")

    with pytest.raises(SeasonwatchException):
        migrate_schema(connection)


def create_database_at_schema_version(schema_version: int) -> apsw.Connection:
    connection = create_empty_database()
    for migration in SCHEMA_MIGRATIONS[:schema_version]:
        migration(connection)
    connection.cursor().execute(f"PRAGMA user_version = {schema_version}")
    return connection


def test_migrating_drops_id_source_when_all_ids_are_from_tmdb() -> None:
    connection = create_database_at_schema_version(1)
    connection.cursor().execute(
        "INSERT INTO series (id, title, id_source) "
        "VALUES ('63639', 'The Expanse', 'TMDB')"
    )

    remove_id_source_column = SCHEMA_MIGRATIONS[1]
    remove_id_source_column(connection)

    assert "id_source" not in read_column_names(connection, "series")
    all_titles = list(connection.cursor().execute("SELECT title FROM series"))
    assert all_titles == [("The Expanse",)]


def test_migrating_is_refused_while_a_series_has_an_imdb_id() -> None:
    connection = create_database_at_schema_version(1)
    connection.cursor().execute(
        "INSERT INTO series (id, title, id_source) "
        "VALUES ('3230854', 'The Expanse', 'IMDb')"
    )

    with pytest.raises(SeasonwatchException, match="The Expanse"):
        migrate_schema(connection)

    assert read_schema_version(connection) == 1
    assert "id_source" in read_column_names(connection, "series")


def test_migrating_keeps_series_in_order_with_numeric_ids() -> None:
    connection = create_database_at_schema_version(2)
    connection.cursor().execute(
        "INSERT INTO series (id, title, last_watched_season, number_of_checks) "
        "VALUES ('63639', 'The Expanse', 3, 7), ('1399', 'Game of Thrones', 8, 2)"
    )

    migrate_schema(connection)

    all_rows = list(connection.cursor().execute("SELECT * FROM series ORDER BY rowid"))
    assert all_rows == [(63639, "The Expanse", 3), (1399, "Game of Thrones", 8)]


def test_migrating_is_refused_while_a_series_has_a_malformed_id() -> None:
    connection = create_database_at_schema_version(2)
    connection.cursor().execute(
        "INSERT INTO series (id, title) VALUES ('1399-game-of-thrones', 'GoT')"
    )

    with pytest.raises(SeasonwatchException, match="GoT"):
        migrate_schema(connection)

    assert read_schema_version(connection) == 2
    assert "id" in read_column_names(connection, "series")


def test_migrating_database_from_before_versioning_keeps_its_series() -> None:
    connection = create_database_at_schema_version(1)
    connection.cursor().execute("PRAGMA user_version = 0")
    connection.cursor().execute(
        "INSERT INTO series (id, title, last_watched_season, id_source) "
        "VALUES ('63639', 'The Expanse', 3, 'TMDB')"
    )

    migrate_schema(connection)

    all_rows = list(connection.cursor().execute("SELECT * FROM series"))
    assert all_rows == [(63639, "The Expanse", 3)]
    assert read_schema_version(connection) == len(SCHEMA_MIGRATIONS)


def create_up_to_date_database() -> apsw.Connection:
    connection = create_empty_database()
    migrate_schema(connection)
    return connection


def test_added_series_are_read_in_the_order_they_were_added() -> None:
    connection = create_up_to_date_database()

    add_series(connection, THE_EXPANSE)
    add_series(connection, GAME_OF_THRONES)

    assert read_all_series(connection) == [THE_EXPANSE, GAME_OF_THRONES]


def test_title_with_apostrophe_is_stored_unchanged() -> None:
    connection = create_up_to_date_database()
    greys_anatomy = Series(tmdb_id=1416, title="Grey's Anatomy", last_watched_season=1)

    add_series(connection, greys_anatomy)

    assert read_all_series(connection) == [greys_anatomy]


def test_step_up_series_increases_only_that_series() -> None:
    connection = create_up_to_date_database()
    add_series(connection, THE_EXPANSE)
    add_series(connection, GAME_OF_THRONES)

    step_up_series(connection, THE_EXPANSE.tmdb_id)

    stepped_up_expanse = Series(
        tmdb_id=63639,
        title="The Expanse",
        last_watched_season=4,
    )
    assert read_all_series(connection) == [stepped_up_expanse, GAME_OF_THRONES]


def test_remove_series_removes_only_that_series() -> None:
    connection = create_up_to_date_database()
    add_series(connection, THE_EXPANSE)
    add_series(connection, GAME_OF_THRONES)

    remove_series(connection, THE_EXPANSE.tmdb_id)

    assert read_all_series(connection) == [GAME_OF_THRONES]


def test_data_directory_is_seasonwatch_in_xdg_data_home(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", "/data")
    assert find_data_directory() == Path("/data/seasonwatch")


@pytest.mark.parametrize("xdg_data_home", ["", "relative/data"])
def test_data_directory_ignores_empty_or_relative_xdg_data_home(
    monkeypatch: pytest.MonkeyPatch, xdg_data_home: str
) -> None:
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setenv("XDG_DATA_HOME", xdg_data_home)
    assert find_data_directory() == Path("/home/user/.local/share/seasonwatch")


def test_data_directory_without_xdg_data_home(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert find_data_directory() == Path("/home/user/.local/share/seasonwatch")


def create_database_file(path: Path) -> None:
    connection = apsw.Connection(str(path))
    migrate_schema(connection)
    add_series(connection, THE_EXPANSE)
    connection.close()


def test_database_in_old_location_is_moved_with_its_series(tmp_path: Path) -> None:
    old_database_path = tmp_path / "database.sqlite"
    database_path = tmp_path / "seasonwatch" / "database.sqlite"
    create_database_file(old_database_path)

    moved_from = move_database_from_old_location(database_path)

    assert moved_from == old_database_path
    assert not old_database_path.exists()
    connection = apsw.Connection(str(database_path))
    assert read_all_series(connection) == [THE_EXPANSE]
    connection.close()


@pytest.mark.parametrize(
    "old_file_content", [b"", b"not a database", b"SQLite format 3\x00 broken"]
)
def test_file_in_old_location_that_is_not_a_database_is_left_alone(
    tmp_path: Path, old_file_content: bytes
) -> None:
    old_file_path = tmp_path / "database.sqlite"
    old_file_path.write_bytes(old_file_content)
    database_path = tmp_path / "seasonwatch" / "database.sqlite"

    assert move_database_from_old_location(database_path) is None
    assert old_file_path.read_bytes() == old_file_content
    assert not database_path.parent.exists()


def test_database_of_another_program_in_old_location_is_left_alone(
    tmp_path: Path,
) -> None:
    old_database_path = tmp_path / "database.sqlite"
    connection = apsw.Connection(str(old_database_path))
    connection.cursor().execute("CREATE TABLE contacts (name TEXT)")
    connection.close()
    database_path = tmp_path / "seasonwatch" / "database.sqlite"

    assert move_database_from_old_location(database_path) is None
    assert old_database_path.exists()
    assert not database_path.exists()


def test_database_in_old_location_does_not_replace_current_database(
    tmp_path: Path,
) -> None:
    old_database_path = tmp_path / "database.sqlite"
    create_database_file(old_database_path)
    database_path = tmp_path / "seasonwatch" / "database.sqlite"
    database_path.parent.mkdir()
    database_path.write_bytes(b"current")

    assert move_database_from_old_location(database_path) is None
    assert old_database_path.exists()
    assert database_path.read_bytes() == b"current"


def test_nothing_is_moved_without_a_database_in_old_location(tmp_path: Path) -> None:
    database_path = tmp_path / "seasonwatch" / "database.sqlite"
    assert move_database_from_old_location(database_path) is None
    assert not (tmp_path / "database.sqlite").exists()


def test_backup_time_is_parsed_from_backup_name() -> None:
    backup_time = parse_backup_time(
        "2026-12-12_20-57-31_database.sqlite", "database.sqlite"
    )
    assert backup_time == datetime(2026, 12, 12, 20, 57, 31)


@pytest.mark.parametrize(
    "file_name",
    [
        "database.sqlite",
        "akonadi_database.db",
        "old_database.sqlite",
        "2026-12-12_20-57-31_database.sqlite.bak",
        "2026-13-12_20-57-31_database.sqlite",
    ],
)
def test_name_that_is_not_a_backup_has_no_backup_time(file_name: str) -> None:
    assert parse_backup_time(file_name, "database.sqlite") is None


def create_backup_files(directory: Path, count: int) -> list[Path]:
    """Create empty backup files a day apart, oldest first."""
    backup_paths = []
    for day in range(1, count + 1):
        backup_path = directory / f"2020-01-{day:02}_00-00-00_database.sqlite"
        backup_path.touch()
        backup_paths.append(backup_path)
    return backup_paths


def test_backup_removes_oldest_backups_and_keeps_other_files(tmp_path: Path) -> None:
    database_path = tmp_path / "database.sqlite"
    database_path.write_bytes(b"current")
    old_backup_paths = create_backup_files(tmp_path, N_BACKUPS + 2)
    other_file_path = tmp_path / "akonadi_database.db"
    other_file_path.touch()
    # Named like the oldest backup, but a directory can't be one.
    directory_with_backup_name = tmp_path / "2019-01-01_00-00-00_database.sqlite"
    directory_with_backup_name.mkdir()

    backup_database(database_path)

    # The new backup is the newest, so three of the old ones are too old.
    for removed_backup_path in old_backup_paths[:3]:
        assert not removed_backup_path.exists()
    for kept_backup_path in old_backup_paths[3:]:
        assert kept_backup_path.exists()
    assert database_path.exists()
    assert other_file_path.exists()
    assert directory_with_backup_name.is_dir()
    # The kept backups, the new backup, and the three entries above.
    assert len(list(tmp_path.iterdir())) == N_BACKUPS + 3


def test_backup_without_database_keeps_existing_backups(tmp_path: Path) -> None:
    old_backup_paths = create_backup_files(tmp_path, 3)

    backup_database(tmp_path / "database.sqlite")

    for old_backup_path in old_backup_paths:
        assert old_backup_path.exists()
    assert len(list(tmp_path.iterdir())) == 3


class FrozenDatetime(datetime):
    """A datetime whose ``now()`` is always the same second."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> "FrozenDatetime":
        return cls(2026, 12, 12, 20, 57, 31)


def test_backup_in_same_second_keeps_earlier_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("seasonwatch.sql.datetime", FrozenDatetime)
    database_path = tmp_path / "database.sqlite"
    database_path.write_bytes(b"before first run")
    backup_database(database_path)
    database_path.write_bytes(b"after first run")

    backup_database(database_path)

    backup_path = tmp_path / "2026-12-12_20-57-31_database.sqlite"
    assert backup_path.read_bytes() == b"before first run"
