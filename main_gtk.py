#!/usr/bin/env python3
"""ArchStore GTK4/libadwaita entry point."""

from __future__ import annotations

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio, Gtk

from src.core.config import CONFIG, load_config
from ui_gtk.window import ArchStoreWindow


class ArchStoreGtkApplication(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="org.archstore.ArchStore",
            flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.config = load_config()
        self.backend = Backend(self.config)
        self.connect("activate", self.on_activate)

    def on_activate(self, _application):
        if self.get_active_window() is not None:
            self.get_active_window().present()
            return

        ArchStoreWindow(self)


def main() -> int:
    if os.geteuid() == 0:
        print("Do not run ArchStore as root.", file=sys.stderr)
        return 1
    CONFIG.mkdir(parents=True, exist_ok=True)
    application = ArchStoreGtkApplication()
    return application.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
