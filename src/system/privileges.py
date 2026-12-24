"""Start only allow-listed privileged ArchStore package operations."""

from __future__ import annotations

import shutil
from pathlib import Path


SYSTEM_HELPER = Path("/usr/lib/archstore/archstore-helper")
CRITICAL_PACKAGES = {
    "pacman", "base", "glibc", "systemd", "filesystem",
    "bash", "sudo", "polkit", "linux", "linux-lts",
    "linux-zen", "linux-hardened",
}


def helper_available() -> bool:
    return SYSTEM_HELPER.is_file()


def build_helper_command(action: str, names: list[str]) -> list[str] | None:
    if not shutil.which("pkexec"):
        return None
    if not helper_available():
        return None
    if action not in ("install", "remove", "upgrade", "clean-cache", "refresh"):
        return None
    if action == "upgrade" and names:
        return None
    if action == "remove":
        protected = sorted(set(names) & CRITICAL_PACKAGES)
        if protected:
            return None
    return ["pkexec", str(SYSTEM_HELPER), action, *names]
