#!/usr/bin/env python3
"""Headless QML component and application bridge smoke test."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from src.core.application import ArchStoreApplication


def main() -> int:
    app = QGuiApplication(sys.argv)
    backend = ArchStoreApplication(app)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("ArchStore", backend)
    engine.load(QUrl.fromLocalFile(
        str(__import__("pathlib").Path(__file__).resolve().parent
            / "src" / "ui" / "main.qml")))
    if not engine.rootObjects():
        return 1
    qml = (__import__("pathlib").Path(__file__).resolve().parent
           / "src" / "ui" / "main.qml").read_text(encoding="utf-8")
    if "Accessible.name" not in qml:
        return 2
    backend.database.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
