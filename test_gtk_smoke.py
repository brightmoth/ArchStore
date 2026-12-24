#!/usr/bin/env python3
"""Import smoke test for the GTK4 migration."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gtk

from ui_gtk.window import ArchStoreWindow


def main() -> int:
    assert hasattr(Adw, "NavigationSplitView")
    assert hasattr(Adw, "ToolbarView")
    assert hasattr(Gtk, "FlowBox")
    assert ArchStoreWindow is not None
    from src.backend.package_service import PackageService
    from src.system.process_manager import GioProcessManager
    assert PackageService is not None
    assert GioProcessManager is not None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
