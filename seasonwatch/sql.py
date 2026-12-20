import os
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Callable, Final

import apsw

from seasonwatch.exceptions import SeasonwatchException
from seasonwatch.series import Series


def find_data_directory() -> Path:
    """Return the directory for the database and its backups.

    That's ``seasonwatch`` in ``$XDG_DATA_HOME``, or in
    ``~/.local/share`` if the variable is unset, empty or a relative
    path.
    """
    # The XDG Base Directory Specification says to ignore a relative
    # path. An empty value becomes Path("."), which is relative too.
    data_home = Path(os.environ.get("XDG_DATA_HOME", ""))
    if not data_home.is_absolute():
        data_home = Path.home() / ".local" / "share"
    return data_home / "seasonwatch"


DATA_DIRECTORY: Final[Path] = find_data_directory()
DATABASE_FILE: Final[str] = "database.sqlite"
DATABASE_PATH: Final[Path] = DATA_DIRECTORY / DATABASE_FILE

N_BACKUPS: Final[int] = 10

SERIES_TABLE: Final[str] = "series"
MOVIES_TABLE: Final[str] = "movies"


def add_id_source_column_if_missing(connection: apsw.Connection) -> None:
    """Add the ``id_source`` column to a series table from before 0.3.0.

    All series that are stored at that point get the ID source 'IMDb'.
    """
    cursor = connection.cursor()
    table_info = cursor.execute(f"""PRAGMA table_info({SERIES_TABLE})""")
    column_names = [row[1] for row in table_info]
    if "id_source" in column_names:
        return
    cursor.execute(
        f"""
        ALTER TABLE {SERIES_TABLE}
        ADD COLUMN id_source TEXT
        DEFAULT 'TMDB';
        """
    )
    cursor.execute(
        f"""
        UPDATE {SERIES_TABLE}
        SET id_source = 'IMDb';
        """
    )
    print(
        "Column 'id_source' was missing from TV Series table. "
        "All existing series have been given the ID source 'IMDb'"
    )


def create_initial_tables(connection: apsw.Connection) -> None:
    """Create the tables that Seasonwatch had before its schema was versioned.

    Tables that already exist are kept, since databases from before the
    versioning have them but still count as version 0.
    """
    cursor = connection.cursor()
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {MOVIES_TABLE} (
            id TEXT NOT NULL PRIMARY KEY UNIQUE,
            title TEXT NOT NULL UNIQUE,
            number_of_checks INGEGER DEFAULT 0,
            last_notified_date TEXT DEFAULT '1970-01-01 00:00:00',
            last_change_date TEXT DEFAULT '1970-01-01 00:00:00'
        );
        """
    )
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {SERIES_TABLE} (
            id TEXT NOT NULL PRIMARY KEY UNIQUE,
            title TEXT NOT NULL UNIQUE,
            last_watched_season INTEGER DEFAULT 0,
            number_of_checks INGEGER DEFAULT 0,
            last_notified_date TEXT DEFAULT '1970-01-01 00:00:00',
            last_change_date TEXT DEFAULT '1970-01-01 00:00:00',
            id_source TEXT DEFAULT 'TMDB'
        );
        """
    )
    add_id_source_column_if_missing(connection)


def remove_id_source_column(connection: apsw.Connection) -> None:
    """Drop the column that says if the ID of a series is from IMDb or TMDB.

    :raises SeasonwatchException: If a series still has an IMDb ID, since
        only Seasonwatch 0.3 can convert those to TMDB IDs.
    """
    cursor = connection.cursor()
    titles_with_imdb_id = []
    for (title,) in cursor.execute(
        f"SELECT title FROM {SERIES_TABLE} WHERE id_source = 'IMDb'"
    ):
        titles_with_imdb_id.append(title)
    if titles_with_imdb_id:
        raise SeasonwatchException(
            "These TV shows still have an IMDb ID, which this version of "
            f"Seasonwatch can't use: {', '.join(titles_with_imdb_id)}. Install "
            "Seasonwatch 0.3.2 and run it once to convert them to TMDB IDs, "
            "then upgrade again. None of your TV shows have been changed."
        )
    cursor.execute(f"ALTER TABLE {SERIES_TABLE} DROP COLUMN id_source")


def rebuild_series_table(connection: apsw.Connection) -> None:
    """Keep only the used columns of the series table, with numeric IDs.

    The ID, the title and the last watched season of every series are
    kept, as is the order of the series. The columns that recorded
    checks and notifications are dropped, and so is the movies table
    if it is empty. Neither was ever read.

    :raises SeasonwatchException: If the ID of a series isn't a number.
    """
    cursor = connection.cursor()

    titles_with_malformed_id = []
    for (title,) in cursor.execute(
        f"SELECT title FROM {SERIES_TABLE} WHERE id = '' OR id GLOB '*[^0-9]*'"
    ):
        titles_with_malformed_id.append(title)
    if titles_with_malformed_id:
        raise SeasonwatchException(
            "These TV shows have an ID that isn't a number: "
            f"{', '.join(titles_with_malformed_id)}. Remove them with the "
            "version of Seasonwatch that you had before and add them again. "
            "None of your TV shows have been changed."
        )

    # SQLite can't change the type of a column, so the table is replaced.
    # The ID isn't the primary key, because that would make it the rowid
    # that keeps track of the order in which the series were added.
    cursor.execute(
        """
        CREATE TABLE rebuilt_series (
            tmdb_id INTEGER NOT NULL UNIQUE,
            title TEXT NOT NULL UNIQUE,
            last_watched_season INTEGER NOT NULL
        );
        """
    )
    cursor.execute(
        f"""
        INSERT INTO rebuilt_series (tmdb_id, title, last_watched_season)
        SELECT CAST(id AS INTEGER), title, COALESCE(last_watched_season, 0)
        FROM {SERIES_TABLE}
        ORDER BY rowid;
        """
    )
    cursor.execute(f"DROP TABLE {SERIES_TABLE}")
    cursor.execute(f"ALTER TABLE rebuilt_series RENAME TO {SERIES_TABLE}")

    for (number_of_movies,) in cursor.execute(f"SELECT COUNT(*) FROM {MOVIES_TABLE}"):
        if number_of_movies == 0:
            cursor.execute(f"DROP TABLE {MOVIES_TABLE}")


# The migration at index N takes the database from schema version N to
# N + 1. Released migrations must not be changed, only added to.
SCHEMA_MIGRATIONS: Final[list[Callable[[apsw.Connection], None]]] = [
    create_initial_tables,
    remove_id_source_column,
    rebuild_series_table,
]


def read_schema_version(connection: apsw.Connection) -> int:
    """Return how many of ``SCHEMA_MIGRATIONS`` the database has been through."""
    for (schema_version,) in connection.cursor().execute("PRAGMA user_version"):
        return int(schema_version)
    raise SeasonwatchException("Couldn't read the schema version of the database.")


def migrate_schema(connection: apsw.Connection) -> None:
    """Bring the database to the schema that this version of Seasonwatch uses.

    Works on a new, empty database as well as on one from any earlier
    version, and does nothing if the database is already up to date.
    Each migration either takes effect completely or not at all.

    :raises SeasonwatchException: If the database was written by a newer
        version of Seasonwatch.
    """
    schema_version = read_schema_version(connection)
    if schema_version > len(SCHEMA_MIGRATIONS):
        raise SeasonwatchException(
            "The database was created by a newer version of Seasonwatch. "
            "Please upgrade Seasonwatch to use it."
        )

    remaining_migrations = SCHEMA_MIGRATIONS[schema_version:]
    for migration in remaining_migrations:
        # Using the connection as a context manager makes a transaction
        # that is rolled back if the migration raises.
        with connection:
            migration(connection)
            schema_version += 1
            connection.cursor().execute(f"PRAGMA user_version = {schema_version}")


def open_database(database_path: Path) -> apsw.Connection:
    """Return a connection to the database at the path, ready for use.

    Creates the database and its directory if they are missing, and
    brings the schema up to date.

    :raises SeasonwatchException: If the schema can't be brought up to
        date, see ``migrate_schema``.
    """
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = apsw.Connection(str(database_path))
    migrate_schema(connection)
    return connection


def has_series_table(path: Path) -> bool:
    """Return whether the file is an SQLite database with a series table.

    Gives False for a missing file or one that isn't an SQLite database.
    """
    try:
        connection = apsw.Connection(str(path), flags=apsw.SQLITE_OPEN_READONLY)
        try:
            matching_tables = (
                connection.cursor()
                .execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' AND name = :table_name",
                    {"table_name": SERIES_TABLE},
                )
                .fetchall()
            )
        finally:
            connection.close()
    except apsw.Error:
        return False
    return len(matching_tables) > 0


def move_database_from_old_location(database_path: Path) -> Path | None:
    """Move a database stored directly in ``$XDG_DATA_HOME`` to the path.

    The old location is the parent of the directory of
    ``database_path``. Returns the path that the database was moved
    from, or None if nothing was moved. Nothing is moved if there's
    already a database at ``database_path``, or if the file in the old
    location has no series table and so probably belongs to another
    program.
    """
    old_database_path = database_path.parent.parent / database_path.name
    if database_path.exists():
        return None
    if not has_series_table(old_database_path):
        return None
    database_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(old_database_path, database_path)
    return old_database_path


BACKUP_TIME_FORMAT: Final[str] = "%Y-%m-%d_%H-%M-%S"


def parse_backup_time(file_name: str, database_file_name: str) -> datetime | None:
    """Return when the backup with the file name was made.

    Returns None if the name isn't that of a backup of the database,
    e.g. ``2026-12-12_20-57-31_database.sqlite`` for ``database.sqlite``.
    """
    backup_suffix = f"_{database_file_name}"
    if not file_name.endswith(backup_suffix):
        return None
    time_text = file_name.removesuffix(backup_suffix)
    try:
        return datetime.strptime(time_text, BACKUP_TIME_FORMAT)
    except ValueError:
        return None


def remove_old_backups(database_path: Path) -> None:
    """Delete all but the newest ``N_BACKUPS`` backups of the database.

    Other files next to the database are left alone.
    """
    backups_with_times = []
    for path in database_path.parent.iterdir():
        backup_time = parse_backup_time(path.name, database_path.name)
        if backup_time is not None and path.is_file():
            backups_with_times.append((backup_time, path))

    backups_with_times.sort(reverse=True)
    old_backups_with_times = backups_with_times[N_BACKUPS:]
    for _, old_backup_path in old_backups_with_times:
        old_backup_path.unlink()


def backup_database(database_path: Path) -> None:
    """Copy the database to a dated file next to it and remove old copies.

    Does nothing if the directory of the database doesn't exist. At
    most ``N_BACKUPS`` copies are kept.
    """
    data_directory = database_path.parent
    if not data_directory.exists():
        # Nothing to backup if data directory doesn't exist
        return
    if database_path.exists():
        backup_time_text = datetime.now().strftime(BACKUP_TIME_FORMAT)
        backup_path = data_directory / f"{backup_time_text}_{database_path.name}"
        shutil.copyfile(database_path, backup_path)
    remove_old_backups(database_path)


class SeriesLibrary:
    """The series that the user follows, as stored in a database."""

    def __init__(self, connection: apsw.Connection) -> None:
        self.connection = connection

    def add(self, series: Series) -> None:
        """Store a series.

        :raises SeasonwatchException: If a stored series has the same ID
            or the same title. Nothing is stored then.
        """
        with self.connection:
            cursor = self.connection.cursor()
            for stored_tmdb_id, stored_title in cursor.execute(
                f"""
                SELECT tmdb_id, title
                FROM {SERIES_TABLE}
                WHERE tmdb_id = :tmdb_id OR title = :title;
                """,
                {"tmdb_id": series.tmdb_id, "title": series.title},
            ):
                if stored_tmdb_id == series.tmdb_id:
                    raise SeasonwatchException(
                        f"'{stored_title}' already has the TMDB ID {stored_tmdb_id}."
                    )
                raise SeasonwatchException(
                    f"There is already a show called '{stored_title}', with the "
                    f"TMDB ID {stored_tmdb_id}."
                )
            cursor.execute(
                f"""
                INSERT INTO {SERIES_TABLE} (
                    tmdb_id,
                    title,
                    last_watched_season
                )
                VALUES(:tmdb_id, :title, :last_watched_season);
                """,
                asdict(series),
            )

    def remove(self, series: Series) -> None:
        """Remove the stored series that has the TMDB ID of ``series``, if any."""
        with self.connection:
            self.connection.cursor().execute(
                f"DELETE FROM {SERIES_TABLE} WHERE tmdb_id = :tmdb_id;",
                {"tmdb_id": series.tmdb_id},
            )

    def step_up(self, series: Series) -> None:
        """Increase the last watched season of the stored series by one.

        The stored series is found by its TMDB ID, so the rest of
        ``series`` doesn't have to match what is stored.
        """
        with self.connection:
            self.connection.cursor().execute(
                f"""
                UPDATE {SERIES_TABLE}
                SET last_watched_season = last_watched_season + 1
                WHERE tmdb_id = :tmdb_id;
                """,
                {"tmdb_id": series.tmdb_id},
            )

    def read_all_series(self) -> list[Series]:
        """Return all stored series, in the order that they were added."""
        all_series = []
        for tmdb_id, title, last_watched_season in self.connection.cursor().execute(
            f"""
            SELECT tmdb_id, title, last_watched_season
            FROM {SERIES_TABLE}
            ORDER BY rowid;
            """
        ):
            all_series.append(
                Series(
                    tmdb_id=tmdb_id,
                    title=title,
                    last_watched_season=last_watched_season,
                )
            )
        return all_series
