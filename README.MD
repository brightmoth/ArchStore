# ArchStore

**A modern, minimal software centre for Arch Linux.**

## Known Issues

> Status: the current QML application is functional and has passed real-system
> testing for core launch, installation and package-operation workflows. The
> GTK4/libadwaita migration is under development on `migration/gtk4` and is not
> a release candidate.

- **Privileged helper review is pending independent authorization review.**
  The helper is allow-listed and root-only, but release use should wait for a
  separate Linux/Arch security review.
- **GTK migration is incomplete.** GTK package details and confirmations are
  not fully implemented yet, and Activity/AUR operation streaming is not fully
  wired to the Gio process manager.
- **AUR builds need real VM validation per package.** PKGBUILD review and
  `makepkg` run in-app; unusual build scripts, dependencies or prompts may
  still require additional handling.
- **AppStream metadata is optional.** Friendly names, icons, categories,
  screenshots and developer data only appear when local AppStream metadata
  provides them.
- **AppStream screenshot URLs are not guaranteed to be available or safe to
  cache.** Missing screenshots fall back to package text without a placeholder
  being invented.
- **Package classification is heuristic.** Applications, CLI tools and libraries
  are not completely mapped; `Kind=Package` is the safe fallback.
- **Synonym and fuzzy search are basic.** They are not semantic search and can
  return unrelated Pacman/AUR matches.
- **Update checks depend on system tools.** AUR checks require Yay;
  `checkupdates` from `pacman-contrib` provides safer official update data.
- **Mirror editing is not implemented.** ArchStore displays configured mirrors
  but does not regenerate or modify `pacman.d/mirrorlist`.
- **Package source comparison is incomplete.** Official and AUR versions are
  not yet displayed side-by-side with source and maintainer warnings.
- **Optional-dependency explanations are metadata-dependent.** Pacman text
  may lack a clear description or use providers with version constraints.
- **Package-history tracking begins when ArchStore records an operation.**
  Existing system package history is not reconstructable.
- **Snapshot support is detection/review only.** Automatic snapshot creation
  is not implemented.
- **Security advisories are not integrated.** Up-to-date or vulnerable status
  cannot be determined from Pacman/AUR metadata alone.
- **Community collections, plugins and remote management are not implemented.**
- **Accessibility verification is incomplete.** Basic QML screen-reader names
  exist, but keyboard-only and screen-reader testing needs further work.
- **Arch-based distribution support is best effort.** Behavior can differ when
  Pacman-compatible systems use alternate repositories or package tools.
- **QML and GTK dependencies must not be mixed in one process.** Run the QML
  entry or GTK entry separately; the migration branch is not yet feature parity.
- **Installation scripts require explicit administrative access.** Do not run
  them as root; Polkit handles privileged package operations.

ArchStore is a graphical software manager designed specifically for Arch Linux and Arch-based distributions. It provides a clean and intuitive way to discover, search, inspect, install, update and uninstall software through a graphical interface.

Built with Python and PySide6, ArchStore uses existing Arch Linux package management tools, primarily Pacman, with optional Yay integration for accessing the Arch User Repository (AUR).

The goal is to make software discovery and package management more accessible without sacrificing the flexibility, transparency and control of Arch Linux.

---

## Overview

ArchStore acts as a graphical frontend for the Arch Linux package ecosystem.

Instead of manually searching for package names and executing terminal commands, users can browse available software, inspect package information and manage installations from one centralised application.

A key focus is providing useful information about the software itself, including its developer, package maintainer, official website and source code repository where available.

ArchStore is not intended to replace Pacman or Yay. It builds upon these existing tools to provide a more convenient desktop experience.

## Features

### Software Discovery
- Browse available Arch Linux packages.
- Browse package cards and open them directly for full details.
- Sort results by name, source, or installation state.
- Use cached search and package metadata while results refresh in the background.
- Use `Ctrl+L` or `/` to focus search and `Escape` to leave package details.
- Browse every installed package with explicit, repository, and AUR status filters.
- Refresh installed package state and see live package-operation progress.
- Search by package name and description.
- Explore software categories.
- Discover development tools, utilities, multimedia applications and more.
- Filter packages by source.

### Package Information
- View detailed package descriptions.
- Display package versions.
- Identify package sources.
- View upstream developer information where available.
- View Arch package maintainers.
- Access official websites and source code repositories.
- Inspect dependencies and technical information.

### Package Management
- Install packages through a graphical interface.
- Uninstall installed packages.
- View installation status.
- Browse installed software.
- Check for available updates.
- Perform full system upgrades.

### Pacman Integration
- Official Arch Linux repository support.
- Package searching and information retrieval.
- Installed package detection.
- Installation and removal.
- System update management.

### AUR Integration
- Optional Yay support.
- Search AUR packages.
- View AUR package information.
- Install and remove AUR packages.
- Identify community-maintained packages.

AUR packages are clearly distinguished from official repository packages.

---

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3 |
| GUI Framework | PySide6 |
| UI Styling | QML themes and reusable Qt Quick components |
| Package Manager | Pacman |
| AUR Integration | Yay |
| System Integration | Linux utilities / Polkit |
| Testing | pytest |
| Configuration | JSON; SQLite for history, favourites and cache |

### Why Python and PySide6?

Python provides a straightforward development environment on Linux, while PySide6 offers a mature graphical framework with extensive desktop application capabilities.

This combination allows ArchStore to maintain a modular architecture while providing a responsive and polished interface.

---

## Project Structure

The project follows a modular architecture to separate the graphical interface, package management and system integration.

```text
archstore/
│
├── main.py
├── archstore.py
├── requirements.txt
├── README.md
├── AGENTS.md
├── DETAILS.MD
├── ROADMAP.md
├── SUMMARY.md
├── SECURITY.md
│
├── src/
│   ├── core/
│   │   └── application.py
│   ├── database/
│   │   └── database.py
│   └── ui/
│       └── main.qml
│
├── tests/
│
└── assets/
    ├── icons/
    └── images/
```

The structure may evolve as development progresses.

---

## Requirements

ArchStore is intended for:

- Arch Linux.
- Arch-based distributions with compatible Pacman functionality.
- Python 3.
- PySide6.
- Pacman.

Optional:

- Yay, for AUR functionality.
- Polkit, for appropriate administrative authorization.

AUR functionality will be unavailable if Yay is not installed, but official repository functionality should continue working normally.

---

## Installation

### Install on Arch Linux

After cloning the repository, run the installer:

```bash
git clone https://github.com/brightmoth/ArchStore.git
cd ArchStore
./install.sh
```

The installer verifies that pacman dependencies are present, copies the app into
`~/.local/share/archstore`, creates `~/.local/bin/archstore`, and adds an application
menu entry. Open **ArchStore** from the menu or run `archstore` in a terminal.

To remove it:

```bash
./install.sh --uninstall
```

To remove it and also delete saved settings and logs:

```bash
./install.sh --uninstall --purge
```

### Development Installation

### Create a Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run ArchStore

```bash
python main.py
```

ArchStore refuses to run as root. Pacman operations use `pkexec`/Polkit, while AUR
operations clone the selected package, show the PKGBUILD in-app and stream
`makepkg` build output inside ArchStore. The build is cancelled unless the
reviewed PKGBUILD is confirmed.

### Installing Yay

If Yay is missing, open **Settings** and select **Install Yay**. ArchStore asks for
confirmation, uses Polkit to ensure `git` and `base-devel` are installed, and then
opens a terminal in a temporary cloned Yay source directory. Review the PKGBUILD,
then type `BUILD` to run `makepkg -si`. The terminal is intentionally kept open for
review; ArchStore does not install or build in the background.

---

## Development Roadmap

ArchStore will be developed incrementally.

| Phase | Description | Status |
|---|---|---|
| 1 | Application foundation and GUI | Implemented |
| 2 | Pacman integration | Implemented |
| 3 | Package searching and information | Implemented |
| 4 | Installation and removal | Implemented |
| 5 | Improved package discovery | Implemented |
| 6 | AUR integration through Yay | Implemented |
| 7 | Updates management | Implemented |
| 8 | Settings and UI refinement | Implemented |
| 9 | Testing and initial release | In progress |

---

## Design Philosophy

ArchStore follows a few central principles:

**Minimalism**

A clean interface without unnecessary clutter or complicated navigation.

**Functionality**

Real package management functionality rather than simulated installations or placeholder features.

**Transparency**

Users should understand what they are installing, where it comes from and what operations are being performed.

**Reliability**

Existing Arch Linux package management tools should handle package operations.

**Accessibility**

Make software discovery and management easier without hiding the technical foundations of Arch Linux.

---

## Security Considerations

Because ArchStore interacts with system package management, security is an important part of development.

- The graphical application must never run as root.
- Administrative operations must use appropriate privilege escalation.
- Package installations and removals require user confirmation.
- AUR packages must be clearly identified.
- Package manager safeguards must be preserved.
- User input must never be executed as arbitrary shell commands.
- Partial system upgrades must be avoided.

ArchStore is a graphical frontend, not an alternative package manager.

---

## Project Documentation

Additional project documentation:

| File | Purpose |
|---|---|
| `README.md` | Project introduction, requirements and setup |
| `AGENTS.md` | Instructions and development guidelines for AI coding agents |
| `DETAILS.MD` | Full application specification and feature descriptions |
| `ROADMAP.md` | Implementation phases and release/testing gates |
| `SUMMARY.md` | Architecture, status and project overview |
| `SECURITY.md` | Security policy and vulnerability reporting |
| `SECURITY_REVIEW.md` | Privileged-helper release review checklist |
| `UI_changes_NEW.md` | Planned GTK4/libadwaita UI migration |

---

## Project Status

**Functional prototype**

ArchStore includes working Pacman search, package details, installed-package
browsing, update checks, Polkit-backed official operations, AUR detection, and
terminal-backed Yay operations. Real system testing is still required on Arch Linux.

---

## License

License to be determined.

---

## Vision

ArchStore aims to make discovering and managing software on Arch Linux a more convenient experience.

A user should be able to search for an application, inspect its developer and technical information, understand where it comes from and install it without needing to manually navigate package management commands.

**ArchStore – Discover, understand and manage your Arch Linux software.**
