#!/usr/bin/env python3
"""ArchStore QML application entry point."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
import logging.handlers
import re


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        message = re.sub(
            r"(authorization|password|token|secret)([=:]\s*)[^\s]+",
            r"\1\2[REDACTED]",
            message,
            flags=re.IGNORECASE)
        record.msg = message
        record.args = ()
        return True

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from archstore import CONFIG
from src.core.application import ArchStoreApplication


def main() -> int:
    if os.geteuid() == 0:
        print("Do not run ArchStore as root.", file=sys.stderr)
        return 1

    CONFIG.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=CONFIG / "archstore.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    for handler in logging.getLogger().handlers:
        handler.addFilter(RedactingFilter())

    app = QGuiApplication(sys.argv)
    app.setApplicationName("ArchStore")
    app.setOrganizationName("ArchStore")
    app.setApplicationDisplayName("ArchStore")

    icon_path = Path(__file__).resolve().parent / "assets" / "archstore.svg"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    backend = ArchStoreApplication(app)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("ArchStore", backend)
    engine.load(QUrl.fromLocalFile(str(
        Path(__file__).resolve().parent / "src" / "ui" / "main.qml")))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
