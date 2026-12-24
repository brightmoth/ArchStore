# AGENTS.md - ArchStore

> Unofficial community project. Not affiliated with or endorsed by Arch Linux.

## Identity

ArchStore is a lightweight Arch Linux software centre for Pacman and optional
Yay integration. It is built with Python 3, PySide6, Qt Quick and QML.

## Before Changes

- Read `AGENTS.md`, `README.md`, `DETAILS.MD`, `UI_DESIGN.md`, `SUMMARY.md`
  and `ROADMAP.md`. Report any that are missing.
- Inspect the existing code and tests.
- Keep changes focused and preserve working features.
- Ask before changing privileged code, Polkit policies or the installer, or
  before adding a dependency.
- If documents conflict with each other or with the code, say so. Safety rules
  in this file take priority.

## Architecture

- The primary graphical interface uses Qt Quick/QML and Qt Quick Controls.
- Python is responsible for package operations, package data, configuration,
  logging and system integration.
- QML must not execute subprocesses or arbitrary system commands.
- QObject properties, signals and slots connect QML to Python controllers.
- Isolate Pacman and Yay behind shared backend abstractions.
- Parse command output only in backend adapters and test it with saved sample
  output.
- Prefer QProcess for streamed package-manager output.
- Keep application models separate from Pacman package models.

## UI

- Preserve the persistent sidebar and a resizing desktop window.
- Home and Categories belong inside Discover. About belongs inside Settings.
- Use a modern, minimal, light/dark/system theme.
- Reuse components and keep styling centralized.
- Include loading, empty, offline, error and success states.
- Use text plus colour for source and status indicators.
- Support keyboard navigation, screen-reader labels and high-DPI displays.
- Do not invent application metadata or package status.

## Package Management

### Privileges

- Never run the GUI or `makepkg` as root.
- Use Polkit for privileged official repository operations.
- The privileged helper must be root-owned, installed system-wide and accept
  only allow-listed actions.
- Never run anything user-writable (including files in `~/.local`) with
  elevated privileges.

### Commands and input

- Use argument-list subprocess calls with `shell=False`.
- Validate package names, reject names beginning with `-` and place `--`
  before package arguments where supported.
- Set `LC_ALL=C` for command output that is parsed.
- Treat package descriptions, AUR data and URLs as untrusted.
- Display untrusted text as plain text and open only HTTP/HTTPS URLs.

### Transactions

- Preview installs, removals, conflicts and sizes.
- Require confirmation before install, removal and system upgrade.
- Do not use `--noconfirm` to bypass decisions the user has not seen.
- Never perform or encourage partial upgrades. Never run `pacman -Sy <package>`.
- Check updates with `checkupdates`. If it is unavailable, ask the user to
  install `pacman-contrib`; never fall back to `pacman -Sy`.
- Run one package operation at a time.
- If `/var/lib/pacman/db.lck` exists, explain and wait. Never delete it.
- Never kill Pacman mid-transaction. Disable Cancel and warn on window close
  while changes are being applied.
- Show blocking warnings for critical packages such as `pacman`, `base`,
  `glibc`, `systemd` and the running kernel.
- Never claim success until the package manager reports it.

### AUR

- Keep AUR operations in a terminal and identify them as community packages.
- Keep PKGBUILDs and install scripts inspectable before building.

## Errors and Logging

- Show plain-language errors with full output available as details.
- Never fail silently.
- Rotate logs and never record passwords.

## Performance

- Run expensive operations outside the GUI thread.
- Cache package metadata with refresh and invalidation paths.
- Invalidate the cache after every package operation.
- Debounce search and ignore results from outdated searches.
- Limit initial UI rendering and provide pagination or incremental loading.
- Avoid unnecessary Pacman/Yay calls.

## Testing

- Use pytest with mocked system commands.
- Keep normal tests independent from the developer host, with no real package
  installation.
- Run real package operations only on a disposable Arch system or VM.
- Test backend parsing and cache behaviour independently.
- Test invalid names, cancelled authentication, a locked database and failed
  operations.
- Never weaken or delete a test or safety rule to make a change pass.
- Verify syntax and run focused tests for every change.

## After Changes

- Run tests and QML launch checks, or state why they could not be run.
- Update documentation and the roadmap.
- Report changed files, what was verified and known limitations.
- Suggest the next verified step.