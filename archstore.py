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
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
    QFrame, QGridLayout, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QScrollArea, QStackedWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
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


def parse_updates(text: str, source: str) -> list[tuple[str, str, str, str]]:
    """Parse `checkupdates`, `pacman -Qu`, or `yay -Qua` update lines."""
    rows = []
    for line in text.splitlines():
        match = re.match(r"^(\S+)\s+(\S+)\s+->\s+(\S+)(?:\s+.*)?$", line)
        if match:
            rows.append((match.group(1), match.group(2),
                         match.group(3), source))
    return rows


class Backend:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.pacman = shutil.which("pacman")
        self.yay = shutil.which("yay")
        self._installed_names: set[str] = set()

    @property
    def aur(self) -> bool:
        return bool(self.yay and self.cfg["aur"])

    def installed_names(self) -> set[str]:
        names = set(run(["pacman", "-Qq"]).split())
        self._installed_names = names
        return names

    def reconcile_installed(self, packages: list[Package]) -> list[Package]:
        if not self._installed_names:
            self.installed_names()
        for package in packages:
            if package.source != "AUR":
                package.installed = package.name in self._installed_names
        return packages

    def search(self, query: str, source: str) -> tuple[list[Package], str]:
        # pacman treats terms as regex, so escape metacharacters.
        terms = [re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", t) for t in query.split()]
        results, warning = [], ""
        if source != "AUR" and self.pacman:
            results += parse_search(run(["pacman", "-Ss", "--", *terms], ok=(0, 1)))
        elif source != "AUR":
            warning = "Pacman is missing."
        if source != "Official" and self.aur and len(query) >= 3:
            try:  # an AUR/network failure must not hide official results
                results += parse_search(
                    run(["yay", "-Ss", "--aur", "--", *terms], ok=(0, 1)))
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                warning = f"{warning} AUR search failed: {exc}".strip()
        elif source == "AUR" and not self.aur:
            warning = f"{warning} AUR results are unavailable: yay is missing or disabled.".strip()
        seen: set[tuple[str, str]] = set()
        unique: list[Package] = []
        for package in results:
            key = (package.source, package.name)
            if key not in seen:
                seen.add(key)
                unique.append(package)
        results = unique
        low = query.lower()
        results.sort(key=lambda p: (p.name != low, low not in p.name, p.name))
        self.reconcile_installed(results)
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
        try:
            remote = parse_info(run([tool, "-Si", "--", name], ok=(0, 1)))
        except (RuntimeError, subprocess.TimeoutExpired):
            remote = []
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
        rows = parse_updates(text, "Official")
        if self.aur:
            try:
                text = run(["yay", "-Qua"], ok=(0, 1), timeout=180)
                rows += parse_updates(text, "AUR")
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                note += f" AUR check failed: {exc}"
        return rows, note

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
    QFrame#packageCard {{ background: {panel}; border: 1px solid {line};
        border-radius: 8px; }}
    QLabel#packageName {{ font-size: 16px; font-weight: 600; }}
    QLabel#packageMeta {{ color: #1793d1; font-size: 12px; }}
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
        if not packages:
            empty = QLabel("No packages match the current filters.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(20, 40, 20, 40)
            self.grid.addWidget(empty, 0, 0)
            return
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


def sort_packages(packages: list[Package], mode: str) -> list[Package]:
    if mode == "Name":
        return sorted(packages, key=lambda p: p.name.lower())
    if mode == "Source":
        return sorted(packages, key=lambda p: (p.source, p.name.lower()))
    if mode == "Installed":
        return sorted(packages, key=lambda p: (not p.installed, p.name.lower()))
    return list(packages)


class PackageGrid(QScrollArea):
    """Card-based package browser."""

    def __init__(self, open_package):
        super().__init__()
        self.open_package = open_package
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.grid.setSpacing(10)
        self.setWidget(self.container)

    def clear(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def show_packages(self, packages: list[Package]):
        self.clear()
        if not packages:
            empty = QLabel("No packages match the current filters.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(20, 40, 20, 40)
            self.grid.addWidget(empty, 0, 0)
            return
        for index, package in enumerate(packages):
            card = QFrame()
            card.setObjectName("packageCard")
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.mouseReleaseEvent = lambda event, p=package: (
                self.open_package(p)
                if event.button() == Qt.MouseButton.LeftButton else None)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)

            name = QLabel(package.name)
            name.setObjectName("packageName")
            card_layout.addWidget(name)

            status = "Installed" if package.installed else "Not installed"
            if package.installed and package.explicit is False:
                status = "Dependency"
            meta = QLabel(f"{package.source}  |  {status}")
            meta.setObjectName("packageMeta")
            card_layout.addWidget(meta)

            description = QLabel(package.description or "No description available.")
            description.setWordWrap(True)
            description.setMinimumHeight(42)
            card_layout.addWidget(description)

            open_button = QPushButton("View details")
            open_button.clicked.connect(
                lambda _=False, p=package: self.open_package(p))
            card_layout.addWidget(open_button)

            row, column = divmod(index, 3)
            self.grid.addWidget(card, row, column)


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
        self.pending_yay_build = False
        self.search_cache: dict[tuple[str, str], tuple[list[Package], str]] = {}
        self.detail_cache: dict[tuple[str, str], dict[str, str]] = {}
        self.category_cache: dict[str, list[Package]] = {}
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
        self.operation_status = QLabel()
        self.operation_status.setWordWrap(True)
        self.operation_status.hide()
        self.operation_progress = QProgressBar()
        self.operation_progress.setRange(0, 0)
        self.operation_progress.setMaximumHeight(14)
        self.operation_progress.hide()
        right = QVBoxLayout()
        right.addWidget(self.stack)
        right.addWidget(self.operation_status)
        right.addWidget(self.operation_progress)
        right.addWidget(self.log)
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.addWidget(self.nav)
        layout.addLayout(right)
        self.setCentralWidget(root)
        self.apply_theme()
        self.nav.setCurrentRow(0)
        if self.backend.pacman:
            self.tasks.submit(self.backend.installed, self.set_installed)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.focus_search)
        QShortcut(QKeySequence("/"), self, activated=self.focus_search)
        QShortcut(QKeySequence("Escape"), self, activated=self.back_from_details)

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
        self.featured = PackageGrid(self.open_details)
        layout.addWidget(self.featured)
        return widget

    def discover_page(self):
        widget, layout = self.page("Discover")
        self.query = QLineEdit(placeholderText="Package name or purpose (2+ characters)")
        self.source = combo(["All", "Official", "AUR"], lambda _: self.search(),
                            self.cfg["source"])
        self.state = combo(["Any status", "Installed", "Not installed"],
                           lambda _: self.filter_results())
        self.sort = combo(["Relevance", "Name", "Source", "Installed"],
                          lambda _: self.filter_results(), "Relevance")
        row = QHBoxLayout()
        row.addWidget(self.query, 1)
        row.addWidget(self.source)
        row.addWidget(self.state)
        row.addWidget(self.sort)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.results = PackageGrid(self.open_details)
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
        row.addWidget(button("Refresh", self.refresh_installed))
        self.installed_status = QLabel("Loading installed packages...")
        self.installed_status.setWordWrap(True)
        self.local_list = PackageGrid(self.open_details)
        layout.addLayout(row)
        layout.addWidget(self.installed_status)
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
        self.category_sort = combo(["Name", "Source", "Installed"],
                                   lambda _: self.load_category(), "Name")
        row = QHBoxLayout()
        row.addWidget(self.category)
        row.addWidget(self.category_sort)
        layout.addLayout(row)
        self.category_list = PackageGrid(self.open_details)
        layout.addWidget(self.category_list)
        return widget

    def settings_page(self):
        widget, layout = self.page("Settings")
        aur = QCheckBox("Enable AUR support (needs yay)")
        aur.setChecked(self.cfg["aur"])
        aur.toggled.connect(lambda on: self.set_option("aur", on))
        layout.addWidget(aur)
        layout.addWidget(QLabel("AUR helper"))
        self.yay_status = QLabel()
        self.yay_status.setWordWrap(True)
        self.install_yay_button = button("Install Yay", self.install_yay)
        self.update_yay_status()
        layout.addWidget(self.yay_status)
        layout.addWidget(self.install_yay_button)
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
    def focus_search(self):
        self.nav.setCurrentRow(1)
        self.query.setFocus()
        self.query.selectAll()

    def back_from_details(self):
        if self.stack.currentIndex() == 6:
            self.open_page(self.nav.currentRow())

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
                self.category_cache[chosen] = packages
                shown = sort_packages(packages, self.category_sort.currentText())
                self.category_list.show_packages(shown)
        cached = self.category_cache.get(chosen)
        if cached is not None:
            done(cached)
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
        if len(query) < 2:
            self.found = []
            self.results.clear()
            self.status.setText("Type at least 2 characters.")
            return
        key = (query.lower(), source)
        cached = self.search_cache.get(key)
        if cached:
            self.found, warning = cached
            self.filter_results()
            if warning:
                self.status.setText(f"Cached result. {warning}")
            else:
                self.status.setText("Cached result. Refreshing...")
        else:
            self.status.setText("Searching...")

        def done(result):
            if ticket != self.search_id:
                return
            self.found, warning = result
            self.search_cache[key] = result
            self.filter_results()
            if warning:
                self.status.setText(warning)
        self.tasks.submit(lambda: self.backend.search(query, source), done)

    def filter_results(self):
        wanted = self.state.currentText()
        shown = [p for p in self.found if wanted == "Any status"
                 or p.installed == (wanted == "Installed")]
        shown = sort_packages(shown, self.sort.currentText())
        self.results.show_packages(shown)
        hint = "" if self.backend.aur else " AUR results are off or yay is missing."
        self.status.setText(f"{len(shown)} results.{hint}")

    def set_installed(self, packages):
        self.installed_cache = packages
        explicit_count = sum(p.explicit is True for p in packages)
        aurt_count = sum(p.source == "AUR" for p in packages)
        self.installed_status.setText(
            f"{len(packages)} packages installed "
            f"({explicit_count} explicit, {aurt_count} AUR/local foreign).")
        self.filter_installed()

    def refresh_installed(self):
        self.installed_status.setText("Refreshing installed packages...")
        self.tasks.submit(self.backend.installed, self.set_installed)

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
        key = (pkg.source, pkg.name)
        while self.links.count():
            self.links.takeAt(0).widget().deleteLater()
        cached = self.detail_cache.get(key)
        if cached is not None:
            self.show_details(pkg, cached)
            self.detail_text.setPlainText(
                self.detail_text.toPlainText() + "\n\nRefreshing package metadata...")
        else:
            self.detail_text.setPlainText("Loading...")
            self.action.setEnabled(False)

        def done(info):
            if self.current is pkg:
                self.detail_cache[key] = info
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
        if pkg is None:
            return
        action = "remove" if pkg.installed else "install"
        if action == "install" and pkg.source == "AUR":
            name = check_name(pkg.name)
            if self.ask(
                f"Install {name} from the AUR?\n\n"
                "AUR packages are community-provided. ArchStore will open a terminal "
                "so you can review the PKGBUILD and build process before or during "
                "installation.\n\nContinue?"
            ):
                self.terminal(["yay", "-S", "--", name])
            return

        def confirm(changes):
            verb = "Install" if action == "install" else "Remove"
            if self.ask(f"{verb} these {pkg.source} packages?\n\n{changes}"):
                flag = "-S" if action == "install" else "-R"
                extra = ["--needed"] if action == "install" else []
                self.privileged(
                    [flag, *extra, "--noconfirm", "--", pkg.name],
                    f"{verb}ing {pkg.name}...")
        self.tasks.submit(lambda: self.backend.preview(action, pkg.name), confirm)

    def upgrade(self):
        if self.ask("Upgrade the whole system (pacman -Syu)? This can change many "
                    "packages and may need follow-up steps."):
            self.privileged(["-Syu", "--noconfirm"], "Upgrading the system...")

    def update_yay_status(self):
        if self.backend.yay:
            self.yay_status.setText("Yay is installed.")
            self.install_yay_button.setText("Yay installed")
            self.install_yay_button.setEnabled(False)
        else:
            self.yay_status.setText(
                "Yay is not installed. ArchStore can install its build dependencies "
                "and open a terminal for the community package build."
            )
            self.install_yay_button.setText("Install Yay")
            self.install_yay_button.setEnabled(bool(self.backend.pacman))

    def install_yay(self):
        if self.backend.yay:
            return
        if not shutil.which("pkexec"):
            return self.show_error("pkexec not found. Install polkit first.")
        if not shutil.which("git"):
            git_message = "ArchStore will install git and base-devel using Polkit."
        else:
            git_message = "ArchStore will ensure git and base-devel are installed using Polkit."
        if not self.ask(
            "Install Yay?\n\n"
            f"{git_message}\n"
            "After dependencies are prepared, ArchStore will open a terminal and run "
            "a fixed build script for the Yay AUR package. Review the output before "
            "making any changes in the terminal."
        ):
            return
        self.pending_yay_build = True
        self.privileged(
            ["-S", "--needed", "--noconfirm", "--", "git", "base-devel"],
            "Installing git and base-devel...")

    def ask(self, message: str) -> bool:
        return QMessageBox.question(self, "Confirm", message) == \
            QMessageBox.StandardButton.Yes

    def privileged(self, args: list[str], status: str = "Package operation running..."):
        """Only pacman is elevated, via polkit. The GUI stays unprivileged."""
        if self.process:
            return self.show_error("Another operation is still running.")
        if Path("/var/lib/pacman/db.lck").exists():
            return self.show_error("The pacman database is locked. Close other "
                                   "package managers and try again.")
        if not shutil.which("pkexec"):
            return self.show_error("pkexec not found. Install polkit.")
        self.action.setEnabled(False)
        self.action.setText("Working...")
        self.log.show()
        self.operation_status.setText(status)
        self.operation_status.show()
        self.operation_progress.show()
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
        if self.process is None:
            return
        self.process = None
        message = {0: "Done.", 126: "Authorisation cancelled.",
                   127: "Authorisation failed."}.get(code, f"Failed (exit {code}).")
        self.operation_progress.hide()
        self.operation_status.setText(message)
        self.operation_status.show()
        QTimer.singleShot(8000, lambda: self.operation_status.setVisible(
            self.process is not None))
        self.log.appendPlainText(message)
        logging.info("operation finished: %s", code)
        if self.pending_yay_build:
            self.pending_yay_build = False
            if code == 0:
                script = Path(__file__).resolve().parent / "install_yay.sh"
                self.terminal(["bash", str(script)], allow_missing_yay=True)
            else:
                self.show_error("Yay dependencies were not installed. The build was cancelled.")
            self.backend.yay = shutil.which("yay")
            self.update_yay_status()
            return
        self.search_cache.clear()
        self.detail_cache.clear()
        self.category_cache.clear()
        self.tasks.submit(self.backend.installed, self.set_installed)
        if self.backend.pacman:
            self.tasks.submit(self.backend.installed_names, lambda _=None: None)
        if self.current and self.stack.currentIndex() == 6:
            self.open_details(self.current)
        elif self.stack.currentIndex() == 2:
            self.tasks.submit(self.backend.installed, self.set_installed)
        elif self.stack.currentIndex() == 3:
            self.load_updates()

    def terminal(self, command: list[str], allow_missing_yay: bool = False):
        if not allow_missing_yay and not self.backend.aur:
            return self.show_error("AUR support is off or yay is not installed.")
        self.operation_status.setText("A terminal operation is running. ArchStore will refresh when you return.")
        self.operation_status.show()
        for name, flag in (("konsole", ["-e"]), ("alacritty", ["-e"]), ("kitty", ["-e"]),
                           ("foot", ["-e"]), ("gnome-terminal", ["--"]), ("xterm", ["-e"])):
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
    app.setApplicationName("ArchStore")
    app.setOrganizationName("ArchStore")
    window = Window(app)
    window.show()
    if not window.backend.pacman:
        window.show_error("Pacman was not found. ArchStore needs Arch Linux.")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
