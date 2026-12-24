# ArchStore Summary

## Overview

ArchStore is an unofficial community software centre for Arch Linux. It uses
Python and PySide6 with Qt Quick/QML for discovery, package inspection,
installation, updates and system package management.

It acts as a graphical frontend to Pacman and optionally Yay. It does not
replace either package manager.

## Identity

- Discover software without needing to know a Pacman package name.
- Understand source, maintainer, dependencies and installation impact.
- Manage official and AUR software transparently.
- Never surprise users with destructive package changes.

## Supported systems

- Arch Linux: supported for release verification.
- Arch-based distributions: best effort.

## Technology

| Area | Technology |
|---|---|
| Language | Python 3 |
| GUI | PySide6, Qt Quick, QML, Qt Quick Controls |
| Official packages | Pacman |
| AUR | Yay |
| Updates | checkupdates / pacman |
| Privileges | Polkit |
| Settings | JSON |
| History/cache | SQLite |
| Metadata | Pacman data; AppStream planned |
| Testing | unittest / pytest |

## Architecture

- QML provides presentation and user interaction.
- Python QObject controllers expose properties and actions to QML.
- Backend adapters handle Pacman and Yay commands.
- SQLite stores favourites, search history, recently viewed packages and
  operation history.
- Package-manager data remains the source of truth for installed state.
- All command arguments use subprocess argument lists and package-name
  validation.

## Implemented

- QML application shell and navigation.
- Repository search and package details.
- Installed-package browsing.
- Official installation and removal through Polkit.
- Full system upgrade confirmation.
- Optional Yay/AUR terminal operations.
- Update and download-size display.
- Optional dependency installation.
- SQLite-backed favourites and activity history.
- Package-operation locking and live output.
- Search, cache, and detail refresh behavior.
- Desktop and command-line installation.
- In-app AUR PKGBUILD review and makepkg build flow.
- SQLite profile, collection and package-history storage.
- AUR RPC metadata and package provenance.

## Verification status

Core features, installation and package operations have been reported clean on a
real Arch environment by the user. Unit tests cover parsers and SQLite behavior.
QML compilation and application loading are smoke-tested.

## Security

- The GUI never runs as root.
- Official operations require explicit confirmation and Polkit authorization.
- AUR builds are reviewed in-app and run under the normal user.
- Partial upgrades are not performed.
- Package database locks are reported and never deleted automatically.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for the prioritized implementation and testing plan.
