# ArchStore UI Rebuild: GTK4 + libadwaita

## Goal

Replace the Qt Quick/QML interface with GTK4 and libadwaita (PyGObject), with
feature parity and a cleaner design. This document overrides the QML and Qt
rules in `AGENTS.md` for this task only. All package, privilege, AUR and safety
rules still apply.

## Ground Rules

- Work on a separate branch. Keep the QML app runnable until parity is verified.
- Build the new interface in `ui_gtk/`.
- Do not change privileged code or package behaviour as part of the redesign.
- Dependencies (ask before adding): `python-gobject`, `gtk4`, `libadwaita`.
- Do not mix Qt and GTK in one process.

## Step 1: Separate the Backend

1. List every Qt import outside the QML layer.
2. Make services and backends plain Python with no Qt types.
3. Replace `QProcess` with `Gio.Subprocess`, reading output asynchronously.
4. Replace QObject models and signals with GObject models and signals.
5. Run slow Python work in threads and update widgets only through
   `GLib.idle_add`.
6. Run the backend tests before building any screens.

## Step 2: Window and Navigation

- `Adw.ApplicationWindow` with `Adw.NavigationSplitView`.
- Sidebar: Discover, Installed, Updates, Activity, Settings.
- Collapse the sidebar on narrow windows with `Adw.Breakpoint`.
- `Adw.NavigationView` for moving from results to package details and back.
- `Adw.ToolbarView` and `Adw.HeaderBar` on every page.

## Step 3: Pages

| Page | Layout |
|---|---|
| Discover | `Gtk.SearchEntry`, category grid, results in `Gtk.ListView` |
| Details | Icon, name and main action at the top; grouped rows for information |
| Installed | Searchable list with source and dependency filters |
| Updates | List with old and new versions, one **Upgrade system** button |
| Activity | Current operation, progress, expandable output |
| Settings | Preference groups for theme, AUR and About |

## Step 4: Components and Behaviour

- Use `Gio.ListStore` with `Gtk.FilterListModel` so large lists stay fast.
- `Adw.StatusPage` for empty, offline and error states.
- `Adw.AlertDialog` for transaction previews and confirmations.
- `Adw.ToastOverlay` for short, non-critical messages only.
- `Adw.StyleManager` for light, dark and system themes.
- `Ctrl+L` or `/` focuses search; `Escape` goes back. `/` must still type
  normally inside text fields.

## Step 5: Visual Rules

- Use standard libadwaita widgets and style classes before custom CSS.
- One primary action per screen.
- Red styling only for destructive actions.
- Show source badges with text as well as colour.
- Label icon-only buttons for screen readers.

## Done When

- [ ] Every current feature works in the GTK version.
- [ ] Search stays responsive with the full package list.
- [ ] Every page works with keyboard only, in light and dark mode, and in a
      narrow window.
- [ ] Tests pass without installing real packages.
- [ ] The user has approved removing QML.
- [ ] `AGENTS.md`, `UI_DESIGN.md`, `README.md` and the installer are updated.

Build one step at a time. After each step, report what changed and what was
verified before continuing.

## Migration status

- Separate `migration/gtk4` branch created.
- GTK4/libadwaita entry point and navigation shell scaffolded.
- Discover search and package cards implemented with real backend calls.
- Installed, Updates, Activity and Maintenance page shells implemented.
- Existing QML application remains runnable.
- Plain-Python `PackageService` added for GTK without Qt imports.
- `Gio.Subprocess` process manager added for GTK process streaming.
- Plain-Python config/constants module added.
- GTK entry and window contain no imports from the legacy Qt module.