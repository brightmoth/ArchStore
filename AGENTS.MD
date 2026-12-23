# AGENTS.md – ArchStore

> Project instructions for AI coding agents working on ArchStore.

## 1. Project Identity

**Project Name:** ArchStore  
**Application Type:** Linux Desktop Software Centre  
**Target Platform:** Arch Linux and Arch-based distributions  
**Primary Language:** Python  
**GUI Framework:** PySide6 (Qt for Python)  
**Package Manager:** Pacman  
**Optional AUR Support:** Yay  

### Project Description

ArchStore is a modern, minimal graphical software centre designed specifically for Arch Linux.

Its purpose is to provide an intuitive way to discover, search, inspect, install, update and uninstall applications, development tools, utilities and other software available through the Arch Linux package ecosystem.

The application acts as a graphical frontend for existing package management tools rather than attempting to replace them.

Its primary integrations are:

- Pacman – Official Arch Linux repositories and package management.
- Yay – Optional access to the Arch User Repository (AUR).

The application should combine the convenience of a traditional graphical app store with the transparency and control expected from Arch Linux.

---

## 2. Core Principles

All development decisions should follow these principles.

### 2.1 Minimalism

The interface must be clean, modern and easy to navigate.

Avoid:
- Unnecessary interface elements.
- Excessive animations.
- Cluttered layouts.
- Overcomplicated navigation.
- Excessive information on package cards.

Prioritise:
- Clear typography.
- Consistent spacing.
- Simple navigation.
- Readable package information.
- A consistent visual language.

### 2.2 Functionality First

ArchStore must be a functional package manager frontend, not just a visual mockup.

Features should integrate with actual system package management tools.

Do not implement fake installation processes or simulated package information in production functionality.

Mock data is acceptable during early UI development, but it must be clearly separated from real package data.

### 2.3 Arch Linux Compatibility

Use existing Arch Linux utilities and package management mechanisms.

Do not reinvent Pacman functionality unnecessarily.

Respect Arch Linux conventions, including its rolling-release update model.

### 2.4 Transparency

Users must understand what the application is doing.

Display:
- Package source.
- Installation status.
- Package manager being used.
- Installation progress.
- Relevant errors.
- Package information before installation.

Never silently perform potentially destructive package operations.

### 2.5 Maintainability

Use a modular architecture.

Keep GUI code separate from package management, system integration and application logic.

Avoid putting the entire application into one Python file.

---

## 3. Technology Stack

Use the following technologies unless there is a clear technical reason to change them.

| Component | Technology |
|---|---|
| Language | Python 3 |
| GUI | PySide6 |
| UI Styling | Qt Stylesheets (QSS) |
| Package Management | Pacman |
| AUR Integration | Yay |
| System Commands | Python subprocess |
| Configuration | JSON or TOML |
| Privilege Management | Polkit / suitable system authorization |
| Testing | pytest |

### Important Technology Requirements

- Use PySide6 for the desktop interface.
- Prefer native Qt functionality where practical.
- Avoid unnecessary external dependencies.
- Use Python's standard library whenever possible.
- Keep the application compatible with standard Arch Linux installations.
- Do not require a particular desktop environment.
- Do not assume GNOME, KDE or another specific desktop environment is installed.

---

## 4. Application Architecture

Use a modular architecture that separates the user interface from system functionality.

Suggested project structure:

```text
archstore/
│
├── main.py
├── requirements.txt
├── README.md
├── AGENTS.md
│
├── src/
│   ├── __init__.py
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── application.py
│   │   ├── config.py
│   │   └── constants.py
│   │
│   ├── package_manager/
│   │   ├── __init__.py
│   │   ├── pacman.py
│   │   ├── yay.py
│   │   ├── package_service.py
│   │   └── package_models.py
│   │
│   ├── system/
│   │   ├── __init__.py
│   │   ├── privileges.py
│   │   ├── system_info.py
│   │   └── process_manager.py
│   │
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── main_window.py
│   │   │
│   │   ├── pages/
│   │   │   ├── home_page.py
│   │   │   ├── discover_page.py
│   │   │   ├── installed_page.py
│   │   │   ├── updates_page.py
│   │   │   ├── categories_page.py
│   │   │   └── settings_page.py
│   │   │
│   │   ├── components/
│   │   │   ├── sidebar.py
│   │   │   ├── search_bar.py
│   │   │   ├── package_card.py
│   │   │   ├── package_details.py
│   │   │   ├── install_dialog.py
│   │   │   └── progress_dialog.py
│   │   │
│   │   └── styles/
│   │       ├── theme.qss
│   │       └── style_manager.py
│   │
│   ├── services/
│   │   ├── search_service.py
│   │   ├── package_service.py
│   │   └── metadata_service.py
│   │
│   └── utils/
│       ├── logging.py
│       └── helpers.py
│
├── tests/
│   ├── test_pacman.py
│   ├── test_yay.py
│   ├── test_search.py
│   └── test_package_service.py
│
└── assets/
    ├── icons/
    └── images/
```

This is the intended architectural direction, not a requirement to create every file immediately.

Only introduce modules when they are needed.

---

## 5. Package Management

### 5.1 Pacman Integration

Pacman is the primary package manager.

Use Pacman to retrieve information about official repository packages and installed software.

Relevant commands include:

| Purpose | Command |
|---|---|
| Search repositories | `pacman -Ss` |
| Package information | `pacman -Si` |
| Installed package information | `pacman -Qi` |
| List installed packages | `pacman -Q` |
| Check available updates | `pacman -Qu` |
| Synchronise package databases | `pacman -Sy` |
| Install package | `pacman -S` |
| Remove package | `pacman -R` |
| Full system upgrade | `pacman -Syu` |

Use structured output parsing where practical.

Do not assume package command output will always have identical formatting across every version.

### 5.2 Yay Integration

Yay is an optional dependency.

The application must function normally without it.

When Yay is available, enable:

- AUR searching.
- AUR package information.
- AUR installation.
- AUR package removal.
- AUR updates.

Detect Yay availability at application startup or when the AUR source is requested.

If unavailable, display an informative message rather than crashing.

Clearly distinguish AUR packages from official repository packages.

### 5.3 Package Source Identification

Every package should have a clearly identified source.

Supported source types:

- Official repository.
- AUR.

Never present an AUR package as an official Arch Linux package.

### 5.4 Package Information Model

Use a consistent internal package representation.

A package model should support:

```python
class Package:
    name: str
    version: str
    description: str
    source: str
    installed: bool
    developer: str | None
    maintainer: str | None
    website: str | None
    repository_url: str | None
    dependencies: list
    license: str | None
    download_size: int | None
```

Additional fields can be introduced as the application develops.

Important distinction:

The upstream developer and Arch package maintainer are different roles. Display them separately whenever their information is available.

---

## 6. User Interface Requirements

### 6.1 General Design

The interface should resemble a modern desktop software centre.

Design direction:

- Minimal.
- Clean.
- Modern.
- Lightweight.
- Consistent.
- Desktop-oriented.

Avoid copying the interface of another software store directly.

Use a coherent visual identity for ArchStore.

### 6.2 Main Window

The main window should contain:

**Navigation Sidebar**
- Home.
- Discover.
- Installed.
- Updates.
- Categories.
- Settings.

**Main Content Area**

Displays the currently selected page.

**Search Bar**

Accessible from the main interface and preferably persistent across navigation.

Navigation should happen without repeatedly opening new windows.

Use Qt's appropriate navigation and stacked-widget functionality.

### 6.3 Home Page

The home page should help users discover software.

Potential sections:

- Featured applications.
- Popular software.
- Development tools.
- System utilities.
- Recently added packages, if reliable metadata is available.

Package cards should display:

- Application icon, if available.
- Package name.
- Short description.
- Package source.
- Installation status.

### 6.4 Discover Page

The Discover page is the primary package browsing interface.

It should provide:

- Searchable package catalogue.
- Package cards.
- Source filters.
- Installed-state filters.
- Category browsing.

Search results should distinguish between official repositories and AUR packages.

### 6.5 Package Details

Clicking a package should open a detailed information view.

Display:

**General**
- Package name.
- Icon or application logo.
- Description.
- Version.
- Installation status.
- Package source.

**Developer Information**
- Upstream developer.
- Package maintainer.
- Official website.
- Source code repository.
- AUR package page, when applicable.

**Technical Information**
- Dependencies.
- Package size.
- License.
- Architecture.
- Installation information.

**Actions**
- Install.
- Uninstall.
- Update.
- Open Website.
- View Source Code.

Only display information that can be reliably retrieved.

Do not invent developer information or assume that every package has an upstream GitHub repository.

### 6.6 Installed Page

Display all installed packages.

Provide:
- Search.
- Source filtering.
- Package details.
- Uninstall functionality.
- Version information.

### 6.7 Updates Page

Display available package updates.

Show:
- Package name.
- Installed version.
- Available version.
- Package source.

Support a system-wide update operation.

Arch Linux uses a rolling-release model. Always use a complete system upgrade rather than encouraging partial upgrades.

### 6.8 Settings

Settings should initially remain simple.

Potential options:

- Enable or disable AUR support.
- Search preferences.
- Theme selection.
- Application behaviour.
- Package manager detection.
- About ArchStore.

Do not introduce unnecessary settings.

---

## 7. Search Functionality

Search is one of ArchStore's most important features.

The search system should support:

- Package names.
- Partial package names.
- Package descriptions.
- Relevant keywords.
- Developer or maintainer information when available.

Provide filters for:

- All packages.
- Official repositories.
- AUR.
- Installed.
- Not installed.

Search should be responsive and avoid blocking the GUI.

Consider implementing a small debounce delay before triggering searches.

Cache appropriate package metadata to reduce unnecessary system calls.

---

## 8. Installation Workflow

All package operations must follow a consistent workflow.

### Installation

1. User searches for software.
2. User selects a package.
3. Package details are displayed.
4. User selects Install.
5. ArchStore displays a confirmation.
6. User confirms.
7. Appropriate package manager executes the operation.
8. Progress is displayed.
9. Results are reported.
10. Package status is refreshed.

### Uninstallation

1. User selects an installed package.
2. User selects Uninstall.
3. ArchStore displays a confirmation.
4. Relevant removal information is presented.
5. User confirms.
6. Package manager performs the operation.
7. Interface refreshes.

### Progress Reporting

Provide meaningful progress information.

Where possible, show:

- Current operation.
- Package being processed.
- Installation or removal output.
- Errors.
- Completion status.

Long-running operations must never block the GUI thread.

Use Qt worker threads, signals and slots, or an equivalent safe asynchronous design.

---

## 9. Security Requirements

Security is particularly important because ArchStore performs system-level operations.

Mandatory rules:

1. Never run the entire GUI as root.
2. Never use `sudo` as a general-purpose GUI execution mechanism.
3. Use Polkit or an appropriate system authorization mechanism.
4. Never silently install or remove packages.
5. Require confirmation for administrative operations.
6. Clearly identify AUR packages.
7. Never execute arbitrary user-provided shell strings.
8. Use `subprocess` with argument lists and `shell=False`.
9. Validate package names and command arguments.
10. Handle process failures and interrupted operations.
11. Prevent concurrent conflicting package manager operations.
12. Do not perform partial system upgrades.
13. Do not bypass package manager safeguards.

For AUR packages, make the user aware that installation involves community-provided build scripts.

Where practical, provide access to the PKGBUILD before installation.

---

## 10. Development Guidelines

When writing or modifying code:

### Python Standards

- Use clear, descriptive naming.
- Follow PEP 8.
- Use type hints where practical.
- Write small, reusable functions.
- Avoid unnecessary complexity.
- Use appropriate exception handling.
- Document non-obvious logic.
- Avoid global state where possible.

### PySide6 Standards

- Keep widgets modular.
- Separate presentation from business logic.
- Use signals and slots appropriately.
- Avoid blocking the main GUI thread.
- Reuse components instead of duplicating widgets.
- Maintain consistent styling.

### Architecture Standards

- Keep package management separate from GUI code.
- Keep system operations separate from presentation.
- Use services for shared functionality.
- Use a consistent package data model.
- Avoid unnecessary dependencies between modules.

### Code Quality

- Test package management functionality independently.
- Mock system commands during unit tests.
- Never require actual package installation for normal unit tests.
- Handle missing dependencies gracefully.
- Keep the application functional when optional integrations are unavailable.

---

## 11. Development Roadmap

Develop ArchStore incrementally.

Do not attempt to implement the entire application at once.

### Phase 1 – Application Foundation

- Set up Python project.
- Configure PySide6.
- Create main window.
- Implement sidebar.
- Implement navigation.
- Establish application styling.
- Create placeholder pages.

**Milestone:** A functional desktop application with a complete basic navigation structure.

### Phase 2 – Pacman Integration

- Implement Pacman detection.
- Retrieve installed packages.
- Search official repositories.
- Retrieve package information.
- Build package models.
- Display real package information.

**Milestone:** Users can search and browse real official Arch Linux packages.

### Phase 3 – Installation Management

- Implement installation.
- Implement uninstallation.
- Add confirmation dialogs.
- Add progress reporting.
- Add error handling.
- Refresh package information after operations.

**Milestone:** Users can manage official packages through the GUI.

### Phase 4 – Package Discovery

- Improve package cards.
- Implement categories.
- Improve search and filtering.
- Add developer information.
- Add upstream website and repository links.
- Improve package details.

**Milestone:** A usable and polished software discovery experience.

### Phase 5 – AUR Support

- Detect Yay.
- Implement AUR searching.
- Retrieve AUR package information.
- Add AUR installation.
- Add AUR removal.
- Distinguish package sources.
- Add appropriate safety warnings.

**Milestone:** Users can access both official repositories and the AUR.

### Phase 6 – Updates

- Retrieve available updates.
- Display update information.
- Implement full system upgrades.
- Provide progress reporting.
- Handle failures.

**Milestone:** Basic system package updates through ArchStore.

### Phase 7 – Final Polish

- Improve interface consistency.
- Implement settings.
- Improve error handling.
- Add tests.
- Optimise search performance.
- Improve documentation.
- Test on a clean Arch Linux installation.

**Milestone:** A stable first release.

---

## 12. Instructions for AI Coding Agents

When working on this project, follow these instructions.

### General Behaviour

- Read this document before making changes.
- Inspect the existing project structure before creating files.
- Understand existing implementations before replacing them.
- Preserve working functionality.
- Do not rewrite entire modules unnecessarily.
- Explain significant architectural decisions.
- Avoid introducing dependencies without a reason.
- Keep changes focused on the current development task.

### Development Process

For each feature:

1. Understand the requirement.
2. Inspect relevant existing code.
3. Identify the modules that need modification.
4. Plan the implementation.
5. Implement the feature.
6. Test the implementation.
7. Fix any regressions.
8. Update documentation where necessary.

### Important Restrictions

- Do not implement features that have not been requested unless they are necessary for the current implementation.
- Do not introduce unnecessary abstractions.
- Do not use placeholder data in completed functionality.
- Do not pretend that unsupported functionality works.
- Do not compromise security for implementation convenience.
- Do not make the interface unnecessarily complicated.
- Do not assume optional dependencies are installed.

### Communication

When completing a development task, provide:

- Summary of changes.
- Files created or modified.
- Features implemented.
- Tests performed.
- Known limitations.
- Suggested next development step.

If a technical decision could significantly affect the architecture, explain the options before making a major change.

---

## 13. Final Project Vision

ArchStore should become a lightweight, modern and reliable software centre specifically designed around the Arch Linux ecosystem.

It should make discovering and managing software straightforward without hiding the underlying package management system.

A user should be able to:

1. Open ArchStore.
2. Search for an application or tool.
3. Browse relevant results.
4. Select a package.
5. Inspect its developer, maintainer and technical information.
6. Install or uninstall it.
7. Track its installation status and updates.

All through a clean and consistent graphical interface.

**The guiding philosophy: Make Arch Linux software discovery and package management more accessible without sacrificing the control, transparency and reliability of Pacman.**
