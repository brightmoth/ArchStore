"""Read AppStream metadata through appstreamcli."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


SEARCH_SYNONYMS = {
    "browser": ["firefox", "chromium", "librewolf"],
    "code editor": ["code", "vscodium", "zed", "neovim", "vim"],
    "screen recorder": ["obs-studio", "simple-screen-recorder"],
    "gaming": ["steam", "lutris", "wine", "gamemode"],
    "system monitor": ["btop", "htop", "glances"],
    "video editor": ["kdenlive", "shotcut", "olive"],
    "music player": ["amberol", "rhythmbox", "cantata"],
}

VERIFIED_ALTERNATIVES = {
    "firefox": ["chromium", "librewolf", "falkon"],
    "chromium": ["firefox", "librewolf", "falkon"],
    "gimp": ["krita", "pinta"],
    "obs-studio": ["simple-screen-recorder"],
    "code": ["vscodium", "zed", "neovim"],
    "kdenlive": ["shotcut", "olive"],
    "vlc": ["mpv", "kodi"],
}


@dataclass
class AppMetadata:
    identifier: str = ""
    name: str = ""
    package: str = ""
    summary: str = ""
    description: str = ""
    developer: str = ""
    homepage: str = ""
    license: str = ""
    icon: str = ""
    screenshot: str = ""
    categories: list[str] | None = None
    kind: str = "Package"

    def as_dict(self) -> dict:
        return {
            "Identifier": self.identifier,
            "Name": self.name,
            "Package": self.package,
            "Summary": self.summary,
            "Description": self.description,
            "Developer": self.developer,
            "Homepage": self.homepage,
            "License": self.license,
            "Icon": self.icon,
            "Screenshot": self.screenshot,
            "Categories": ", ".join(self.categories or []),
            "Kind": self.kind,
        }


def expand_search(query: str) -> list[str]:
    terms = [query.strip()]
    low = query.lower().strip()
    for phrase, names in SEARCH_SYNONYMS.items():
        if phrase in low:
            terms.extend(names)
    return list(dict.fromkeys(term for term in terms if term))


def parse_appstream_details(text: str) -> list[AppMetadata]:
    found: list[AppMetadata] = []
    for block in re.split(r"\n---+\n", text):
        if not block.strip():
            continue
        metadata = AppMetadata(categories=[], kind="Package")
        key: str | None = None
        lines: list[str] = []
        for line in block.splitlines():
            match = re.match(
                r"^(Identifier|Name|Summary|Package|Homepage|Icon|"
                r"Developer|Description|Default Screenshot URL|License|"
                r"Categories|Provided Items|Binaries|Media types)\s*:?\s*(.*)$",
                line)
            if match:
                if key == "Description":
                    metadata.description = "\n".join(
                        item.strip() for item in lines).strip()
                if key == "Categories":
                    metadata.categories = [
                        item.strip().lstrip("- ").strip()
                        for item in lines if item.strip()]
                key = match.group(1)
                value = match.group(2).strip()
                lines = []
                if key == "Identifier":
                    identifier = value.split()[0]
                    metadata.identifier = identifier
                    if "[desktop-application]" in value:
                        metadata.kind = "Application"
                    elif "[console-application]" in value:
                        metadata.kind = "CLI application"
                elif key == "Name":
                    metadata.name = value
                elif key == "Summary":
                    metadata.summary = value
                elif key == "Package":
                    metadata.package = value
                elif key == "Homepage":
                    metadata.homepage = value
                elif key == "Icon":
                    metadata.icon = value
                elif key == "Developer":
                    metadata.developer = value
                elif key == "Default Screenshot URL":
                    metadata.screenshot = value
                elif key == "License":
                    metadata.license = value
            elif key:
                lines.append(line)
        if key == "Description":
            metadata.description = "\n".join(
                item.strip() for item in lines).strip()
        if key == "Categories":
            metadata.categories = [
                item.strip().lstrip("- ").strip()
                for item in lines if item.strip()]
        if metadata.identifier or metadata.name:
            found.append(metadata)
    return found


class AppStreamService:
    def __init__(self):
        self.cli = shutil.which("appstreamcli")
        self._cache: dict[str, AppMetadata | None] = {}

    def search(self, query: str) -> list[AppMetadata]:
        if not self.cli:
            return []
        try:
            result = subprocess.run(
                [self.cli, "search", query, "--details"],
                capture_output=True,
                text=True,
                env=os.environ | {"LC_ALL": "C"},
                timeout=20,
                check=False)
        except (OSError, subprocess.TimeoutExpired):
            return []
        if result.returncode not in (0,):
            return []
        return parse_appstream_details(result.stdout)

    def for_package(self, package: str) -> AppMetadata | None:
        if package in self._cache:
            return self._cache[package]
        for metadata in self.search(package):
            if metadata.package == package:
                self._cache[package] = metadata
                return metadata
        self._cache[package] = None
        return None

    def find_icon(self, metadata: AppMetadata) -> str:
        if not metadata.icon:
            return ""
        roots = (
            Path("/usr/share/swcatalog/icons"),
            Path("/var/cache/app-info/icons"),
            Path("/var/lib/flatpak/appstream"),
        )
        for root in roots:
            if root.is_dir():
                matches = list(root.rglob(metadata.icon))
                if matches:
                    return str(matches[0])
        return ""
