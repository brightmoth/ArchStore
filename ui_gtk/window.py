"""GTK4/libadwaita window and navigation shell."""

from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GLib, Gtk

from src.backend.package_service import PackageService
from src.core.config import CATEGORIES
from src.system.privileges import build_helper_command
from src.system.process_manager import GioProcessManager


class ArchStoreWindow(Adw.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application)
        self.config = application.config
        self.backend = PackageService(
            aur_enabled=bool(self.config.get("aur", True)))
        self.process_manager = GioProcessManager()
        self.search_lock = threading.Lock()
        self.set_title("ArchStore")
        self.set_default_size(1440, 900)
        self.set_size_request(900, 600)

        split = Adw.NavigationSplitView()
        split.set_min_sidebar_width(210)
        split.set_max_sidebar_width(260)
        split.set_sidebar_width_fraction(0.18)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sidebar.set_margin_start(12)
        sidebar.set_margin_end(12)
        sidebar.set_margin_top(12)
        sidebar.set_margin_bottom(12)

        brand = Gtk.Label(label="ArchStore")
        brand.add_css_class("title-2")
        brand.set_halign(Gtk.Align.START)
        brand.set_margin_bottom(16)
        sidebar.append(brand)
        self.nav_buttons = []

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        for page_name in (
                "Discover", "Installed", "Updates", "Activity",
                "Maintenance", "Settings", "About"):
            button = Gtk.ToggleButton(label=page_name)
            button.set_halign(Gtk.Align.FILL)
            button.set_has_frame(False)
            button.connect("toggled", self._on_nav_toggled, page_name)
            sidebar.append(button)
            self.nav_buttons.append(button)

            if page_name == "Discover":
                page = self._discover_page()
            elif page_name == "Installed":
                page = self._installed_page()
            elif page_name == "Updates":
                page = self._updates_page()
            elif page_name == "Activity":
                page = self._activity_page()
            elif page_name == "Maintenance":
                page = self._maintenance_page()
            elif page_name == "Settings":
                page = self._settings_page()
            else:
                page = self._simple_page(
                    "About",
                    "ArchStore - Arch Linux software centre")
            self.stack.add_named(page, page_name)

        split.set_sidebar(sidebar)
        split.set_content(self.stack)
        if self.nav_buttons:
            self.nav_buttons[0].set_active(True)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        toolbar.set_content(split)
        self.set_content(toolbar)
        self.present()

    def _on_nav_toggled(self, button, page_name):
        if button.get_active():
            for nav_button in self.nav_buttons:
                if nav_button is not button:
                    nav_button.set_active(False)
            self.stack.set_visible_child_name(page_name)

    def _discover_page(self):
        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12)
        page.set_margin_start(24)
        page.set_margin_end(24)
        page.set_margin_top(24)
        page.set_margin_bottom(24)

        title = Gtk.Label(label="Discover")
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)
        page.append(title)

        search_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8)
        search = Gtk.SearchEntry()
        search.set_hexpand(True)
        search.set_placeholder_text("Search package names or descriptions")
        search.connect("search-changed", self._search_changed)
        search_row.append(search)

        source = Gtk.DropDown.new_from_strings(
            ["All", "Official", "AUR"])
        search_row.append(source)
        page.append(search_row)

        status = Gtk.Label(label="Loading featured packages...")
        status.set_halign(Gtk.Align.START)
        status.add_css_class("dim-label")
        page.append(status)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)
        flow = Gtk.FlowBox()
        flow.set_valign(Gtk.Align.START)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(False)
        flow.set_column_spacing(12)
        flow.set_row_spacing(12)
        scrolled.set_child(flow)
        page.append(scrolled)

        self.gtk_search = search
        self.gtk_source = source
        self.gtk_status = status
        self.gtk_flow = flow
        self._load_featured()
        return page

    def _simple_page(self, title_text, description):
        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12)
        page.set_margin_start(24)
        page.set_margin_end(24)
        page.set_margin_top(24)

        title = Gtk.Label(label=title_text)
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)
        page.append(title)
        page.append(Gtk.Label(label=description))
        return page

    def _page_header(self, title_text):
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        title = Gtk.Label(label=title_text)
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)
        box.append(title)
        return box

    def _installed_page(self):
        page = self._page_header("Installed")
        search = Gtk.SearchEntry(
            placeholder_text="Filter installed packages")
        page.append(search)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)
        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_column_spacing(12)
        flow.set_row_spacing(12)
        scrolled.set_child(flow)
        page.append(scrolled)

        self.gtk_installed_flow = flow
        threading.Thread(
            target=self._installed_worker,
            args=(search,),
            daemon=True).start()
        return page

    def _installed_worker(self, search):
        try:
            packages = self.backend.installed()
        except Exception as exc:
            GLib.idle_add(
                self._show_text_message,
                self.gtk_installed_flow,
                f"Could not load installed packages: {exc}")
            return
        GLib.idle_add(
            self._show_packages_in_flow,
            self.gtk_installed_flow,
            packages)

    def _updates_page(self):
        page = self._page_header("Updates")
        status = Gtk.Label(label="Updates have not been checked")
        status.set_halign(Gtk.Align.START)
        status.add_css_class("dim-label")
        page.append(status)

        action_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8)
        check = Gtk.Button(label="Check for updates")
        check.connect("clicked", lambda _button: self._check_updates(status))
        action_row.append(check)
        upgrade = Gtk.Button(label="Upgrade system")
        upgrade.add_css_class("suggested-action")
        upgrade.connect(
            "clicked",
            lambda _button: self._confirm_full_upgrade())
        action_row.append(upgrade)
        page.append(action_row)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)
        listbox = Gtk.ListBox()
        listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scrolled.set_child(listbox)
        page.append(scrolled)
        self.gtk_update_status = status
        self.gtk_update_list = listbox
        return page

    def _check_updates(self, status):
        status.set_text("Checking...")
        threading.Thread(
            target=self._updates_worker,
            daemon=True).start()

    def _updates_worker(self):
        try:
            rows, note = self.backend.updates(force=True)
        except Exception as exc:
            GLib.idle_add(
                self.gtk_update_status.set_text,
                f"Could not check updates: {exc}")
            return
        GLib.idle_add(
            self._show_updates,
            rows,
            note)

    def _show_updates(self, rows, note):
        child = self.gtk_update_list.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            self.gtk_update_list.remove(child)
            child = next_child
        for name, installed, available, source, size in rows:
            label = Gtk.Label(
                label=f"{name}  {installed} -> {available}  "
                      f"({source})"
                      f"{'  -  ' + size if size else ''}",
                xalign=0)
            label.set_margin_start(12)
            label.set_margin_end(12)
            label.set_margin_top(8)
            label.set_margin_bottom(8)
            label.set_wrap(True)
            label.set_selectable(True)
            self.gtk_update_list.append(label)
        self.gtk_update_status.set_text(
            f"{len(rows)} updates available. {note}")
        return False

    def _confirm_full_upgrade(self):
        dialog = Adw.AlertDialog(
            heading="Upgrade the full system",
            body="Run pacman -Syu through the confirmed ArchStore helper?")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("confirm", "Upgrade")
        dialog.set_response_appearance(
            "confirm",
            Adw.ResponseAppearance.SUGGESTED)
        dialog.connect(
            "response",
            lambda dialog, response:
                self._run_helper_action(
                    response,
                    "upgrade",
                    []))
        dialog.present(self)

    def _run_helper_action(self, response, action, names):
        if response != "confirm":
            return
        command = build_helper_command(action, names)
        if command is None:
            self._show_action_message(
                "Privileged helper unavailable",
                "The ArchStore helper or Polkit is unavailable.")
            return
        if not self.process_manager.start(
                command,
                lambda output: GLib.idle_add(
                    self._append_activity_output,
                    output),
                lambda code, error: GLib.idle_add(
                    self._finish_helper_action,
                    code,
                    error)):
            self._show_action_message(
                "Operation already running",
                "Wait for the current package operation to finish.")

    def _activity_page(self):
        page = self._page_header("Activity")
        status = Gtk.Label(
            label="Package operation history is stored in the ArchStore database")
        status.set_halign(Gtk.Align.START)
        status.set_wrap(True)
        page.append(status)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)
        text = Gtk.TextView(editable=False, cursor_visible=False)
        text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        text.get_buffer().set_text(
            "No GTK operation history is loaded yet.\n"
            "The QML application remains the active operation UI.")
        scrolled.set_child(text)
        page.append(scrolled)
        self.gtk_activity_text = text
        return page

    def _maintenance_page(self):
        page = self._page_header("System maintenance")
        row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8)
        orphan_button = Gtk.Button(label="Check orphan packages")
        orphan_button.connect("clicked", lambda _button: self._check_orphans())
        cache_button = Gtk.Button(label="Check Pacman cache")
        cache_button.connect("clicked", lambda _button: self._check_cache())
        log_button = Gtk.Button(label="View Pacman log")
        log_button.connect("clicked", lambda _button: self._check_log())
        row.append(orphan_button)
        row.append(cache_button)
        row.append(log_button)
        page.append(row)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)
        text = Gtk.TextView(editable=False, cursor_visible=False)
        text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        text.get_buffer().set_text("Maintenance data has not been loaded.")
        scrolled.set_child(text)
        page.append(scrolled)
        self.gtk_maintenance_text = text
        return page

    def _check_orphans(self):
        threading.Thread(
            target=self._maintenance_orphans_worker,
            daemon=True).start()

    def _maintenance_orphans_worker(self):
        try:
            names = self.backend.orphan_packages()
        except Exception as exc:
            GLib.idle_add(
                self._set_maintenance_text,
                f"Could not check orphan packages: {exc}")
            return
        GLib.idle_add(
            self._set_maintenance_text,
            "\n".join(names) if names else "No orphan packages found.")

    def _check_cache(self):
        threading.Thread(
            target=self._maintenance_cache_worker,
            daemon=True).start()

    def _maintenance_cache_worker(self):
        try:
            info = self.backend.cache_info()
        except Exception as exc:
            GLib.idle_add(
                self._set_maintenance_text,
                f"Could not inspect cache: {exc}")
            return
        mib = info["bytes"] / 1024 / 1024
        GLib.idle_add(
            self._set_maintenance_text,
            f"Pacman cache: {mib:.1f} MiB\n"
            f"{len(info['files'])} recent cache files listed")

    def _check_log(self):
        threading.Thread(
            target=self._maintenance_log_worker,
            daemon=True).start()

    def _maintenance_log_worker(self):
        try:
            text = self.backend.pacman_log(300)
        except Exception as exc:
            GLib.idle_add(
                self._set_maintenance_text,
                f"Could not read Pacman log: {exc}")
            return
        GLib.idle_add(self._set_maintenance_text, text)

    def _set_maintenance_text(self, text):
        self.gtk_maintenance_text.get_buffer().set_text(text)
        return False

    def _show_action_message(self, heading, body):
        dialog = Adw.AlertDialog(
            heading=heading,
            body=body)
        dialog.add_response("close", "Close")
        dialog.present(self)

    def _show_text_message(self, widget, text):
        if hasattr(widget, "get_parent"):
            row = Gtk.Label(label=text)
            row.set_margin_start(12)
            row.set_margin_end(12)
            row.set_margin_top(12)
            row.set_margin_bottom(12)
            widget.append(row)
        return False

    def _show_packages_in_flow(self, flow, packages):
        child = flow.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            flow.remove(child)
            child = next_child
        for package in packages[:60]:
            card = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=8)
            card.set_size_request(280, 150)
            card.set_margin_start(8)
            card.set_margin_end(8)
            card.set_margin_top(8)
            card.set_margin_bottom(8)
            card.add_css_class("card")

            name = Gtk.Label(
                label=package.application_name or package.name)
            name.add_css_class("title-4")
            name.set_halign(Gtk.Align.START)
            name.set_wrap(True)
            card.append(name)

            description = Gtk.Label(
                label=package.description or "No description available.")
            description.set_halign(Gtk.Align.START)
            description.set_wrap(True)
            description.set_max_width_chars(34)
            description.set_lines(3)
            card.append(description)

            button = Gtk.Button(label="View details")
            button.set_halign(Gtk.Align.END)
            button.connect(
                "clicked",
                lambda _button, pkg=package:
                    self._open_details(pkg))
            card.append(button)
            flow.append(card)
        return False

    def _settings_page(self):
        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12)
        page.set_margin_start(24)
        page.set_margin_end(24)
        page.set_margin_top(24)

        title = Gtk.Label(label="Settings")
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)
        page.append(title)

        aur = Gtk.CheckButton(label="Enable AUR support")
        aur.set_active(bool(self.config.get("aur", True)))
        page.append(aur)

        dark = Gtk.CheckButton(label="Dark appearance")
        dark.set_active(self.config.get("theme") == "dark")
        page.append(dark)
        return page

    def _load_featured(self):
        names = list(dict.fromkeys(
            name
            for category_names in CATEGORIES.values()
            for name in category_names))
        threading.Thread(
            target=self._featured_worker,
            args=(names,),
            daemon=True).start()

    def _featured_worker(self, names):
        try:
            packages = self.backend.curated(names)
        except Exception as exc:
            GLib.idle_add(
                self.gtk_status.set_text,
                f"Could not load packages: {exc}")
            return
        GLib.idle_add(self._show_packages, packages)

    def _search_changed(self, search):
        query = search.get_text().strip()
        if len(query) < 2:
            return
        selected = self.gtk_source.get_selected()
        source = ["All", "Official", "AUR"][selected]
        threading.Thread(
            target=self._search_worker,
            args=(query, source),
            daemon=True).start()

    def _search_worker(self, query, source):
        try:
            packages, warning = self.backend.search(query, source)
        except Exception as exc:
            GLib.idle_add(
                self.gtk_status.set_text,
                f"Search failed: {exc}")
            return
        GLib.idle_add(
            self._show_packages,
            packages,
            warning)

    def _show_packages(self, packages, warning=""):
        child = self.gtk_flow.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            self.gtk_flow.remove(child)
            child = next_child

        for package in packages[:60]:
            card = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=8)
            card.set_size_request(280, 170)
            card.set_margin_start(8)
            card.set_margin_end(8)
            card.set_margin_top(8)
            card.set_margin_bottom(8)
            card.add_css_class("card")

            name = Gtk.Label(
                label=package.application_name or package.name)
            name.add_css_class("title-4")
            name.set_halign(Gtk.Align.START)
            name.set_wrap(True)
            card.append(name)

            meta = Gtk.Label(
                label=f"{package.source}  |  "
                      f"{'Installed' if package.installed else 'Not installed'}")
            meta.add_css_class("dim-label")
            meta.set_halign(Gtk.Align.START)
            card.append(meta)

            description = Gtk.Label(
                label=package.description or "No description available.")
            description.set_halign(Gtk.Align.START)
            description.set_wrap(True)
            description.set_max_width_chars(34)
            description.set_lines(3)
            description.set_ellipsize(3)
            card.append(description)

            action = Gtk.Button(label="View details")
            action.set_halign(Gtk.Align.END)
            action.set_valign(Gtk.Align.END)
            action.connect(
                "clicked",
                lambda _button, pkg=package:
                    self._open_details(pkg))
            card.append(action)
            self.gtk_flow.append(card)

        self.gtk_status.set_text(
            warning or f"{len(packages)} packages")
        return False

    def _open_details(self, package):
        threading.Thread(
            target=self._details_worker,
            args=(package,),
            daemon=True).start()

    def _details_worker(self, package):
        try:
            info = self.backend.details(package)
        except Exception as exc:
            GLib.idle_add(
                self.gtk_status.set_text,
                f"Could not load details: {exc}")
            return
        GLib.idle_add(self._show_details, package, info)

    def _show_details(self, package, info):
        dialog = Adw.Dialog()
        dialog.set_title(package.application_name or package.name)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_hexpand(True)

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_margin_top(24)
        box.set_margin_bottom(24)

        summary = info.get(
            "AppStream Description",
            info.get("Description", package.description))
        summary_label = Gtk.Label(label=summary or "No description available.")
        summary_label.set_wrap(True)
        summary_label.set_halign(Gtk.Align.START)
        box.append(summary_label)

        fields = (
            "Application Name", "Name", "Developer", "Maintainer",
            "Packager", "Repository", "Version", "Installed Version",
            "Licenses", "Architecture", "Download Size", "Installed Size",
            "Depends On", "Optional Deps")
        for field in fields:
            if info.get(field):
                row = Gtk.Label(
                    label=f"{field}: {info[field]}",
                    xalign=0)
                row.set_wrap(True)
                row.set_selectable(True)
                box.append(row)

        actions = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8)
        actions.set_halign(Gtk.Align.END)
        if package.installed:
            remove_button = Gtk.Button(label="Uninstall")
            remove_button.add_css_class("destructive-action")
            remove_button.connect(
                "clicked",
                lambda _button, pkg=package:
                    self._preview_package_action("remove", pkg))
            actions.append(remove_button)
        else:
            install_button = Gtk.Button(label="Install")
            install_button.add_css_class("suggested-action")
            install_button.connect(
                "clicked",
                lambda _button, pkg=package:
                    self._preview_package_action("install", pkg))
            actions.append(install_button)
        box.append(actions)

        scroll.set_child(box)
        toolbar.set_content(scroll)
        dialog.set_child(toolbar)
        dialog.present(self)
        return False

    def _preview_package_action(self, action, package):
        if package.source == "AUR":
            self._show_action_message(
                "AUR package",
                "AUR package builds require the GTK AUR review and build "
                "flow. This migration increment does not execute AUR "
                "commands automatically.")
            return
        try:
            preview = self.backend.preview_transaction(
                action,
                package.name)
        except Exception as exc:
            self._show_action_message(
                "Preview unavailable",
                str(exc))
            return
        install = preview["install"]
        remove = preview["remove"]
        mib = preview["download_bytes"] / 1024 / 1024
        lines = []
        if install:
            lines.append("Packages to install:")
            lines.extend("- " + name for name in install)
        if remove:
            lines.append("Packages to remove:")
            lines.extend("- " + name for name in remove)
        if mib:
            lines.append(f"Download size: {mib:.1f} MiB")
        body = "\n".join(lines) or "No package changes reported."
        dialog = Adw.AlertDialog(
            heading="Confirm package operation",
            body=body)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("confirm", "Confirm")
        dialog.set_response_appearance(
            "confirm",
            Adw.ResponseAppearance.DESTRUCTIVE
            if action == "remove"
            else Adw.ResponseAppearance.SUGGESTED)
        dialog.connect(
            "response",
            lambda dialog, response:
                self._confirm_package_action(
                    response,
                    action,
                    package))
        dialog.present(self)

    def _confirm_package_action(self, response, action, package):
        if response != "confirm":
            return
        command = build_helper_command(
            "install" if action == "install" else "remove",
            [package.name])
        if command is None:
            self._show_action_message(
                "Privileged helper unavailable",
                "The ArchStore helper or Polkit is unavailable.")
            return
        if not self.process_manager.start(
                command,
                lambda output:
                    GLib.idle_add(
                        self._show_action_message,
                        "Package operation",
                        output),
                lambda code, error:
                    GLib.idle_add(
                        self._show_action_message,
                        "Package operation finished",
                        error or (
                            "Completed successfully"
                            if code == 0
                            else f"Failed with exit code {code}"))):
            self._show_action_message(
                "Operation already running",
                "Wait for the current package operation to finish.")
