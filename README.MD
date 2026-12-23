# ArchStore

**A modern, minimal software centre for Arch Linux.**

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
| UI Styling | Qt Stylesheets (QSS) |
| Package Manager | Pacman |
| AUR Integration | Yay |
| System Integration | Linux utilities / Polkit |
| Testing | pytest |
| Configuration | JSON / TOML |

### Why Python and PySide6?

Python provides a straightforward development environment on Linux, while PySide6 offers a mature graphical framework with extensive desktop application capabilities.

This combination allows ArchStore to maintain a modular architecture while providing a responsive and polished interface.

---

## Project Structure

The project follows a modular architecture to separate the graphical interface, package management and system integration.

```text
archstore/
│
├── archstore.py
├── requirements.txt
├── README.md
├── AGENTS.md
├── DETAILS.MD
│
├── src/
│   ├── core/
│   ├── package_manager/
│   │   ├── pacman.py
│   │   ├── yay.py
│   │   └── package_service.py
│   │
│   ├── system/
│   │
│   ├── ui/
│   │   ├── pages/
│   │   ├── components/
│   │   └── styles/
│   │
│   ├── services/
│   └── utils/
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

### Clone the Repository

```bash
git clone https://github.com/brightmoth/ArchStore.git
cd ArchStore
```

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
python archstore.py
```

ArchStore refuses to run as root. Pacman operations use `pkexec`/Polkit, while AUR
operations open an available terminal so Yay can handle build review and prompts.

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
