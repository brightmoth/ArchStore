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
import platform
import urllib.parse
import urllib.request
import urllib.error
from difflib import get_close_matches
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from time import monotonic

from src.system.privileges import build_helper_command
from src.metadata.appstream import AppStreamService, expand_search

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
DEFAULTS = {
    "theme": "system",
    "aur": True,
    "source": "All",
    "accent": "blue",
    "density": "comfortable",
}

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


def redact_sensitive_text(text: str) -> str:
    text = re.sub(
        r"(authorization|password|token|secret)([=:]\s*)[^\s]+",
        r"\1\2[REDACTED]",
        text,
        flags=re.IGNORECASE)
    text = re.sub(
        r"https://[^/\s]+:[^@\s]+@[^\s]+",
        "[REDACTED_URL]",
        text)
    return text

INSTALLED_TTL = 60
SEARCH_TTL = 300
DETAIL_TTL = 900
CATEGORY_TTL = 300
UPDATES_TTL = 300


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
    application_name: str = ""
    kind: str = "Package"
    developer: str = ""
    maintainer: str = ""
    website: str = ""
    repository_url: str = ""
    icon: str = ""
    screenshot: str = ""
    categories: list[str] | None = None


# ---------------------------------------------------------------- backend
def run(args: list[str], ok: tuple[int, ...] = (0,), timeout: int = 90) -> str:
    """Run a command without a shell, with untranslated output for parsing."""
    logging.info("run: %s", redact_sensitive_text(" ".join(args)))
    env = os.environ | {"LC_ALL": "C.UTF-8"}
    proc = subprocess.run(args, capture_output=True, text=True, env=env, timeout=timeout)
    if proc.returncode not in ok:
        raise RuntimeError(proc.stderr.strip() or f"{args[0]} exited {proc.returncode}")
    return proc.stdout


def check_name(name: str) -> str:
    if not NAME_RE.match(name):
        raise ValueError(f"Invalid package name: {name!r}")
    return name


def aur_makepkg_args() -> list[str]:
    return [
        "--syncdeps",
        "--clean",
        "--rmdeps",
        "--install",
        "--needed",
    ]


def aur_clone_url(package_base: str) -> str:
    base = check_name(package_base)
    return f"https://aur.archlinux.org/{base}.git"


def parse_package_preview(text: str) -> dict:
    """Parse Pacman's --print preview into a safe confirmation summary."""
    install: list[str] = []
    upgrade: list[str] = []
    download_size = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        fields = line.split("|")
        name = fields[0].strip()
        if not name:
            continue
        try:
            name = check_name(name)
        except ValueError:
            continue
        install.append(name)
        if len(fields) > 3:
            size_text = fields[3].strip()
            match = re.match(r"^([0-9]+)", size_text)
            if match:
                download_size += int(match.group(1))
            else:
                human = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*(KiB|MiB|GiB)", size_text)
                if human:
                    amount = float(human.group(1))
                    unit = human.group(2)
                    multiplier = {"KiB": 1024, "MiB": 1024**2, "GiB": 1024**3}[unit]
                    download_size += int(amount * multiplier)
    unique_install = list(dict.fromkeys(install))
    return {
        "install": unique_install,
        "upgrade": upgrade,
        "remove": [],
        "download_bytes": download_size,
    }


def format_transaction_preview(preview: dict, requested: list[str] | None = None) -> str:
    install = preview.get("install", [])
    upgrade = preview.get("upgrade", [])
    remove = preview.get("remove", [])
    lines: list[str] = []
    requested = list(dict.fromkeys(requested or []))
    if requested:
        lines.append("Requested dependencies:")
        lines.extend(f"- {name}" for name in requested)
        lines.append("")
    if install:
        lines.append("Packages and dependencies to install:")
        lines.extend(f"- {name}" for name in install)
        lines.append("")
    if upgrade:
        lines.append("Packages to upgrade:")
        lines.extend(f"- {name}" for name in upgrade)
        lines.append("")
    if remove:
        lines.append("Packages to remove:")
        lines.extend(f"- {name}" for name in remove)
        lines.append("")
    size = preview.get("download_bytes", 0)
    if size:
        lines.append(f"Download size: {size / 1024 / 1024:.1f} MiB")
    else:
        lines.append("Download size: unavailable")
    if not install and not upgrade and not remove:
        lines.append("No package changes reported.")
    return "\n".join(lines)


def parse_optional_dependencies(value: str) -> list[str]:
    """Extract package names from Pacman/Yay's Optional Deps metadata."""
    dependencies: list[str] = []
    for line in re.split(r"\n| {2,}", value):
        line = line.strip()
        if not line:
            continue
        match = re.match(r"^([A-Za-z0-9@_+][A-Za-z0-9@._+-]*)(?:(?:<|>|=)[^\s:]*)?", line)
        if not match:
            continue
        name = match.group(1)
        try:
            dependencies.append(check_name(name))
        except ValueError:
            continue
    return list(dict.fromkeys(dependencies))


def parse_required_dependencies(value: str) -> list[str]:
    """Extract required package names from Pacman metadata."""
    dependencies: list[str] = []
    for line in re.split(r"\n| {2,}", value):
        line = line.strip()
        if not line:
            continue
        for part in re.split(r"\s+", line):
            match = re.match(
                r"^([A-Za-z0-9@_+][A-Za-z0-9@._+-]*)"
                r"(?:[<>=].*)?$",
                part)
            if not match:
                continue
            try:
                dependencies.append(check_name(match.group(1)))
            except ValueError:
                continue
    return list(dict.fromkeys(dependencies))


def package_provenance(
        name: str,
        source: str,
        info: dict,
        installed: bool = False) -> list[dict]:
    upstream = (
        info.get("Developer")
        or info.get("AppStream Name")
        or info.get("Application Name")
        or "Unavailable")
    maintainer = (
        info.get("AUR Maintainer")
        or info.get("Maintainer")
        or info.get("Packager")
        or "Unavailable")
    if source == "AUR":
        channel = "AUR community package"
        channel_detail = info.get("AUR Package Base", name)
    else:
        repository = info.get("Repository", "")
        channel = "Arch Linux repository"
        if repository:
            channel += " - " + repository
        channel_detail = "Official package"
    local = info.get("Installed Version", "")
    return [
        {"stage": "Upstream project", "name": upstream,
         "detail": info.get("URL", "Homepage unavailable")},
        {"stage": "Arch package maintainer", "name": maintainer,
         "detail": "Packages software for " +
                   ("AUR" if source == "AUR" else "Arch Linux")},
        {"stage": "Distribution channel", "name": channel,
         "detail": channel_detail},
        {"stage": "Your system", "name":
         ("Installed " + local) if installed and local
         else ("Installed" if installed else "Not installed"),
         "detail": "Install reason: " + info.get("Install Reason", "Unavailable")
         if installed else "No local Pacman package selected"},
    ]


def parse_aur_rpc(text: str) -> dict:
    """Parse the AUR RPC v5 info response for one package."""
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {}
    results = payload.get("results", [])
    return results[0] if results else {}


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


def parse_updates(text: str, source: str) -> list[tuple[str, str, str, str, str]]:
    """Parse `checkupdates`, `pacman -Qu`, or `yay -Qua` update lines."""
    rows = []
    for line in text.splitlines():
        match = re.match(r"^(\S+)\s+(\S+)\s+->\s+(\S+)(?:\s+.*)?$", line)
        if match:
            rows.append((match.group(1), match.group(2),
                         match.group(3), source, ""))
    return rows


class Backend:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.pacman = shutil.which("pacman")
        self.yay = shutil.which("yay")
        self.appstream = AppStreamService()
        self._installed_names: set[str] = set()
        self._installed_names_at = 0.0
        self._installed_cache: list[Package] | None = None
        self._installed_cache_at = 0.0
        self._curated_cache: dict[tuple[str, ...], tuple[float, list[Package]]] = {}
        self._detail_cache: dict[tuple[str, str], tuple[float, dict[str, str]]] = {}
        self._updates_cache: tuple[float, tuple[list[tuple], str]] | None = None
        self._cache_lock = RLock()

    @property
    def aur(self) -> bool:
        return bool(self.yay and self.cfg["aur"])

    def installed_names(self) -> set[str]:
        with self._cache_lock:
            if (self._installed_names_at
                    and monotonic() - self._installed_names_at < INSTALLED_TTL):
                return set(self._installed_names)
        names = set(run(["pacman", "-Qq"]).split())
        with self._cache_lock:
            self._installed_names = names
            self._installed_names_at = monotonic()
        return set(names)

    def reconcile_installed(self, packages: list[Package]) -> list[Package]:
        if not self._installed_names:
            self.installed_names()
        for package in packages:
            if package.source != "AUR":
                package.installed = package.name in self._installed_names
        return packages

    def enrich_applications(self, packages: list[Package], limit: int = 60) -> list[Package]:
        """Attach verified AppStream presentation fields to the first visible cards."""
        if not self.appstream.cli:
            return packages
        for package in packages[:limit]:
            if package.source != "Official":
                continue
            metadata = self.appstream.for_package(package.name)
            if not metadata:
                continue
            package.application_name = metadata.name
            package.kind = metadata.kind
            package.developer = metadata.developer
            package.website = metadata.homepage
            package.repository_url = ""
            package.icon = self.appstream.find_icon(metadata)
            package.screenshot = metadata.screenshot
            package.categories = metadata.categories
            package.description = metadata.summary or metadata.description or package.description
        return packages

    def search(self, query: str, source: str) -> tuple[list[Package], str]:
        # pacman treats terms as regex, so escape metacharacters.
        expanded = expand_search(query)
        synonym_search = len(expanded) > 1
        terms = [re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", t)
                 for t in (expanded[1:] if synonym_search else query.split())]
        results, warning = [], ""
        if source != "AUR" and self.pacman:
            if synonym_search:
                for term in terms:
                    results += parse_search(
                        run(["pacman", "-Ss", "--", term], ok=(0, 1)))
            else:
                results += parse_search(run(["pacman", "-Ss", "--", *terms], ok=(0, 1)))
        elif source != "AUR":
            warning = "Pacman is missing."
        if source != "Official" and self.aur and len(query) >= 3:
            try:  # an AUR/network failure must not hide official results
                if synonym_search:
                    for term in terms:
                        results += parse_search(
                            run(["yay", "-Ss", "--aur", "--", term], ok=(0, 1)))
                else:
                    results += parse_search(
                        run(["yay", "-Ss", "--aur", "--", *terms], ok=(0, 1)))
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                warning = f"{warning} AUR search failed: {exc}".strip()
        elif source == "AUR" and not self.aur:
            warning = f"{warning} AUR results are unavailable: yay is missing or disabled.".strip()
        if source != "AUR":
            try:
                for metadata in self.appstream.search(query):
                    if not metadata.package:
                        continue
                    results.append(Package(
                        metadata.package,
                        description=metadata.summary or metadata.description,
                        source="Official",
                        application_name=metadata.name,
                        kind=metadata.kind,
                        developer=metadata.developer,
                        website=metadata.homepage,
                        icon=self.appstream.find_icon(metadata),
                        screenshot=metadata.screenshot,
                        categories=metadata.categories,
                    ))
            except (RuntimeError, subprocess.TimeoutExpired, OSError):
                pass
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
        results = results[:400]
        self.enrich_applications(results)
        return results, warning

    def installed(self) -> list[Package]:
        with self._cache_lock:
            if (self._installed_cache is not None
                    and monotonic() - self._installed_cache_at < INSTALLED_TTL):
                return list(self._installed_cache)
        foreign = set(run(["pacman", "-Qmq"], ok=(0, 1)).split())
        packages = [Package(
            d["Name"], d.get("Version", ""), d.get("Description", ""),
            # "foreign" = not in a sync repo: usually AUR, sometimes a local build
            "AUR" if d["Name"] in foreign else "Official", True,
            d.get("Install Reason", "").startswith("Explicitly"))
            for d in parse_info(run(["pacman", "-Qi"]))]
        self.enrich_applications(packages)
        with self._cache_lock:
            self._installed_cache = packages
            self._installed_cache_at = monotonic()
        return list(packages)

    def curated(self, names: list[str]) -> list[Package]:
        """Return only the curated names that really exist in the repos."""
        key = tuple(names)
        with self._cache_lock:
            cached = self._curated_cache.get(key)
            if cached and monotonic() - cached[0] < CATEGORY_TTL:
                return list(cached[1])
        have = self.installed_names()
        # pacman -Si exits 1 if any name is missing, but still prints the rest
        data = parse_info(run(["pacman", "-Si", "--", *names], ok=(0, 1)))
        unique = {d["Name"]: d for d in reversed(data)}
        packages = [Package(n, unique[n].get("Version", ""),
                            unique[n].get("Description", ""), installed=n in have)
                    for n in names if n in unique]
        self.enrich_applications(packages)
        with self._cache_lock:
            self._curated_cache[key] = (monotonic(), packages)
        return list(packages)

    def details(self, pkg: Package) -> dict[str, str]:
        name = check_name(pkg.name)
        key = (pkg.source, name)
        with self._cache_lock:
            cached = self._detail_cache.get(key)
            if cached and monotonic() - cached[0] < DETAIL_TTL:
                return dict(cached[1])
        local = parse_info(run(["pacman", "-Qi", "--", name], ok=(0, 1)))
        tool = "yay" if pkg.source == "AUR" and self.yay else "pacman"
        try:
            remote = parse_info(run([tool, "-Si", "--", name], ok=(0, 1)))
        except (RuntimeError, subprocess.TimeoutExpired):
            remote = []
        info = (remote[0] if remote else {}) | {
            k: v for k, v in (local[0] if local else {}).items()
            if k in (
                "Installed Size", "Install Reason", "Required By",
                "Optional For", "Depends On", "Optional Deps")}
        if local:
            info["Installed Version"] = local[0].get("Version", "")
        info = info or (local[0] if local else {})
        if pkg.source == "Official":
            metadata = self.appstream.for_package(name)
            if metadata:
                info.setdefault("Application Name", metadata.name)
                info.setdefault("Developer", metadata.developer)
                info.setdefault("License", metadata.license or info.get("Licenses", ""))
                info.setdefault("URL", metadata.homepage or info.get("URL", ""))
                info.setdefault("AppStream Description", metadata.summary or metadata.description)
                info.setdefault("AppStream Kind", metadata.kind)
                info.setdefault("Categories", ", ".join(metadata.categories or []))
                info.setdefault("Screenshot", metadata.screenshot)
                icon = self.appstream.find_icon(metadata)
                if icon:
                    info.setdefault("Icon", icon)
        else:
            try:
                params = urllib.parse.urlencode({"v": "5", "type": "info",
                                                 "arg[]": name})
                with urllib.request.urlopen(
                        "https://aur.archlinux.org/rpc/?" + params,
                        timeout=15) as response:
                    aur = parse_aur_rpc(response.read().decode("utf-8"))
            except (OSError, urllib.error.URLError, TimeoutError):
                aur = {}
            if aur:
                info.setdefault("AUR Maintainer", aur.get("Maintainer", "None"))
                info.setdefault("AUR Out of Date",
                                "Yes" if aur.get("OutOfDate") else "No")
                info.setdefault("AUR Source", aur.get("URL", ""))
                info.setdefault("AUR Package Base",
                                aur.get("PackageBase", name))
                info.setdefault("AUR Version", aur.get("Version", ""))
                info.setdefault("AUR Package Base", aur.get("PackageBase", name))
                info.setdefault("AUR Votes", str(aur.get("NumVotes", "")))
                info.setdefault("AUR Popularity", str(aur.get("Popularity", "")))
                info.setdefault("AUR Last Modified",
                                str(aur.get("LastModified", "")))
                info.setdefault("AUR URL", aur.get("URL", ""))
                info.setdefault("Description",
                                aur.get("Description", info.get("Description", "")))
                info.setdefault("Depends On",
                                "  ".join(aur.get("Depends", [])))
                info.setdefault("Optional Deps",
                                "\n".join(
                                    aur.get("OptDepends", [])
                                    if isinstance(aur.get("OptDepends"), list)
                                    else []))
        with self._cache_lock:
            self._detail_cache[key] = (monotonic(), dict(info))
        return dict(info)

    def updates(self, force: bool = False) -> tuple[list[tuple], str]:
        with self._cache_lock:
            if (not force
                    and self._updates_cache is not None
                    and monotonic() - self._updates_cache[0] < UPDATES_TTL):
                rows, note = self._updates_cache[1]
                return list(rows), note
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
        if rows:
            sizes: dict[str, str] = {}
            sources = (
                ("Official", "pacman"),
                ("AUR", "yay"),
            )
            for source, tool in sources:
                names = [row[0] for row in rows if row[3] == source]
                if not names or not shutil.which(tool):
                    continue
                try:
                    info = parse_info(run([tool, "-Si", "--", *names],
                                          ok=(0, 1), timeout=180))
                    for block in info:
                        if block.get("Name"):
                            sizes[block["Name"]] = block.get("Download Size", "")
                except (RuntimeError, subprocess.TimeoutExpired):
                    pass
            rows = [
                (name, installed, available, source, sizes.get(name, ""))
                for name, installed, available, source, _size in rows
            ]
        result = (rows, note)
        with self._cache_lock:
            self._updates_cache = (monotonic(), (list(rows), note))
        return result

    def system_overview(self) -> dict:
        os_info = {}
        try:
            for line in Path("/etc/os-release").read_text().splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    os_info[key] = value.strip('"')
        except OSError:
            pass
        pacman_version = run(["pacman", "--version"], ok=(0,), timeout=30).splitlines()
        installed_count = len(self.installed_names())
        update_rows, update_note = self.updates(force=True)
        usage = shutil.disk_usage("/")
        return {
            "distribution": os_info.get("PRETTY_NAME", "Arch Linux"),
            "architecture": platform.machine(),
            "pacman": pacman_version[0].replace(" ", " ", 1) if pacman_version else "Unknown",
            "yay": "Available" if self.yay else "Not installed",
            "installed": installed_count,
            "updates": len(update_rows),
            "disk_free": usage.free,
            "disk_total": usage.total,
            "update_note": update_note,
        }

    def orphan_packages(self) -> list[str]:
        return sorted(set(run(["pacman", "-Qtdq"], ok=(0, 1)).split()))

    def aur_pkgbuild(self, package: str, package_base: str = "") -> str:
        name = check_name(package)
        base = check_name(package_base) if package_base else name
        url = (
            "https://aur.archlinux.org/cgit/aur.git/plain/PKGBUILD"
            "?h=" + urllib.parse.quote(base, safe="")
        )
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "ArchStore/0.1"})
            with urllib.request.urlopen(request, timeout=15) as response:
                text = response.read().decode("utf-8", errors="replace")
                return text[:50000]
        except (OSError, urllib.error.URLError, TimeoutError):
            return "The PKGBUILD could not be retrieved. Open the AUR page to review it manually."

    def cache_info(self) -> dict:
        cache = Path("/var/cache/pacman/pkg")
        files: list[dict] = []
        total = 0
        if cache.is_dir():
            for path in cache.iterdir():
                if path.is_file():
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    total += size
                    files.append({"name": path.name, "size": size})
        files.sort(key=lambda item: item["name"])
        return {"bytes": total, "files": files[-200:]}

    def pacman_log(self, lines: int = 200) -> str:
        log = Path("/var/log/pacman.log")
        try:
            output = log.read_text(errors="replace").splitlines()
            return "\n".join(output[-lines:])
        except OSError:
            return "Pacman log is unavailable."

    def mirror_status(self) -> dict:
        mirrorlist = Path("/etc/pacman.d/mirrorlist")
        mirrors: list[str] = []
        try:
            for line in mirrorlist.read_text(errors="replace").splitlines():
                line = line.strip()
                if line.startswith("Server ="):
                    mirrors.append(line.split("=", 1)[1].strip())
        except OSError:
            pass
        return {
            "count": len(mirrors),
            "mirrors": mirrors[:30],
            "reflector": bool(shutil.which("reflector")),
            "path": str(mirrorlist),
        }

    def refresh_database(self) -> str:
        return run(["pacman", "-Sy"], ok=(0,))

    def fuzzy_expand(self, query: str, candidates: list[str]) -> list[str]:
        low = query.lower().strip()
        return get_close_matches(low, candidates, n=8, cutoff=0.55)

    def preview(self, action: str, name: str, extra_names: list[str] | None = None) -> str:
        """Ask pacman what would change, without changing anything."""
        flag = "-S" if action == "install" else "-R"
        names = [check_name(name)]
        names.extend(check_name(extra) for extra in (extra_names or []))
        return run(["pacman", flag, "--print", "--print-format", "%n %v",
                    "--", *names]).strip()

    def preview_transaction(
            self, action: str, name: str,
            extra_names: list[str] | None = None) -> dict:
        names = [check_name(name)]
        names.extend(check_name(extra) for extra in (extra_names or []))
        if action == "install":
            text = run([
                "pacman", "-S", "--print", "--print-format",
                "%n|%v|%l|%s", "--", *names], ok=(0, 1), timeout=180)
        else:
            text = run([
                "pacman", "-R", "--print", "--print-format",
                "%n|%v|%l|%s", "--", *names], ok=(0, 1), timeout=180)
        preview = parse_package_preview(text)
        if action == "install":
            installed = self.installed_names()
            preview["upgrade"] = [
                package for package in preview["install"] if package in installed]
            preview["install"] = [
                package for package in preview["install"] if package not in installed]
            preview["remove"] = []
        else:
            preview["remove"] = preview["install"]
            preview["install"] = []
            preview["upgrade"] = []
        return preview

    def invalidate_caches(self) -> None:
        with self._cache_lock:
            self._installed_names = set()
            self._installed_names_at = 0.0
            self._installed_cache = None
            self._installed_cache_at = 0.0
            self._curated_cache.clear()
            self._detail_cache.clear()
            self._updates_cache = None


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

    PAGE_SIZE = 60

    def __init__(self, open_package):
        super().__init__()
        self.open_package = open_package
        self.packages: list[Package] = []
        self.visible_count = 0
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
        self.packages = []
        self.visible_count = 0

    def render_next_page(self):
        next_count = min(self.visible_count + self.PAGE_SIZE, len(self.packages))
        for index in range(self.visible_count, next_count):
            package = self.packages[index]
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
        self.visible_count = next_count
        self._remove_load_more()
        if self.visible_count < len(self.packages):
            load_more = QPushButton(
                f"Load more ({len(self.packages) - self.visible_count} remaining)")
            load_more.clicked.connect(self.render_next_page)
            row = (self.visible_count + 2) // 3
            self.grid.addWidget(load_more, row, 0, 1, 3)

    def _remove_load_more(self):
        for index in reversed(range(self.grid.count())):
            item = self.grid.itemAt(index)
            widget = item.widget()
            if isinstance(widget, QPushButton) and widget.text().startswith("Load more"):
                self.grid.removeWidget(widget)
                widget.deleteLater()

    def show_packages(self, packages: list[Package]):
        self.clear()
        if not packages:
            empty = QLabel("No packages match the current filters.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(20, 40, 20, 40)
            self.grid.addWidget(empty, 0, 0)
            return
        self.packages = list(packages)
        self.render_next_page()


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
        self.search_cache: dict[
            tuple[str, str], tuple[float, tuple[list[Package], str]]] = {}
        self.detail_cache: dict[
            tuple[str, str], tuple[float, dict[str, str]]] = {}
        self.category_cache: dict[
            str, tuple[float, list[Package]]] = {}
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
        row.addWidget(button("Check for updates", lambda: self.load_updates(force=True)))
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
        self.recommended_action = button(
            "Install recommended dependencies",
            self.recommended_dependencies_action)
        self.recommended_action.hide()
        self.optional_dependencies: list[str] = []
        row = QHBoxLayout()
        row.addWidget(button("Back", lambda: self.open_page(self.nav.currentRow())))
        row.addStretch()
        row.addWidget(self.recommended_action)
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
            if not self.installed_cache:
                self.tasks.submit(self.backend.installed, self.set_installed)
        elif index == 4:
            self.load_category()

    def load_category(self):
        chosen = self.category.currentText()

        def done(packages):
            if chosen == self.category.currentText():  # ignore stale replies
                self.category_cache[chosen] = (monotonic(), packages)
                shown = sort_packages(packages, self.category_sort.currentText())
                self.category_list.show_packages(shown)
        cached = self.category_cache.get(chosen)
        if cached is not None and monotonic() - cached[0] < CATEGORY_TTL:
            done(cached[1])
            return
        if cached is not None:
            done(cached[1])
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
            cached_at, (cached_packages, warning) = cached
            self.found = cached_packages
            self.filter_results()
            if warning:
                self.status.setText(f"Cached result. {warning}")
            else:
                self.status.setText("Cached result. Refreshing...")
            if monotonic() - cached_at < SEARCH_TTL:
                return
        else:
            self.status.setText("Searching...")

        def done(result):
            if ticket != self.search_id:
                return
            self.found, warning = result
            self.search_cache[key] = (monotonic(), result)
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
        self.backend.invalidate_caches()
        self.tasks.submit(self.backend.installed, self.set_installed)

    def filter_installed(self):
        text, mode = self.local_query.text().lower(), self.local_filter.currentText()
        self.local_list.show_packages([
            p for p in self.installed_cache
            if (text in p.name.lower() or text in p.description.lower())
            and (mode == "All" or p.source == mode or (mode == "Explicit" and p.explicit))])

    def load_updates(self, force: bool = False):
        self.update_note.setText("Checking...")
        self.update_list.clear()

        def done(result):
            rows, note = result
            self.update_note.setText(f"{len(rows)} updates available. {note}")
            for row in rows:
                self.update_list.addTopLevelItem(QTreeWidgetItem(list(row)))
        self.tasks.submit(lambda: self.backend.updates(force=force), done)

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
            cached_at, info = cached
            self.show_details(pkg, info)
            if monotonic() - cached_at < DETAIL_TTL:
                return
            self.detail_text.setPlainText(
                self.detail_text.toPlainText() + "\n\nRefreshing package metadata...")
        else:
            self.detail_text.setPlainText("Loading...")
            self.action.setEnabled(False)

        def done(info):
            if self.current is pkg:
                self.detail_cache[key] = (monotonic(), info)
                self.show_details(pkg, info)
        self.tasks.submit(lambda: self.backend.details(pkg), done)

    def show_details(self, pkg: Package, info: dict):
        pkg.installed = "Installed Version" in info or pkg.installed
        url = info.get("URL", "")
        self.optional_dependencies = parse_optional_dependencies(
            info.get("Optional Deps", ""))
        self.recommended_action.setEnabled(False)
        self.recommended_action.hide()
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
        if self.optional_dependencies and not protected:
            self.recommended_action.setText(
                f"Install {len(self.optional_dependencies)} recommended "
                f"{'dependency' if len(self.optional_dependencies) == 1 else 'dependencies'}")
            self.recommended_action.setEnabled(True)
            self.recommended_action.show()
        else:
            self.recommended_action.setEnabled(False)
            self.recommended_action.hide()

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
                    [flag, *extra, "--", pkg.name],
                    f"{verb}ing {pkg.name}...")
        self.tasks.submit(lambda: self.backend.preview(action, pkg.name), confirm)

    def recommended_dependencies_action(self):
        pkg = self.current
        if pkg is None or not self.optional_dependencies:
            return
        names = [pkg.name] if not pkg.installed else []
        names.extend(self.optional_dependencies)
        names = list(dict.fromkeys(names))
        if pkg.source == "AUR":
            if self.ask(
                "Install recommended dependencies?\n\n"
                f"The following packages will be sent to Yay:\n"
                f"{chr(10).join(names)}\n\nContinue?"
            ):
                self.terminal(["yay", "-S", "--", *names])
            return

        def confirm(changes):
            if self.ask(
                "Install these recommended dependencies?\n\n"
                f"{changes}\n\nOnly missing packages will be installed."
            ):
                self.privileged(
                    ["-S", "--needed", "--", *names],
                    "Installing recommended dependencies...")

        self.tasks.submit(
            lambda: self.backend.preview("install", names[0],
                                         names[1:] if len(names) > 1 else None),
            confirm)

    def upgrade(self):
        if self.ask("Upgrade the whole system (pacman -Syu)? This can change many "
                    "packages and may need follow-up steps."):
            self.privileged(["-Syu"], "Upgrading the system...")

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
            ["-S", "--needed", "--", "git", "base-devel"],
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
        if "-Syu" in args:
            helper_command = build_helper_command("upgrade", [])
        elif args and args[0] == "-R":
            names = args[args.index("--") + 1:] if "--" in args else []
            helper_command = build_helper_command("remove", names)
        elif args and args[0] == "-S":
            names = args[args.index("--") + 1:] if "--" in args else []
            helper_command = build_helper_command("install", names)
        else:
            helper_command = None
        if helper_command is None:
            return self.show_error(
                "The ArchStore privileged helper is unavailable or this action is blocked.")
        self.action.setEnabled(False)
        self.action.setText("Working...")
        self.recommended_action.setEnabled(False)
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
        proc.start(helper_command[0], helper_command[1:])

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
        self.backend.invalidate_caches()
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
    from main import main as qml_main
    return qml_main()


if __name__ == "__main__":
    sys.exit(main())
