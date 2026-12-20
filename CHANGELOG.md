# Changelog

## Unreleased

## [0.4.0] - 2026-12-20

### Breaking

- Removed the interactive conversion of TV shows from IMDb IDs to TMDB IDs. If
  your database still has shows with IMDb IDs, Seasonwatch tells you so and
  exits without changing anything. Run version 0.3.2 once to convert them
  before upgrading.
- `seasonwatch tv` takes what to do as a word instead of an option, e.g.
  `seasonwatch tv add` instead of `seasonwatch tv --add`. It needs exactly one
  of `add`, `remove`, `step-up` and `list`.
- The database is converted to a new layout the first time this version runs.
  Your TV shows are kept, and a backup is made first as usual, but earlier
  versions of Seasonwatch can't use the converted database.

### Changed

- `seasonwatch tv add` asks for the ID first and looks the TV show up on TMDB,
  so a wrong ID is caught when the show is added instead of at the next check.
  Adding a show therefore needs the TMDB token. If you leave the title empty,
  the show gets the name TMDB has for it.
- `seasonwatch tv list` shows the TV shows as plain columns under an
  underlined header instead of in a box. Seasonwatch no longer depends on
  `prettytable`.
- Seasonwatch no longer depends on `PyYAML`, which it didn't use.
- Notifications are shown with `notify-send` instead of `PyGObject`, so
  installing Seasonwatch no longer needs a C compiler and development headers.
  Without `notify-send`, Seasonwatch still prints the results, with a warning.
- Asking for help or setting the token no longer makes a backup of the
  database.

### Fixed

- Notifications are shown when Seasonwatch is run by cron, if the session bus is
  in `/run/user`, as it is with systemd.
- Adding a TV show with the ID or the title of a stored show is refused with a
  message. Before, the stored show was replaced without a word.
- Entering an ID or a season that isn't a number when adding a TV show gives
  an error message instead of a crash.
- Adding a TV show with an apostrophe in its title, e.g. "Grey's Anatomy", no
  longer crashes.
- A TV show that can't be looked up on TMDB, e.g. because the wrong ID was
  entered when adding it, no longer stops the other shows from being checked.
  The failure is reported for that show only, and Seasonwatch exits with
  status 1.
- With `XDG_DATA_HOME` set, the database and its backups are stored in a
  `seasonwatch` folder in it instead of directly in it. A database in the old
  place is moved the first time this version runs, unless it has no table of
  TV shows and so probably belongs to another program.
- Making a backup no longer crashes on the first run, and removes only old
  backups, never other files with "database" in their name.
- Installing Seasonwatch with Python 3.9 fails instead of giving a
  Seasonwatch that crashes on start, since the package now says that it needs
  Python 3.10.

## [0.3.2] - 2025-12-09

No changes.

## [0.3.1] - 2025-12-08

### Fixed

- Handle all exceptions that can happen when making GET requests, so that the
  user gets some information about the issue before terminating the application.
- Fix crash when air date not available.

## [0.3.0] - 2024-01-28

### Added

- It is now possible to interactively convert previously added TV shows from the
  IMDb format to the TMDB format (they have different IDs at each provider).
- Allow specifying TMDB token.

### Changed

- Use TMDB instead of IMDb as source of latest release data.
- Use user-specified XDG base directories for configuration and data.

### Fixed

- Create data directory before trying to add a database to it.
- Specify `requests` as dependency.
- Removed references to musical releases from the command-line interface since
  it is no longer supported.

### Breaking

- Changed database location from a hardcoded `.seasonwatch/database.sqlite` to
  `.local/share/seasonwatch/database.sqlite` or wherever your `XDG_DATA_HOME`
  points to. Also changed configuration location from
  `.config/seasonwatch/config` to `.config/seasonwatchrc` or wherever your
  `XDG_CONFIG_HOME` points to. This is to align with XDG base directory
  specification and respect user settings.

## [0.2.0] - 2023-05-31

### Added

- Ability to list the shows stored in the database.
- Ability to step up the "last watched" season numbers for TV shows.
- Ability to remove TV shows.

### Fixed

- Fix bug where Cinemagoer (dependency) could no longer get the release dates
  from the IMDb API by instead using "original air date".
- Store IMDb ID as TEXT in the SQLite database to prevent losing initial zeroes.

### Removed

- All music-related functionality.

## [0.1.0] - 2022-08-07

### Added

- Added ability to check for new seasons of TV shows
- Added database and logic to interact with it for storing all data about
  earlier checks etc.
- Added ability to check for new music.
- Added ability to configure Discogs token, adding new TV shows and new artists
  through the command line with the `configure` verb.
