"""Plain-Python Pacman and metadata service for the GTK migration."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from difflib import get_close_matches
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from src.metadata.appstream import AppStreamService


NAME_RE = re.compile(r"^[A-Za-z0-9@_+][A-Za-z0-9@._+-]*$")


def check_name(name: str) -> str:
    if not NAME_RE.fullmatch(name) or name.startswith("-"):
        raise ValueError(f"Invalid package name: {name!r}")
    return name


@dataclass
class Package:
    name: str
    version: str = ""
    description: str = ""
    source: str = "Official"
    installed: bool = False
    explicit: bool | None = None
    application_name: str = ""
    kind: str = "Package"
    developer: str = ""
    icon: str = ""
    categories: list[str] | None = None


def run(args: list[str], ok: tuple[int, ...] = (0,), timeout: int = 90) -> str:
    env = os.environ | {"LC_ALL": "C.UTF-8"}
    process = subprocess.run(
        args,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        shell=False)
    if process.returncode not in ok:
        raise RuntimeError(
            process.stderr.strip() or f"{args[0]} exited {process.returncode}")
    return process.stdout


def parse_info(text: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    current: dict[str, str] = {}
    key: str | None = None
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(current)
            current = {}
            key = None
        elif line[0] != " " and " :" in line:
            key, value = line.split(" :", 1)
            key = key.strip()
            current[key] = value.strip()
        elif key:
            current[key] += "  " + line.strip()
    if current:
        blocks.append(current)
    return blocks


def parse_search(text: str) -> list[Package]:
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
                name,
                version,
                source="AUR" if repo == "aur" else "Official",
                installed="[installed" in rest.lower()
                or "(installed" in rest.lower()))
    return found


class PackageService:
    def __init__(self, aur_enabled: bool = True):
        self.pacman = shutil.which("pacman")
        self.yay = shutil.which("yay")
        self.aur_enabled = aur_enabled
        self.appstream = AppStreamService()
        self.pool = ThreadPoolExecutor(max_workers=4)

    def search(self, query: str, source: str = "All"):
        query = query.strip()
        terms = [
            re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", term)
            for term in query.split()]
        results: list[Package] = []
        warning = ""
        if source != "AUR" and self.pacman:
            results += parse_search(
                run(["pacman", "-Ss", "--", *terms], ok=(0, 1)))
        if source != "Official" and self.yay and self.aur_enabled:
            try:
                results += parse_search(
                    run(["yay", "-Ss", "--aur", "--", *terms], ok=(0, 1)))
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                warning = f"AUR search failed: {exc}"
        seen: set[tuple[str, str]] = set()
        unique: list[Package] = []
        for package in results:
            key = (package.source, package.name)
            if key not in seen:
                seen.add(key)
                unique.append(package)
        for package in unique:
            if package.source != "Official":
                continue
            metadata = self.appstream.for_package(package.name)
            if metadata:
                package.application_name = metadata.name
                package.kind = metadata.kind
                package.developer = metadata.developer
                package.icon = self.appstream.find_icon(metadata)
                package.categories = metadata.categories
                package.description = (
                    metadata.summary or metadata.description or
                    package.description)
        return unique[:400], warning

    def installed(self) -> list[Package]:
        if not self.pacman:
            return []
        foreign = set(run(["pacman", "-Qmq"], ok=(0, 1)).split())
        packages = [
            Package(
                block["Name"],
                block.get("Version", ""),
                block.get("Description", ""),
                "AUR" if block["Name"] in foreign else "Official",
                True,
                block.get("Install Reason", "").startswith("Explicitly"))
            for block in parse_info(run(["pacman", "-Qi"]))
        ]
        return packages

    def curated(self, names: list[str]) -> list[Package]:
        if not self.pacman:
            return []
        installed = set(run(["pacman", "-Qq"], ok=(0,)).split())
        blocks = parse_info(
            run(["pacman", "-Si", "--", *names], ok=(0, 1)))
        by_name = {block["Name"]: block for block in blocks}
        packages: list[Package] = []
        for name in names:
            block = by_name.get(name)
            if block:
                packages.append(Package(
                    name,
                    block.get("Version", ""),
                    block.get("Description", ""),
                    installed=name in installed))
        return packages

    def details(self, package: Package) -> dict[str, str]:
        name = check_name(package.name)
        local = parse_info(
            run(["pacman", "-Qi", "--", name], ok=(0, 1)))
        try:
            tool = "yay" if package.source == "AUR" else "pacman"
            remote = parse_info(
                run([tool, "-Si", "--", name], ok=(0, 1)))
        except (RuntimeError, subprocess.TimeoutExpired):
            remote = []
        info = (remote[0] if remote else {}) | {
            key: value
            for key, value in (local[0] if local else {}).items()
            if key in (
                "Installed Size", "Install Reason", "Required By",
                "Optional For", "Depends On", "Optional Deps")}
        if local:
            info["Installed Version"] = local[0].get("Version", "")
        return info

    def updates(self, force: bool = False):
        del force
        if shutil.which("checkupdates"):
            text = run(["checkupdates"], ok=(0, 2), timeout=180)
            note = ""
        else:
            text = run(["pacman", "-Qu"], ok=(0, 1))
            note = "Install pacman-contrib for fresh update checks."
        rows = []
        for line in text.splitlines():
            match = re.match(
                r"^(\S+)\s+(\S+)\s+->\s+(\S+)", line)
            if match:
                rows.append((
                    match.group(1),
                    match.group(2),
                    match.group(3),
                    "Official",
                    ""))
        return rows, note

    def orphan_packages(self) -> list[str]:
        return sorted(set(
            run(["pacman", "-Qtdq"], ok=(0, 1)).split()))

    def cache_info(self) -> dict:
        cache = Path("/var/cache/pacman/pkg")
        total = 0
        files: list[dict] = []
        if cache.is_dir():
            for path in cache.iterdir():
                if path.is_file():
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    total += size
                    files.append({"name": path.name, "size": size})
        return {"bytes": total, "files": files[-200:]}

    def pacman_log(self, lines: int = 300) -> str:
        log = Path("/var/log/pacman.log")
        try:
            return "\n".join(
                log.read_text(errors="replace").splitlines()[-lines:])
        except OSError:
            return "Pacman log is unavailable."

    def mirror_status(self) -> dict:
        mirrors: list[str] = []
        mirrorlist = Path("/etc/pacman.d/mirrorlist")
        try:
            for line in mirrorlist.read_text(errors="replace").splitlines():
                if line.strip().startswith("Server ="):
                    mirrors.append(line.split("=", 1)[1].strip())
        except OSError:
            pass
        return {
            "count": len(mirrors),
            "mirrors": mirrors[:30],
            "reflector": bool(shutil.which("reflector")),
            "path": str(mirrorlist),
        }

    def preview_transaction(
            self,
            action: str,
            name: str,
            extra_names: list[str] | None = None) -> dict:
        name = check_name(name)
        names = [name]
        names.extend(
            check_name(extra)
            for extra in (extra_names or []))
        if action == "install":
            flag = "-S"
        elif action == "remove":
            flag = "-R"
        else:
            raise ValueError("Unsupported transaction action.")
        text = run([
            "pacman",
            flag,
            "--print",
            "--print-format",
            "%n|%v|%l|%s",
            "--",
            *names], ok=(0, 1), timeout=180)
        install: list[str] = []
        download_bytes = 0
        for line in text.splitlines():
            fields = line.split("|")
            if not fields:
                continue
            try:
                package_name = check_name(fields[0].strip())
            except ValueError:
                continue
            install.append(package_name)
            if len(fields) > 3:
                match = re.match(r"^([0-9]+)", fields[3].strip())
                if match:
                    download_bytes += int(match.group(1))
        unique = list(dict.fromkeys(install))
        if action == "install":
            return {
                "install": unique,
                "upgrade": [],
                "remove": [],
                "download_bytes": download_bytes,
            }
        return {
            "install": [],
            "upgrade": [],
            "remove": unique,
            "download_bytes": download_bytes,
        }
