# ArchStore Roadmap

## Current implementation status

### Implemented

- Qt Quick/QML desktop interface with sidebar navigation.
- Pacman discovery, package details, installed packages and updates.
- Optional Yay/AUR terminal operations and AUR warnings.
- Polkit-backed official package installation and removal.
- Full system upgrade confirmation.
- Recommended optional dependency installation.
- Package caching and Discover card pagination.
- Download-size metadata for package updates.
- SQLite persistence for favourites, search history, recently viewed packages,
  and operation history.
- Persistent operation states and package-manager output.
- Operation locking against concurrent ArchStore operations and Pacman database locks.
- Keyboard navigation shortcuts.
- Saved applications and activity history.
- SQLite storage foundation for favourites, history and cache data.

### In progress

- AppStream application metadata.
- Application-versus-package catalogue separation.
- Richer installation preview and dependency trees.
- External package-manager lock attribution.
- Automated GUI and integration testing.

### Phase 2 partial implementation

- Added an AppStream CLI metadata service with detailed package parsing.
- Added friendly application name, developer, licence, category, icon and
  screenshot fields when AppStream metadata is available.
- Added synonym expansion for browser, editor, recorder, gaming and monitor searches.
- Added `Application` versus `CLI application`/package metadata classification.

### Phase 1 partial implementation

- Added an allow-listed privileged helper and Polkit rule/policy sources.
- Removed `--noconfirm` from official package operations.
- Added structured package preview output.
- Added plain-language package-operation error translation.
- Added QML window-close protection while operations run.
- Added critical-package removal checks in the privileged helper.

## Phase 1 — Stabilisation

Before broad feature expansion:

- [x] Test official installs/removals and upgrades on a real Arch system.
- [x] Real-system launch, desktop installation and core package operations reported
  clean by the tester.
- [ ] Test Arch-based distributions and missing optional tools.
- [x] Verify external package-manager lock detection.
- [x] Prevent cancellation or close of a running privileged operation.
- [x] Add operation logging with sensitive-data redaction.
- [x] Add backend and database integration tests.
- [x] Add QML smoke tests.
- [x] Add basic keyboard and screen-reader accessibility names.
- [x] Install and test the allow-listed helper and Polkit rule on a real system.
- [ ] Complete independent privileged-code review using SECURITY_REVIEW.md.

## Phase 2 — Software Catalogue

- [x] Integrate AppStream metadata.
- [x] Add application icons, descriptions and verified project URLs.
- [ ] Separate applications, CLI tools, libraries and system components.
- [ ] Add package/application mapping.
- [ ] Add category and subcategory browsing.
- [x] Improve synonym and basic fuzzy search.
- [ ] Show verified alternatives and curated collections.
- [ ] Add screenshots only when metadata is available.

## Phase 3 — Package Transparency

- [x] Show package and application names separately.
- [x] Separate upstream developer, publisher and Arch maintainer.
- [x] Add complete dependency and reverse-dependency views.
- [ ] Display optional dependencies with explanations.
- [x] Preview packages installed, removed or upgraded before confirmation.
- [x] Show download size and estimated disk usage.
- [ ] Compare official and AUR versions where both exist.
- [x] Track package install/remove/update history.

## Phase 4 — System Management

- [x] Add a configurable system overview dashboard.
- [ ] Improve update filtering and selected-package updates.
- [x] Add database refresh and full upgrade actions.
- [x] Finish orphan detection and confirmed removal.
- [x] Add cache inspection and explicit old-cache cleanup.
- [x] Add mirror viewing; mirrorlist regeneration remains separate and reviewed.
- [x] Add Pacman log viewing and basic diagnostics.
- [x] Make maintenance actions visibly separate from normal installs.

## Phase 5 — AUR Improvements

- [x] Fetch and display AUR maintainer, votes, popularity and update date.
- [x] Add an actual PKGBUILD viewer for the selected package version.
- [ ] Add source and build-command inspection.
- [x] Detect AUR out-of-date status and display RPC metadata.
- [ ] Add maintained filters and advanced update-date sorting.
- [x] Build AUR packages in-app after explicit PKGBUILD confirmation.

## Phase 6 — Personalisation

- [x] Add collections and software profiles.
- [x] Export and import collections/profile lists.
- [x] Add search history controls.
- [x] Add application grid density settings.
- [x] Add accent colour selection and system theme support.
- [x] Add desktop notifications for operation results.
- [x] Add copy package name/command actions.

## Phase 7 — Advanced Features

- [ ] Detect Btrfs/snapshot tooling and offer pre-upgrade snapshots.
  - Read-only detection and command review implemented; automatic snapshot execution
    remains deferred until helper authorization is reviewed.
- [ ] Integrate reliable upstream security advisories.
- [x] Add package provenance and origin views.
- [ ] Add community collection sharing without executing remote commands.
- [ ] Add plugin support only after stable public interfaces exist.
- [ ] Add remote package management only after authentication/security design.

## Testing and release gates

Before marking a feature complete:

1. Unit-test backend and database behavior.
2. Run QML compilation and launch smoke tests.
3. Test missing tools, broken metadata and package-manager failures.
4. Test confirmation, lock and cancellation behavior.
5. Perform real Arch operations only with explicit user approval.
6. Document known limitations and never claim unverified success.

## Suggested first real-system test

On a disposable Arch/VM environment, verify:

- Application installs and launches from the desktop menu.
- Search and installed-package refresh.
- A safe package install and removal.
- A cancelled Polkit operation.
- External Pacman database lock detection.
- A full upgrade action.
- AUR search, PKGBUILD review and terminal installation.
