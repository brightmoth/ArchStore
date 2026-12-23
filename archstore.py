#!/usr/bin/env python3
"""ArchStore: a one-file starter for a Pacman/Yay software centre.

Install:  sudo pacman -S python pyside6 polkit pacman-contrib
Run:      python archstore.py        (never with sudo)

Sections map to the later src/ layout:
config -> models -> backend (pacman/yay) -> tasks -> theme -> ui
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

# ---------------------------------------------------------------- config
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "archstore"
DEFAULTS = {"theme": "system", "aur": True, "source": "All"}

# Curated mapping: pacman has no application categories of its own.
CATEGORIES = {
    "Development": ["code", "git", "python", "gcc", "docker", "neovim"],
    "System": ["htop", "btop", "fastfetch", "timeshift", "gparted"],
    "Internet": ["firefox", "chromium", "thunderbird", "telegram-desktop"],
    "Multimedia": ["vlc", "obs-studio", "gimp", "audacity"],
    "Gaming": ["steam", "lutris"],
    "Security": ["wireshark-qt", "nmap"],
    "Office": ["libreoffice-fresh"],
    "Utilities": ["ark", "file-roller", "7zip"],
}

# Never offer to remove these from the GUI.
PROTECTED = {"base", "linux", "linux-lts", "linux-zen", "linux-firmware", "pacman",
             "systemd", "glibc", "bash", "sudo", "polkit", "filesystem", "coreutils"}

NAME_RE = re.compile(r"^[A-Za-z0-9@_+][A-Za-z0-9@._+-]*$")


def load_config() -> dict:
    try:
        return DEFAULTS | json.loads((CONFIG / "config.json").read_text())
    except (OSError, ValueError, TypeError):
        return dict(DEFAULTS)


def save_config(cfg: dict) -> None:
    CONFIG.mkdir(parents=True, exist_ok=True)
    (CONFIG / "config.json").write_text(json.dumps(cfg, indent=2))


# ---------------------------------------------------------------- models
@dataclass
class Package:
    name: str
    version: str = ""
    description: str = ""
    source: str = "Official"       # "Official" or "AUR"
    installed: bool = False
    explicit: bool | None = None   # None = unknown


# ---------------------------------------------------------------- backend
def run(args: list[str], ok: tuple[int, ...] = (0,), timeout: int = 90) -> str:
    """Run a command without a shell, with untranslated output for parsing."""
    logging.info("run: %s", " ".join(args))
    env = os.environ | {"LC_ALL": "C.UTF-8"}
    proc = subprocess.run(args, capture_output=True, text=True, env=env, timeout=timeout)
    if proc.returncode not in ok:
        raise RuntimeError(proc.stderr.strip() or f"{args[0]} exited {proc.returncode}")
    return proc.stdout


def check_name(name: str) -> str:
    if not NAME_RE.match(name):
        raise ValueError(f"Invalid package name: {name!r}")
    return name


def parse_search(text: str) -> list[Package]:
    """Parse `pacman -Ss` / `yay -Ss` output."""
    found: list[Package] = []
    for line in text.splitlines():
        if line.startswith((" ", "\t")):
            if found:
                found[-1].description = line.strip()
            continue
        match = re.match(r"^([^/\s]+)/(\S+)\s+(\S+)(.*)$", line)
        if match:
            repo, name, version, rest = match.groups()
            found.append(Package(
                name, version, source="AUR" if repo == "aur" else "Official",
                installed="[installed" in rest.lower() or "(installed" in rest.lower()))
    return found


def parse_info(text: str) -> list[dict[str, str]]:
    """Parse the `Key : Value` blocks of -Si / -Qi (handles wrapped lines)."""
    blocks, current, key = [], {}, None
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(current)
            current, key = {}, None
        elif line[0] != " " and " :" in line:
            key, value = line.split(" :", 1)
            key = key.strip()
            current[key] = value.strip()
        elif key:
            current[key] += "  " + line.strip()
    if current:
        blocks.append(current)
    return blocks


class Backend:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.pacman = shutil.which("pacman")
        self.yay = shutil.which("yay")

    @property
    def aur(self) -> bool:
        return bool(self.yay and self.cfg["aur"])

    def installed_names(self) -> set[str]:
        return set(run(["pacman", "-Qq"]).split())

    def search(self, query: str, source: str) -> tuple[list[Package], str]:
        # pacman treats terms as regex, so escape metacharacters.
        terms = [re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", t) for t in query.split()]
        results, warning = [], ""
        if source != "AUR":
            results += parse_search(run(["pacman", "-Ss", "--", *terms], ok=(0, 1)))
        if source != "Official" and self.aur and len(query) >= 3:
            try:  # an AUR/network failure must not hide official results
                results += parse_search(
                    run(["yay", "-Ss", "--aur", "--", *terms], ok=(0, 1)))
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                warning = f"AUR search failed: {exc}"
        low = query.lower()
        results.sort(key=lambda p: (p.name != low, low not in p.name, p.name))
        return results[:400], warning

    def installed(self) -> list[Package]:
        foreign = set(run(["pacman", "-Qmq"], ok=(0, 1)).split())
        return [Package(
            d["Name"], d.get("Version", ""), d.get("Description", ""),
            # "foreign" = not in a sync repo: usually AUR, sometimes a local build
            "AUR" if d["Name"] in foreign else "Official", True,
            d.get("Install Reason", "").startswith("Explicitly"))
            for d in parse_info(run(["pacman", "-Qi"]))]

    def curated(self, names: list[str]) -> list[Package]:
        """Return only the curated names that really exist in the repos."""
        have = self.installed_names()
        # pacman -Si exits 1 if any name is missing, but still prints the rest
        data = parse_info(run(["pacman", "-Si", "--", *names], ok=(0, 1)))
        unique = {d["Name"]: d for d in reversed(data)}
        return [Package(n, unique[n].get("Version", ""),
                        unique[n].get("Description", ""), installed=n in have)
                for n in names if n in unique]

    def details(self, pkg: Package) -> dict[str, str]:
        name = check_name(pkg.name)
        local = parse_info(run(["pacman", "-Qi", "--", name], ok=(0, 1)))
        tool = "yay" if pkg.source == "AUR" and self.yay else "pacman"
        remote = parse_info(run([tool, "-Si", "--", name], ok=(0, 1)))
        info = (remote[0] if remote else {}) | {
            k: v for k, v in (local[0] if local else {}).items()
            if k in ("Installed Size", "Install Reason")}
        if local:
            info["Installed Version"] = local[0].get("Version", "")
        return info or (local[0] if local else {})

    def updates(self) -> tuple[list[tuple], str]:
        note = ""
        # checkupdates syncs a temporary database, so it can't cause partial upgrades
        if shutil.which("checkupdates"):
            text = run(["checkupdates"], ok=(0, 2), timeout=180)
        else:
            text = run(["pacman", "-Qu"], ok=(0, 1))
            note = "Install pacman-contrib for fresh results; this list may be stale."
        rows = [(*line.split(), "Official") for line in text.splitlines() if " -> " in line]
        if self.aur:
            try:
                text = run(["yay", "-Qua"], ok=(0, 1), timeout=180)
                rows += [(*line.split()[:4], "AUR")
                         for line in text.splitlines() if " -> " in line]
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                note += f" AUR check failed: {exc}"
        # (name, old, "->", new, source) -> (name, old, new, source)
        return [(r[0], r[1], r[3], r[-1]) for r in rows], note

    def preview(self, action: str, name: str) -> str:
        """Ask pacman what would change, without changing anything."""
        flag = "-S" if action == "install" else "-R"
        return run(["pacman", flag, "--print", "--print-format", "%n %v",
                    "--", check_name(name)]).strip()


# ---------------------------------------------------------------- tasks
class Tasks(QObject):
    """Run blocking work off the GUI thread; callbacks run on the GUI thread."""
    finished = Signal(object, object, object)

    def __init__(self, on_error):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.on_error = on_error
        self.finished.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def submit(self, work, callback):
        def job():
            try:
                self.finished.emit(callback, work(), None)
            except Exception as exc:  # reported to the user, never swallowed
                logging.exception("task failed")
                self.finished.emit(callback, None, exc)
        self.pool.submit(job)

    def _deliver(self, callback, result, error):
        if error:
            self.on_error(str(error))
        else:
            callback(result)


# ---------------------------------------------------------------- theme
def stylesheet(theme: str, app: QApplication) -> str:
    if theme == "system":
        theme = "dark" if app.styleHints().colorScheme() == Qt.ColorScheme.Dark else "light"
    bg, panel, text, line = (
        ("#171b21", "#20262e", "#e6eaf0", "#343d49") if theme == "dark"
        else ("#ffffff", "#f1f4f7", "#1c232b", "#d5dce4"))
    return f"""
    QWidget {{ background: {bg}; color: {text}; font-size: 14px; }}
    QListWidget {{ background: {panel}; border: none; padding: 8px; }}
    QListWidget::item {{ padding: 10px; border-radius: 4px; }}
    QListWidget::item:selected {{ background: #1793d1; color: white; }}
    QLineEdit, QComboBox, QPushButton {{ background: {panel};
        border: 1px solid {line}; border-radius: 4px; padding: 7px 12px; }}
    QPushButton:hover, QLineEdit:focus, QPushButton:focus {{ border-color: #1793d1; }}
    QPushButton:disabled {{ color: {line}; }}
    QTreeWidget, QPlainTextEdit {{ border: 1px solid {line}; }}
    QTreeWidget::item {{ padding: 6px; }}
    QTreeWidget::item:selected {{ background: #1793d1; color: white; }}
    QHeaderView::section {{ background: {panel}; border: none; padding: 6px; }}
    QLabel#title {{ font-size: 24px; font-weight: 600; }}
    """


# ---------------------------------------------------------------- ui
def title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("title")
    return label


def button(text: str, slot) -> QPushButton:
    widget = QPushButton(text)
    widget.clicked.connect(lambda _=False: slot())
    return widget


def combo(items: list[str], slot, current: str = "") -> QComboBox:
    widget = QComboBox()
    widget.addItems(items)
    if current:
        widget.setCurrentText(current)
    widget.currentTextChanged.connect(slot)
    return widget


def table(headers: list[str]) -> QTreeWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(headers)
    tree.setRootIsDecorated(False)
    tree.setColumnWidth(0, 220)
    return tree


class PackageList(QTreeWidget):
    """Reusable package table; Enter or double-click opens details."""

    def __init__(self, open_package):
        super().__init__()
        self.setHeaderLabels(["Package", "Source", "Status", "Description"])
        self.setRootIsDecorated(False)
        for column, width in enumerate((230, 80, 100)):
            self.setColumnWidth(column, width)
        self.itemActivated.connect(
            lambda item, _: open_package(item.data(0, Qt.ItemDataRole.UserRole)))

    def show_packages(self, packages: list[Package]):
        self.clear()
        fallback = QIcon.fromTheme("package-x-generic")
        for p in packages:
            status = "Installed" if p.installed else ""
            if p.installed and p.explicit is False:
                status = "Dependency"
            item = QTreeWidgetItem([p.name, p.source, status, p.description])
            item.setIcon(0, QIcon.fromTheme(p.name, fallback))
            item.setData(0, Qt.ItemDataRole.UserRole, p)
            item.setToolTip(3, p.description)
            self.addTopLevelItem(item)


class Window(QMainWindow):
    PAGES = ["Home", "Discover", "Installed", "Updates", "Categories", "Settings"]

    def __init__(self, app: QApplication):
        super().__init__()
        self.app, self.cfg = app, load_config()
        self.backend = Backend(self.cfg)
        self.tasks = Tasks(self.show_error)
        self.search_id = 0
        self.installed_cache: list[Package] = []
        self.current: Package | None = None
        self.process: QProcess | None = None
        self.setWindowTitle("ArchStore")
        self.resize(1100, 720)

        self.nav = QListWidget()
        self.nav.addItems(self.PAGES)
        self.nav.setFixedWidth(170)
        self.stack = QStackedWidget()
        for build in (self.home_page, self.discover_page, self.installed_page,
                      self.updates_page, self.categories_page, self.settings_page,
                      self.details_page):
            self.stack.addWidget(build())
        self.nav.currentRowChanged.connect(self.open_page)

        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumHeight(160)
        self.log.hide()
        right = QVBoxLayout()
        right.addWidget(self.stack)
        right.addWidget(self.log)
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.addWidget(self.nav)
        layout.addLayout(right)
        self.setCentralWidget(root)
        self.apply_theme()
        self.nav.setCurrentRow(0)

    # ---- page builders
    def page(self, heading: str) -> tuple[QWidget, QVBoxLayout]:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(title(heading))
        return widget, layout

    def home_page(self):
        widget, layout = self.page("ArchStore")
        search = QLineEdit(placeholderText="Search, e.g. video editor. Press Enter")
        search.returnPressed.connect(lambda: self.search_for(search.text()))
        layout.addWidget(search)
        status = f"pacman: {'found' if self.backend.pacman else 'missing'}    " \
                 f"yay: {'found' if self.backend.yay else 'missing'}"
        layout.addWidget(QLabel(status))
        layout.addWidget(QLabel("Featured software"))
        self.featured = PackageList(self.open_details)
        layout.addWidget(self.featured)
        return widget

    def discover_page(self):
        widget, layout = self.page("Discover")
        self.query = QLineEdit(placeholderText="Package name or purpose (2+ characters)")
        self.source = combo(["All", "Official", "AUR"], lambda _: self.search(),
                            self.cfg["source"])
        self.state = combo(["Any status", "Installed", "Not installed"],
                           lambda _: self.filter_results())
        row = QHBoxLayout()
        row.addWidget(self.query, 1)
        row.addWidget(self.source)
        row.addWidget(self.state)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.results = PackageList(self.open_details)
        self.found: list[Package] = []
        self.debounce = QTimer(singleShot=True, interval=400)
        self.debounce.timeout.connect(self.search)
        self.query.textChanged.connect(lambda _: self.debounce.start())
        layout.addLayout(row)
        layout.addWidget(self.status)
        layout.addWidget(self.results)
        return widget

    def installed_page(self):
        widget, layout = self.page("Installed")
        self.local_query = QLineEdit(placeholderText="Filter installed packages")
        self.local_query.textChanged.connect(lambda _: self.filter_installed())
        self.local_filter = combo(["All", "Explicit", "Official", "AUR"],
                                  lambda _: self.filter_installed())
        row = QHBoxLayout()
        row.addWidget(self.local_query, 1)
        row.addWidget(self.local_filter)
        self.local_list = PackageList(self.open_details)
        layout.addLayout(row)
        layout.addWidget(self.local_list)
        return widget

    def updates_page(self):
        widget, layout = self.page("Updates")
        note = QLabel("Arch is rolling release: ArchStore only upgrades the whole "
                      "system. Check archlinux.org news before large upgrades.")
        note.setWordWrap(True)
        self.update_note = QLabel()
        self.update_note.setWordWrap(True)
        self.update_list = table(["Package", "Installed", "Available", "Source"])
        row = QHBoxLayout()
        row.addWidget(button("Check for updates", self.load_updates))
        row.addWidget(button("Upgrade official packages", self.upgrade))
        row.addWidget(button("Upgrade with yay (terminal)",
                             lambda: self.terminal(["yay", "-Syu"])))
        row.addStretch()
        for item in (note, self.update_note, self.update_list):
            layout.addWidget(item)
        layout.addLayout(row)
        return widget

    def categories_page(self):
        widget, layout = self.page("Categories")
        self.category = combo(list(CATEGORIES), lambda _: self.load_category())
        self.category_list = PackageList(self.open_details)
        layout.addWidget(self.category)
        layout.addWidget(self.category_list)
        return widget

    def settings_page(self):
        widget, layout = self.page("Settings")
        aur = QCheckBox("Enable AUR support (needs yay)")
        aur.setChecked(self.cfg["aur"])
        aur.toggled.connect(lambda on: self.set_option("aur", on))
        layout.addWidget(aur)
        for label, key, values in (
                ("Theme", "theme", ["system", "dark", "light"]),
                ("Default search source", "source", ["All", "Official", "AUR"])):
            layout.addWidget(QLabel(label))
            layout.addWidget(combo(
                values, lambda v, k=key: self.set_option(k, v), self.cfg[key]))
        layout.addWidget(QLabel(f"Log file: {CONFIG / 'archstore.log'}"))
        layout.addStretch()
        return widget

    def details_page(self):
        widget, layout = self.page("")
        self.detail_title = widget.findChild(QLabel)
        self.detail_text = QPlainTextEdit(readOnly=True)
        self.links = QHBoxLayout()
        self.action = button("Install", self.package_action)
        row = QHBoxLayout()
        row.addWidget(button("Back", lambda: self.open_page(self.nav.currentRow())))
        row.addStretch()
        row.addWidget(self.action)
        layout.addWidget(self.detail_text)
        layout.addLayout(self.links)
        layout.addLayout(row)
        return widget

    # ---- navigation and loading
    def open_page(self, index: int):
        self.stack.setCurrentIndex(index)
        if not self.backend.pacman:
            return
        if index == 0:
            names = [group[0] for group in CATEGORIES.values()]
            self.tasks.submit(lambda: self.backend.curated(names),
                              self.featured.show_packages)
        elif index == 2:
            self.tasks.submit(self.backend.installed, self.set_installed)
        elif index == 4:
            self.load_category()

    def load_category(self):
        chosen = self.category.currentText()

        def done(packages):
            if chosen == self.category.currentText():  # ignore stale replies
                self.category_list.show_packages(packages)
        self.tasks.submit(lambda: self.backend.curated(CATEGORIES[chosen]), done)

    def search_for(self, text: str):
        self.nav.setCurrentRow(1)
        self.query.setText(text)
        self.search()

    def search(self):
        self.debounce.stop()
        query, source = self.query.text().strip(), self.source.currentText()
        self.search_id += 1
        ticket = self.search_id
        self.found = []
        self.results.clear()
        if len(query) < 2:
            self.status.setText("Type at least 2 characters.")
            return
        self.status.setText("Searching...")

        def done(result):
            if ticket != self.search_id:
                return
            self.found, warning = result
            self.filter_results()
            if warning:
                self.status.setText(warning)
        self.tasks.submit(lambda: self.backend.search(query, source), done)

    def filter_results(self):
        wanted = self.state.currentText()
        shown = [p for p in self.found if wanted == "Any status"
                 or p.installed == (wanted == "Installed")]
        self.results.show_packages(shown)
        hint = "" if self.backend.aur else " AUR results are off or yay is missing."
        self.status.setText(f"{len(shown)} results.{hint}")

    def set_installed(self, packages):
        self.installed_cache = packages
        self.filter_installed()

    def filter_installed(self):
        text, mode = self.local_query.text().lower(), self.local_filter.currentText()
        self.local_list.show_packages([
            p for p in self.installed_cache
            if (text in p.name.lower() or text in p.description.lower())
            and (mode == "All" or p.source == mode or (mode == "Explicit" and p.explicit))])

    def load_updates(self):
        self.update_note.setText("Checking...")
        self.update_list.clear()

        def done(result):
            rows, note = result
            self.update_note.setText(f"{len(rows)} updates available. {note}")
            for row in rows:
                self.update_list.addTopLevelItem(QTreeWidgetItem(list(row)))
        self.tasks.submit(self.backend.updates, done)

    # ---- details
    def open_details(self, pkg: Package):
        self.current = pkg
        self.stack.setCurrentIndex(6)
        self.detail_title.setText(pkg.name)
        self.detail_text.setPlainText("Loading...")
        self.action.setEnabled(False)
        while self.links.count():
            self.links.takeAt(0).widget().deleteLater()

        def done(info):
            if self.current is pkg:
                self.show_details(pkg, info)
        self.tasks.submit(lambda: self.backend.details(pkg), done)

    def show_details(self, pkg: Package, info: dict):
        pkg.installed = "Installed Version" in info or pkg.installed
        url = info.get("URL", "")
        lines = [info.get("Description", pkg.description), "",
                 f"Source: {pkg.source}",
                 "Upstream developer: not provided by package metadata",
                 "Package maintainer: "
                 + info.get("Maintainer", info.get("Packager", "Unknown"))]
        for key in ("Version", "Installed Version", "Repository", "Architecture",
                    "Licenses", "Download Size", "Installed Size", "Install Reason",
                    "Depends On", "Optional Deps"):
            if info.get(key):
                lines.append(f"{key}: {info[key]}")
        if pkg.source == "AUR":
            lines += ["", "AUR packages are community-submitted. Read the PKGBUILD "
                          "before installing."]
        self.detail_text.setPlainText("\n".join(lines))

        links = []
        if url.startswith(("https://", "http://")):
            code = re.match(r"https?://(www\.)?(github|gitlab)\.com/", url)
            links.append(("Source code" if code else "Official website", url))
        if pkg.source == "AUR":
            base = "https://aur.archlinux.org"
            links.append(("AUR page", f"{base}/packages/{pkg.name}"))
            links.append(("View PKGBUILD", f"{base}/cgit/aur.git/tree/PKGBUILD?h="
                          + info.get("Package Base", pkg.name)))
        else:
            links.append(("Arch package page",
                          f"https://archlinux.org/packages/?q={pkg.name}"))
        for label, target in links:
            self.links.addWidget(button(
                label, lambda t=target: QDesktopServices.openUrl(QUrl(t))))

        protected = pkg.installed and pkg.name in PROTECTED
        self.action.setText("System package" if protected
                            else "Uninstall" if pkg.installed else "Install")
        self.action.setEnabled(not protected)

    # ---- package operations
    def package_action(self):
        pkg = self.current
        action = "remove" if pkg.installed else "install"
        if action == "install" and pkg.source == "AUR":
            # yay needs a real terminal for PKGBUILD review and sudo prompts
            self.terminal(["yay", "-S", "--", check_name(pkg.name)])
            return

        def confirm(changes):
            verb = "Install" if action == "install" else "Remove"
            if self.ask(f"{verb} these {pkg.source} packages?\n\n{changes}"):
                flag = "-S" if action == "install" else "-R"
                extra = ["--needed"] if action == "install" else []
                self.privileged([flag, *extra, "--noconfirm", "--", pkg.name])
        self.tasks.submit(lambda: self.backend.preview(action, pkg.name), confirm)

    def upgrade(self):
        if self.ask("Upgrade the whole system (pacman -Syu)? This can change many "
                    "packages and may need follow-up steps."):
            self.privileged(["-Syu", "--noconfirm"])

    def ask(self, message: str) -> bool:
        return QMessageBox.question(self, "Confirm", message) == \
            QMessageBox.StandardButton.Yes

    def privileged(self, args: list[str]):
        """Only pacman is elevated, via polkit. The GUI stays unprivileged."""
        if self.process:
            return self.show_error("Another operation is still running.")
        if Path("/var/lib/pacman/db.lck").exists():
            return self.show_error("The pacman database is locked. Close other "
                                   "package managers and try again.")
        if not shutil.which("pkexec"):
            return self.show_error("pkexec not found. Install polkit.")
        self.log.show()
        self.log.setPlainText("$ pacman " + " ".join(args) + "\n")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda: self.log.appendPlainText(
            bytes(proc.readAllStandardOutput()).decode(errors="replace").rstrip()))
        proc.finished.connect(self.operation_done)
        proc.errorOccurred.connect(
            lambda e: e == QProcess.ProcessError.FailedToStart
            and self.operation_done(-1))
        proc.start("pkexec", [self.backend.pacman, *args])

    def operation_done(self, code: int, *_):
        self.process = None
        message = {0: "Done.", 126: "Authorisation cancelled.",
                   127: "Authorisation failed."}.get(code, f"Failed (exit {code}).")
        self.log.appendPlainText(message)
        logging.info("operation finished: %s", code)
        if self.current and self.stack.currentIndex() == 6:
            self.current.installed = False  # re-read the real state
            self.open_details(self.current)

    def terminal(self, command: list[str]):
        if not self.backend.aur:
            return self.show_error("AUR support is off or yay is not installed.")
        for name, flag in (("konsole", ["-e"]), ("alacritty", ["-e"]), ("kitty", []),
                           ("foot", []), ("gnome-terminal", ["--"]), ("xterm", ["-e"])):
            if shutil.which(name):
                QProcess.startDetached(name, [*flag, *command])
                return
        self.show_error("No terminal found. Run manually: " + " ".join(command))

    # ---- settings, errors, closing
    def set_option(self, key: str, value):
        self.cfg[key] = value
        try:
            save_config(self.cfg)
        except OSError as exc:
            self.show_error(f"Could not save settings: {exc}")
        if key == "theme":
            self.apply_theme()

    def apply_theme(self):
        self.app.setStyleSheet(stylesheet(self.cfg["theme"], self.app))

    def show_error(self, message: str):
        QMessageBox.warning(self, "ArchStore", message)

    def closeEvent(self, event):
        if self.process:
            self.show_error("Wait for the package operation to finish.")
            event.ignore()
        else:
            event.accept()


def main() -> int:
    if os.geteuid() == 0:
        print("Do not run ArchStore as root.", file=sys.stderr)
        return 1
    CONFIG.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=CONFIG / "archstore.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    app = QApplication(sys.argv)
    window = Window(app)
    window.show()
    if not window.backend.pacman:
        window.show_error("Pacman was not found. ArchStore needs Arch Linux.")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
