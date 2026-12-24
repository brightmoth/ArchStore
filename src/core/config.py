"""Plain-Python configuration helpers shared by the GTK migration."""

from __future__ import annotations

import json
import os
from pathlib import Path


CONFIG = Path(os.environ.get(
    "XDG_CONFIG_HOME",
    Path.home() / ".config")) / "archstore"
DEFAULTS = {
    "theme": "system",
    "aur": True,
    "source": "All",
    "accent": "blue",
    "density": "comfortable",
}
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


def load_config() -> dict:
    try:
        return DEFAULTS | json.loads(
            (CONFIG / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return dict(DEFAULTS)


def save_config(config: dict) -> None:
    CONFIG.mkdir(parents=True, exist_ok=True)
    (CONFIG / "config.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8")
