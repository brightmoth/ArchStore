# ArchStore – Detailed Project Description

**Project:** ArchStore  
**Type:** Linux Desktop Application / Software Centre  
**Target Platform:** Arch Linux and Arch-based distributions  
**Language:** Python  
**GUI Framework:** PySide6 (Qt for Python)  
**Package Management:** Pacman  
**Optional AUR Integration:** Yay  

---

# 1. Introduction

## 1.1 Overview

ArchStore is a modern graphical software centre developed specifically for Arch Linux.

The application provides a centralised location where users can discover, search, inspect, install, update and uninstall software available through the Arch Linux package ecosystem.

ArchStore uses existing package management tools, primarily Pacman, with optional integration for Yay to provide access to the Arch User Repository (AUR).

The goal is not to replace traditional package management or hide how Arch Linux works. Instead, ArchStore provides a graphical interface that makes software discovery and management more convenient while retaining the flexibility and transparency of the existing package management system.

The application should feel like a native desktop application rather than a website running inside a window.

## 1.2 Problem Statement

Arch Linux provides access to an extensive software ecosystem through its official repositories and the AUR.

However, discovering software and managing packages generally requires familiarity with terminal commands.

Although this approach is powerful, it can make certain tasks less convenient, particularly:

- Discovering unfamiliar applications.
- Finding software based on its purpose rather than its package name.
- Comparing multiple packages.
- Inspecting package information.
- Identifying upstream developers and package maintainers.
- Managing installed software.
- Understanding available updates.

ArchStore aims to address these usability issues through a dedicated graphical interface.

## 1.3 Project Goals

The application should:

1. Simplify software discovery.
2. Provide a centralised package catalogue.
3. Support official Arch repositories through Pacman.
4. Provide optional AUR access through Yay.
5. Present useful developer and package information.
6. Offer straightforward installation and removal.
7. Provide installed software management.
8. Display available updates.
9. Maintain a clean and minimal interface.
10. Preserve the safety and reliability of Arch Linux package management.

---

# 2. Target Audience

ArchStore is primarily intended for:

- Arch Linux desktop users.
- Users who prefer graphical package management.
- Developers searching for development tools.
- Linux enthusiasts exploring new software.
- Users who want a convenient overview of installed packages.
- Users who want access to both official repositories and AUR packages.

The application should be approachable for newer Arch users without restricting experienced users.

---

# 3. Application Design

## 3.1 Visual Direction

ArchStore should have a modern, minimal and professional appearance.

The interface should prioritise usability over decoration.

### Design characteristics

- Clean layouts.
- Consistent spacing.
- Clear typography.
- Subtle borders and separators.
- Rounded corners used sparingly.
- Restrained use of accent colours.
- Consistent iconography.
- Smooth but subtle transitions.
- Clear visual hierarchy.

Avoid excessive gradients, animations, shadows or decorative elements.

The application should feel lightweight and responsive.

## 3.2 Theme

The initial design should support:

- Dark mode.
- Light mode.

The theme should be consistent across every page and component.

A central styling system should control colours, typography, spacing, borders and component appearance.

## 3.3 Main Window Layout

The main window should use three primary interface elements:

**Navigation Sidebar**

A persistent sidebar containing the application's main navigation.

**Main Content Area**

The central area displaying the selected page.

**Contextual Information**

Package information, dialogs and other contextual elements should appear within the main application window where practical.

The application should avoid unnecessary separate windows.

---

# 4. Navigation and Main Pages

## 4.1 Home

The Home page is the starting point of ArchStore.

Its purpose is to help users discover software without needing to know the exact package name.

### Layout

At the top of the page:

- ArchStore branding.
- Search bar.
- Optional system status information.

Below the search bar, display curated package sections.

### Suggested sections

**Featured Software**

A selection of useful applications across different categories.

**Development Tools**

Examples:
- Visual Studio Code.
- Git.
- Python.
- GCC.
- Docker.
- Neovim.

**System Utilities**

Examples:
- htop.
- fastfetch.
- btop.
- Timeshift, where available.
- Disk and system management utilities.

**Internet and Communication**

Examples:
- Firefox.
- Chromium.
- Thunderbird.
- Telegram Desktop.

**Multimedia**

Examples:
- VLC.
- OBS Studio.
- GIMP.
- Audacity.

**Gaming**

Examples:
- Steam.
- Lutris.
- Heroic Games Launcher.

These examples are illustrative. The application must verify package availability through its configured package sources rather than hardcoding package availability.

### Package Cards

Each card should contain:

- Application icon.
- Package name.
- Short description.
- Package source indicator.
- Installed status.

Cards should be clickable and open the relevant package details page.

The Home page should not become an overwhelming list of packages.

---

## 4.2 Discover

Discover is the main software browsing page.

It should provide access to the available package catalogue.

### Core functionality

- Search packages.
- Browse available packages.
- Filter by package source.
- Filter by installation status.
- Browse categories.
- Open package details.

### Package Sources

The user should be able to choose between:

- All sources.
- Official repositories.
- AUR.

Official and AUR results must be visually distinguishable.

### Sorting

Potential sorting options:

- Alphabetical.
- Recently added, where reliable data exists.
- Installed first.
- Package name.

Popularity sorting should only be introduced if trustworthy popularity information is available.

---

## 4.3 Installed

The Installed page displays packages currently installed on the system.

It provides an overview of the software environment.

### Information displayed

- Package name.
- Description.
- Version.
- Package source.
- Installation status.

### Functionality

Users should be able to:

- Search installed packages.
- Filter by source.
- Open package details.
- Uninstall packages.
- Identify available updates.

The page should distinguish between explicitly installed packages and dependencies where possible.

System-critical packages should not be treated like ordinary desktop applications.

---

## 4.4 Updates

The Updates page provides an overview of available software updates.

### Information displayed

For each package:

- Package name.
- Installed version.
- Available version.
- Package source.

### Functionality

- Check for updates.
- View available updates.
- Perform a full system upgrade.
- Display update progress.
- Display operation results.

### Arch Linux Update Behaviour

Arch Linux follows a rolling-release model.

ArchStore must respect this.

The application must not encourage partial system upgrades.

System updates should use the appropriate full upgrade mechanisms:

- Pacman for official repositories.
- Yay for supported AUR update workflows.

The application should clearly explain that a system-wide update can affect multiple packages and may require user intervention.

---

## 4.5 Categories

Categories provide an alternative to searching for software by name.

Suggested categories:

| Category | Examples |
|---|---|
| Development | Git, Python, GCC, Neovim |
| System | htop, btop, fastfetch |
| Internet | Firefox, Chromium |
| Multimedia | VLC, GIMP, OBS |
| Gaming | Steam, Lutris |
| Security | Wireshark, Nmap |
| Office | LibreOffice |
| Utilities | Archive managers, file utilities |

Categories should be based on available metadata and curated mappings where necessary.

A package may belong to multiple categories.

The application should not assume that Pacman provides a complete application-category system.

---

## 4.6 Settings

Settings should provide control over application behaviour.

Initial settings:

**Package Management**
- Detect Pacman.
- Detect Yay.
- Enable or disable AUR support.
- Configure package source preferences.

**Appearance**
- Dark theme.
- Light theme.
- System theme.

**Search**
- Default package source.
- Search behaviour.
- Search filtering preferences.

**General**
- Startup behaviour.
- Logging preferences.
- Application information.

Settings should remain simple and avoid exposing unnecessary technical options.

---

# 5. Search System

## 5.1 Purpose

Search is one of the most important features of ArchStore.

Users should be able to find software even if they do not know its exact package name.

For example, searching for:

- `video editor`
- `code editor`
- `system monitor`
- `terminal`
- `image editing`
- `network analysis`

Should help users discover relevant packages.

## 5.2 Search Sources

Search should query:

- Official Arch Linux repositories.
- AUR, if Yay support is enabled.

Search results should identify the source of each package.

## 5.3 Search Filters

Provide filters for:

- All.
- Official.
- AUR.
- Installed.
- Not installed.

## 5.4 Search Behaviour

Search should:

- Support partial package names.
- Search package descriptions.
- Return relevant results.
- Avoid unnecessary repeated system calls.
- Provide useful feedback when no results are found.
- Remain responsive during searches.

A debounce mechanism and caching should be considered.

## 5.5 Search Result Cards

Each search result should display:

- Icon.
- Package name.
- Short description.
- Source.
- Installed status.

Clicking a result opens the package details page.

---

# 6. Package Details

The Package Details page is one of ArchStore's most important features.

Its purpose is to provide enough information for users to understand a package before installing it.

## 6.1 General Information

Display:

- Package name.
- Application icon.
- Description.
- Version.
- Source.
- Installation status.

## 6.2 Developer Information

ArchStore should make developer information particularly accessible.

Where available, display:

- Upstream developer.
- Software publisher or organisation.
- Package maintainer.
- Official website.
- Source code repository.
- GitHub or GitLab link.

The upstream developer and Arch package maintainer must be represented separately.

The information should come from reliable package metadata or upstream sources.

Never invent developer names or links.

## 6.3 Technical Information

Display:

- Dependencies.
- Package size.
- Installed size.
- License.
- Architecture.
- Repository.
- Package URL.

Only show information that is actually available.

## 6.4 External Links

Provide links where available:

- Official website.
- Source code.
- Documentation.
- AUR page.

External links should open using the user's preferred browser.

## 6.5 Package Actions

Depending on the package state, provide:

- Install.
- Uninstall.
- Update.

The interface should clearly indicate the current installation status.

---

# 7. Package Management System

## 7.1 Pacman

Pacman is the foundation of ArchStore.

It should handle:

- Official package searches.
- Package information retrieval.
- Installed package detection.
- Package installation.
- Package removal.
- System updates.

ArchStore must rely on Pacman for the actual package operations.

It must not attempt to implement its own package installation mechanism.

## 7.2 Yay

Yay provides optional AUR functionality.

When available, it should support:

- AUR searching.
- AUR package information.
- Package installation.
- Package removal.
- AUR updates.

If Yay is unavailable, ArchStore should remain fully functional for official repositories.

The user should be informed that AUR packages are community-submitted and require additional trust and inspection.

## 7.3 Package Source Identification

Every package should have an identifiable source.

Use clear labels:

- Official.
- AUR.

Never confuse an official package with an AUR package.

## 7.4 Package Data Model

ArchStore should maintain a consistent representation of package information.

Suggested fields:

| Field | Description |
|---|---|
| name | Package name |
| version | Package version |
| description | Package description |
| source | Official or AUR |
| installed | Installation status |
| developer | Upstream developer |
| maintainer | Package maintainer |
| website | Upstream website |
| repository_url | Source code location |
| dependencies | Package dependencies |
| license | Software license |
| download_size | Download size |
| installed_size | Installed size |
| architecture | Supported architecture |

Fields may be optional when metadata is unavailable.

---

# 8. Installation and Removal Experience

## 8.1 Installation

The installation experience should be straightforward.

Expected workflow:

1. User finds a package.
2. User opens its details.
3. User selects Install.
4. ArchStore presents an installation confirmation.
5. The package name and source are displayed.
6. Relevant dependency changes are communicated where possible.
7. User confirms.
8. The appropriate package manager performs the operation.
9. Progress is displayed.
10. The package status is refreshed.

## 8.2 Uninstallation

Expected workflow:

1. User opens an installed package.
2. User selects Uninstall.
3. ArchStore displays a confirmation.
4. Relevant removal information is displayed.
5. User confirms.
6. The package manager performs the operation.
7. The interface refreshes.

Removal operations should be conservative.

ArchStore should not automatically remove unrelated packages or important system dependencies.

## 8.3 Progress Interface

During package operations, display:

- Current operation.
- Package name.
- Package manager output.
- Current status.
- Error information, if applicable.

The interface must remain responsive.

## 8.4 Privileges

Administrative operations must use an appropriate authorization mechanism.

The entire application must never run as root.

Use Polkit or another suitable system authorization approach.

---

# 9. System Integration

ArchStore should integrate with the existing Linux environment.

### Required detection

- Arch Linux compatibility.
- Pacman availability.
- Yay availability.
- Package database availability.
- System architecture.

### Optional integration

- Desktop notifications.
- System tray indicator.
- Automatic update checks.
- Desktop environment theme detection.

Optional integrations should never become hard requirements.

---

# 10. Technical Architecture

## 10.1 General Architecture

The application should use a layered architecture.

**Presentation Layer**

Responsible for:
- Windows.
- Pages.
- Widgets.
- Navigation.
- User interactions.

**Application / Service Layer**

Responsible for:
- Search logic.
- Package discovery.
- Package state.
- Package operations.
- Metadata handling.

**Integration Layer**

Responsible for:
- Pacman.
- Yay.
- Polkit.
- System information.
- Process execution.

**Data Layer**

Responsible for:
- Package models.
- Application configuration.
- Cached metadata.
- Logging.

The GUI must not directly execute arbitrary package management commands.

## 10.2 Responsiveness

All long-running operations should execute outside the GUI thread.

Use Qt worker threads, signals and slots, or an equivalent approach.

This applies to:

- Repository searches.
- Package information retrieval.
- Installation.
- Removal.
- Update checks.
- System upgrades.

## 10.3 Error Handling

The application should handle:

- Missing Pacman.
- Missing Yay.
- Network errors.
- Package not found.
- Authorization failures.
- Package manager lock conflicts.
- Failed installations.
- Interrupted operations.
- Invalid package metadata.

Errors should be understandable to users while retaining detailed logs for troubleshooting.

---

# 11. Security and Reliability

ArchStore interacts with sensitive system functionality.

Security must be considered throughout development.

Requirements:

- Never run the GUI as root.
- Never use shell-interpolated user input.
- Use subprocess argument lists.
- Keep `shell=False`.
- Validate package names.
- Require user confirmation.
- Clearly distinguish AUR packages.
- Respect package manager locking.
- Prevent conflicting package operations.
- Preserve Pacman safeguards.
- Avoid partial system upgrades.
- Handle interrupted operations safely.

AUR installation should be treated as a distinct trust decision.

Where practical, users should be able to inspect the PKGBUILD before proceeding.

---

# 12. Performance Requirements

ArchStore should feel lightweight and responsive.

Priorities:

- Fast application startup.
- Responsive navigation.
- Efficient package searches.
- Sensible metadata caching.
- Minimal unnecessary background activity.
- Low memory consumption.
- No frozen GUI during package operations.

Avoid continuously polling package managers without a clear reason.

Cache data only when appropriate and provide a way to refresh stale information.

---

# 13. Future Features

These features are not required for the initial release but could improve ArchStore over time.

## 13.1 Enhanced Package Discovery

- More advanced search ranking.
- Better category recommendations.
- Related software suggestions.
- Alternative package recommendations.

## 13.2 Package Comparison

Allow users to compare packages based on:

- Description.
- Version.
- Source.
- Maintainer.
- Dependencies.
- Upstream website.

## 13.3 Application Recognition

Where metadata permits, recognise graphical applications and display their actual application icons rather than generic package icons.

## 13.4 Package History

Provide a view of recent package operations:

- Installed packages.
- Removed packages.
- Updated packages.
- Operation timestamps.

This should use reliable system information rather than maintaining misleading or incomplete history.

## 13.5 Advanced Package Information

An optional advanced view could display:

- Full package metadata.
- Dependency trees.
- Reverse dependencies.
- Package build information.
- Repository details.

The normal interface should remain minimal.

---

# 14. Development Priorities

Development should follow a gradual implementation strategy.

| Priority | Feature | Importance |
|---|---|---|
| 1 | Main application interface | Essential |
| 2 | Pacman integration | Essential |
| 3 | Package searching | Essential |
| 4 | Package details | Essential |
| 5 | Installation and removal | Essential |
| 6 | Installed packages | Essential |
| 7 | AUR integration | High |
| 8 | Developer information | High |
| 9 | Updates management | High |
| 10 | Categories and discovery | Medium |
| 11 | Settings and themes | Medium |
| 12 | Advanced package information | Future |

The first usable version should focus on official repository packages.

AUR support should be introduced after the core Pacman functionality is reliable.

---

# 15. Definition of Success

ArchStore can be considered a successful first release when users can:

1. Launch the application on Arch Linux.
2. Browse official repository packages.
3. Search by package name and description.
4. View detailed package information.
5. Identify upstream developers and package maintainers where available.
6. Install official packages.
7. Uninstall installed packages.
8. View installed software.
9. Check for available updates.
10. Perform a full system upgrade safely.
11. Use the application without requiring Yay.
12. Access AUR functionality when Yay is installed.

The interface should be stable, responsive and visually consistent.

---

# 16. Overall Vision

ArchStore is intended to make the Arch Linux software ecosystem easier to explore and manage.

It should combine the convenience of a graphical software store with the flexibility and transparency of Pacman and the AUR.

The application should not hide the technical foundations of Arch Linux. Instead, it should present them in a way that is accessible, understandable and convenient.

The most important differentiating feature is the emphasis on package discovery and information.

Users should not simply be able to install an application. They should also be able to understand what it does, who develops it, who maintains its Arch package and where its source code can be found.

**ArchStore – Discover, understand and manage your Arch Linux software.**
