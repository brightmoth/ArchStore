"""Translate package-manager and authentication failures into plain text."""

from __future__ import annotations


def package_operation_error(code: int, output: str = "") -> str:
    messages = {
        126: "Authentication was cancelled.",
        127: "Authentication or privilege authorization failed.",
    }
    if code in messages:
        return messages[code]

    text = output.lower()
    if "database is locked" in text or "could not get lock" in text:
        return "Pacman's database is locked. Close other package managers and try again."
    if "disk full" in text or "no space left" in text:
        return "The operation failed because the disk may be full."
    if "could not resolve host" in text or "failed to retrieve" in text:
        return "A package repository could not be reached. Check your network connection."
    if "conflicting dependencies" in text or "exists in filesystem" in text:
        return "A dependency or file conflict requires user review."
    if "could not find" in text or "target not found" in text:
        return "One or more requested packages were not found."
    if "invalid or corrupted" in text or "signature" in text:
        return "Package verification failed. The repository or package database may need attention."
    if code == 0:
        return "Package operation completed."
    return f"The package operation failed (exit code {code})."
