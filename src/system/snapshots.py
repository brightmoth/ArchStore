"""Read-only detection of supported snapshot tooling."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def snapshot_status() -> dict:
    root_filesystem = ""
    try:
        result = subprocess.run(
            ["findmnt", "-n", "-o", "FSTYPE", "/"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False)
        root_filesystem = result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass

    btrfs = root_filesystem == "btrfs" or shutil.which("btrfs") is not None
    snapper = shutil.which("snapper")
    timeshift = shutil.which("timeshift")

    snapper_configs: list[str] = []
    config_dir = Path("/etc/snapper/configs")
    if config_dir.is_dir():
        try:
            snapper_configs = sorted(
                path.name for path in config_dir.iterdir()
                if path.is_file())
        except OSError:
            pass

    command = ""
    tool = ""
    if snapper and "root" in snapper_configs:
        tool = "snapper"
        command = (
            "pkexec snapper -c root create "
            "--type pre --cleanup-algorithm number "
            '--description "Before ArchStore system upgrade"')
    elif snapper and snapper_configs:
        tool = "snapper"
        command = (
            "pkexec snapper -c " + snapper_configs[0] + " create "
            "--type pre --cleanup-algorithm number "
            '--description "Before ArchStore system upgrade"')
    elif timeshift:
        tool = "timeshift"
        command = (
            'pkexec timeshift --create --scripted '
            '--comments "Before ArchStore system upgrade"')

    return {
        "filesystem": root_filesystem or "Unknown",
        "btrfs": btrfs,
        "snapper": bool(snapper),
        "snapper_configs": snapper_configs,
        "timeshift": bool(timeshift),
        "tool": tool,
        "command": command,
    }
