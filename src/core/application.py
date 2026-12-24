"""PySide6 QObject bridge between ArchStore services and QML."""

from __future__ import annotations

import shutil
import re
import json
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import (
    QObject, QProcess, QProcessEnvironment, Property, Signal, Slot)
from PySide6.QtGui import QGuiApplication, QIcon, QClipboard
from PySide6.QtWidgets import QSystemTrayIcon

from archstore import (
    Backend,
    CONFIG,
    DEFAULTS,
    CATEGORIES,
    Package,
    check_name,
    load_config,
    parse_optional_dependencies,
    format_transaction_preview,
    parse_required_dependencies,
    package_provenance,
    save_config,
    redact_sensitive_text,
    aur_makepkg_args,
    aur_clone_url,
)
from src.database.database import ArchStoreDatabase
from src.system.errors import package_operation_error
from src.system.privileges import build_helper_command
from src.system.snapshots import snapshot_status
from src.metadata.appstream import VERIFIED_ALTERNATIVES


def package_map(package: Package) -> dict:
    return {
        "name": package.name,
        "version": package.version,
        "description": package.description,
        "source": package.source,
        "installed": package.installed,
        "explicit": package.explicit,
        "applicationName": package.application_name,
        "kind": package.kind,
        "developer": package.developer,
        "icon": package.icon,
        "categories": package.categories or [],
    }


class ArchStoreApplication(QObject):
    searchResults = Signal("QVariantList", str)
    installedResults = Signal("QVariantList")
    categoryResults = Signal("QVariantList")
    detailReady = Signal("QVariantMap")
    updatesReady = Signal("QVariantList", str)
    previewReady = Signal(str, str, str)
    operationStarted = Signal(str)
    operationFinished = Signal(str, int)
    operationOutput = Signal(str)
    errorRaised = Signal(str)
    favouritesReady = Signal("QVariantList")
    searchHistoryReady = Signal("QVariantList")
    recentViewsReady = Signal("QVariantList")
    operationHistoryReady = Signal("QVariantList")
    alternativesReady = Signal("QVariantList")
    maintenanceReady = Signal("QVariantMap")
    orphansReady = Signal("QVariantList")
    cacheReady = Signal("QVariantMap")
    pacmanLogReady = Signal(str)
    pkgbuildReady = Signal(str)
    collectionsReady = Signal("QVariantList")
    snapshotStatusReady = Signal("QVariantMap")
    mirrorStatusReady = Signal("QVariantMap")
    packageHistoryReady = Signal("QVariantList")

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.config = load_config()
        self.backend = Backend(self.config)
        self.process: QProcess | None = None
        self.pending_preview: tuple[str, str, list[str], str] | None = None
        self._pool = ThreadPoolExecutor(max_workers=4)
        self.database = ArchStoreDatabase(CONFIG / "archstore.db")
        self.operation_id: int | None = None
        self.operation_output = ""
        self.tray = QSystemTrayIcon(self.app)
        tray_icon = QIcon()
        icon_path = Path(__file__).resolve().parents[2] / "assets" / "archstore.svg"
        if icon_path.is_file():
            tray_icon = QIcon(str(icon_path))
        if not tray_icon.isNull():
            self.tray.setIcon(tray_icon)
        self._aur_tempdir: tempfile.TemporaryDirectory | None = None
        self._aur_build_dir: Path | None = None
        self._aur_package: str = ""
        self._aur_package_base: str = ""

    @Property(bool, constant=True)
    def pacmanAvailable(self) -> bool:
        return bool(self.backend.pacman)

    @Property(bool, constant=True)
    def yayAvailable(self) -> bool:
        return bool(self.backend.yay)

    @Property("QVariantMap", constant=True)
    def categories(self) -> dict:
        return CATEGORIES

    @Property("QVariantMap", constant=True)
    def initialConfig(self) -> dict:
        return dict(self.config)

    def submit(self, work, callback):
        def job():
            try:
                result = work()
            except Exception as exc:
                self.errorRaised.emit(str(exc))
            else:
                callback(result)
        self._pool.submit(job)

    @Slot(str, str, str)
    def search(self, query: str, source: str, kind: str = "All") -> None:
        query = query.strip()
        if len(query) < 2:
            self.searchResults.emit([], "")
            return
        self.database.record_search(query, source)
        self.searchHistoryReady.emit(self.database.recent_searches())

        def done(result):
            packages, warning = result
            if kind != "All":
                packages = [
                    p for p in packages
                    if (kind == "Applications" and p.kind == "Application")
                    or (kind == "CLI tools" and p.kind == "CLI application")
                    or (kind == "Packages" and p.kind == "Package")
                ]
            self.searchResults.emit([package_map(p) for p in packages], warning)

        self.submit(lambda: self.backend.search(query, source), done)

    @Slot()
    def loadInstalled(self) -> None:
        self.submit(
            self.backend.installed,
            lambda packages: self.installedResults.emit(
                [package_map(p) for p in packages]))

    @Slot()
    def loadMaintenance(self) -> None:
        self.submit(
            self.backend.system_overview,
            lambda overview: self.maintenanceReady.emit(overview))

    @Slot()
    def loadOrphans(self) -> None:
        self.submit(
            self.backend.orphan_packages,
            lambda names: self.orphansReady.emit([
                {"name": name} for name in names]))

    @Slot()
    def loadCacheInfo(self) -> None:
        self.submit(
            self.backend.cache_info,
            lambda info: self.cacheReady.emit({
                "bytes": info["bytes"],
                "files": info["files"],
            }))

    @Slot()
    def loadPacmanLog(self) -> None:
        self.submit(
            lambda: self.backend.pacman_log(300),
            lambda text: self.pacmanLogReady.emit(text))

    @Slot()
    def loadSnapshotStatus(self) -> None:
        self.submit(
            snapshot_status,
            lambda status: self.snapshotStatusReady.emit(status))

    @Slot()
    def loadMirrorStatus(self) -> None:
        self.submit(
            self.backend.mirror_status,
            lambda status: self.mirrorStatusReady.emit(status))

    @Slot()
    def refreshDatabases(self) -> None:
        helper_command = build_helper_command("refresh", [])
        if helper_command is None:
            self.errorRaised.emit("The ArchStore privileged helper is unavailable.")
            return
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        self.operation_id = self.database.start_operation(
            "Pacman databases", "Database refresh", "Official")
        self.operation_output = ""
        self.operationStarted.emit("Refreshing Pacman databases...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(errors="replace").rstrip()))
        proc.finished.connect(self._operationFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._operationFinished(-1))
        proc.start(helper_command[0], helper_command[1:])

    @Slot(str, str)
    def loadPkgbuild(self, package: str, package_base: str) -> None:
        try:
            package = check_name(package)
            package_base = check_name(package_base) if package_base else package
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        self.submit(
            lambda: self.backend.aur_pkgbuild(package, package_base),
            lambda text: self.pkgbuildReady.emit(text))

    @Slot()
    def cleanPackageCache(self) -> None:
        helper_command = build_helper_command("clean-cache", [])
        if helper_command is None:
            self.errorRaised.emit(
                "The ArchStore privileged helper is unavailable.")
            return
        proc = self.process
        if proc is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        self.operation_id = self.database.start_operation(
            "Pacman cache", "Cache cleanup", "System")
        self.operation_output = ""
        self.operationStarted.emit("Cleaning old Pacman cache versions...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(errors="replace").rstrip()))
        proc.finished.connect(self._operationFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._operationFinished(-1))
        proc.start(helper_command[0], helper_command[1:])

    @Slot("QVariantList")
    def previewOrphanRemoval(self, names) -> None:
        checked: list[str] = []
        for name in names:
            try:
                checked.append(check_name(str(name)))
            except ValueError:
                continue
        if not checked:
            self.errorRaised.emit("No orphan packages were selected.")
            return

        def preview():
            data = self.backend.preview_transaction("remove", checked[0], checked[1:])
            return (
                f"Packages to remove: {', '.join(data['remove'])}\n"
                "Only packages selected for orphan cleanup will be removed.")

        def done(changes):
            self.pending_preview = ("remove", checked[0], checked, "Official")
            self.previewReady.emit("remove", ", ".join(checked), changes)

        self.submit(preview, done)

    @Slot()
    def loadDiscover(self) -> None:
        names = list(dict.fromkeys(
            name for category_names in CATEGORIES.values()
            for name in category_names))
        self.submit(
            lambda: self.backend.curated(names),
            lambda packages: self.searchResults.emit(
                [package_map(p) for p in packages], ""))

    @Slot(str)
    def loadCategory(self, category: str) -> None:
        names = CATEGORIES.get(category)
        if names is None:
            self.categoryResults.emit([])
            return
        self.submit(
            lambda: self.backend.curated(names),
            lambda packages: self.categoryResults.emit(
                [package_map(p) for p in packages]))

    @Slot(str, str)
    def loadDetails(self, source: str, name: str) -> None:
        try:
            package = Package(check_name(name), source=source)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        self.database.record_view(name, source)
        self.recentViewsReady.emit(self.database.recent_views())

        def done(info):
            recommended = parse_optional_dependencies(info.get("Optional Deps", ""))
            required = parse_required_dependencies(info.get("Depends On", ""))
            data = dict(info)
            data["Recommended"] = recommended
            data["Required Dependencies"] = required
            data["Reverse Dependencies"] = [
                item.strip()
                for item in re.split(r"\s+", info.get("Required By", ""))
                if item.strip()
            ]
            data["Optional Reverse Dependencies"] = [
                item.strip()
                for item in re.split(r"\s+", info.get("Optional For", ""))
                if item.strip()
            ]
            data["Name"] = name
            data["Source"] = source
            data["installed"] = "Installed Version" in data
            data["Provenance"] = package_provenance(
                name, source, data, data["installed"])
            data["Application Name"] = (
                info.get("Application Name", data["Name"]))
            data["Developer"] = (
                info.get("Developer", "Unavailable"))
            data["AppStream Description"] = (
                info.get("AppStream Description", info.get("Description", "")))
            data["Icon"] = info.get("Icon", "")
            if source == "AUR":
                self._aur_package_base = (
                    info.get("AUR Package Base")
                    or info.get("Package Base")
                    or name)
            self.detailReady.emit(data)

        self.submit(lambda: self.backend.details(package), done)

    @Slot(str)
    def loadAlternatives(self, name: str) -> None:
        try:
            name = check_name(name)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        alternatives: list[dict] = []
        for candidate in VERIFIED_ALTERNATIVES.get(name, []):
            try:
                candidate = check_name(candidate)
            except ValueError:
                continue
            try:
                data = self.backend.preview_transaction("install", candidate)
                packages = data["install"] or [candidate]
                for package_name in packages:
                    alternatives.append({
                        "name": package_name,
                        "source": "Official",
                        "installed": False,
                        "description": "Verified alternative package",
                        "applicationName": package_name,
                        "kind": "Application",
                        "icon": "",
                        "categories": [],
                    })
            except Exception:
                continue
        self.alternativesReady.emit(alternatives)

    @Slot(bool)
    def loadUpdates(self, force: bool = False) -> None:
        self.submit(
            lambda: self.backend.updates(force=force),
            lambda result: self.updatesReady.emit(
                [{"name": row[0], "installed": row[1],
                  "available": row[2], "source": row[3],
                  "size": row[4]} for row in result[0]],
                result[1]))

    @Slot(str, str, "QVariantList")
    def previewInstall(self, name: str, source: str, extra_names) -> None:
        try:
            name = check_name(name)
            names = [check_name(str(extra)) for extra in extra_names]
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        if source == "AUR":
            names = list(dict.fromkeys([name, *names]))
            self.previewReady.emit(
                "install", name,
                "\n".join(names))
            self.pending_preview = ("install", name, names, "AUR")
            return

        def done(changes):
            self.pending_preview = ("install", name, names, "Official")
            self.previewReady.emit("install", name, changes)

        def preview():
            preview = self.backend.preview_transaction("install", name, names)
            requested = names[1:] if len(names) > 1 else []
            text = format_transaction_preview(preview, requested)
            text += "\n\nReview all dependency and conflict changes in the confirmation."
            return text

        self.submit(preview, done)

    @Slot(str, str)
    def previewRemove(self, name: str, source: str) -> None:
        if source == "AUR":
            self.errorRaised.emit("AUR removal must be performed in a terminal.")
            return
        try:
            name = check_name(name)
            def preview_remove():
                preview = self.backend.preview_transaction("remove", name)
                packages = preview["remove"]
                return (
                    f"Packages to remove: {', '.join(packages) if packages else name}\n"
                    "Other explicitly required packages will not be removed automatically."
                )
            self.submit(
                preview_remove,
                lambda changes: (
                    setattr(self, "pending_preview", ("remove", name, [], source)),
                    self.previewReady.emit("remove", name, changes)))
        except ValueError as exc:
            self.errorRaised.emit(str(exc))

    @Slot(str)
    def prepareAURBuild(self, name: str) -> None:
        try:
            name = check_name(name)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        if not shutil.which("git"):
            self.errorRaised.emit("git is not installed; cannot clone the AUR package.")
            return
        if not shutil.which("makepkg"):
            self.errorRaised.emit("base-devel is not installed; makepkg is unavailable.")
            return
        package_base = self._aur_package_base or name
        try:
            package_base = check_name(package_base)
        except ValueError:
            package_base = name
        self._aur_package = name
        self._aur_package_base = package_base
        self._aur_tempdir = tempfile.TemporaryDirectory(
            prefix="archstore-aur-")
        self._aur_build_dir = Path(self._aur_tempdir.name) / package_base
        self.operation_output = ""
        self.operation_id = self.database.start_operation(
            name, "AUR install", "AUR")
        self.operationStarted.emit(f"Preparing {name} from the AUR...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(
                    errors="replace").rstrip()))
        proc.finished.connect(self._aurCloneFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._aurCloneFinished(-1))
        proc.start(
            "git",
            ["clone", "--depth", "1",
             aur_clone_url(package_base),
             str(self._aur_build_dir)])

    def _aurCloneFinished(self, code: int, *_):
        if self.process is None:
            return
        proc = self.process
        self.process = None
        if code != 0:
            self._finishAURBuild(code)
            return
        pkgbuild = self._aur_build_dir / "PKGBUILD"
        if not pkgbuild.is_file():
            self._finishAURBuild(-1)
            self.errorRaised.emit("The cloned AUR source did not contain a PKGBUILD.")
            return
        text = pkgbuild.read_text(encoding="utf-8", errors="replace")
        self.pkgbuildReady.emit(text)

    @Slot()
    def cancelAURBuild(self) -> None:
        if self._aur_tempdir is not None:
            self._aur_tempdir.cleanup()
            self._aur_tempdir = None
        self._aur_build_dir = None
        if self.operation_id is not None:
            self.database.finish_operation(
                self.operation_id,
                "Cancelled",
                self.operation_output,
                "Cancelled by user during PKGBUILD review")
            self.operation_id = None
        self.operationHistoryReady.emit(self.database.operation_history())

    @Slot()
    def confirmAURBuild(self) -> None:
        if self._aur_build_dir is None or not self._aur_build_dir.is_dir():
            self.errorRaised.emit("No reviewed AUR build is ready.")
            return
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        pkgbuild = self._aur_build_dir / "PKGBUILD"
        if not pkgbuild.is_file():
            self.errorRaised.emit("The PKGBUILD is missing.")
            return
        if Path("/var/lib/pacman/db.lck").exists():
            self.errorRaised.emit(
                "The pacman database is locked. Close other package managers and try again.")
            return
        self.operation_output = ""
        self.operationStarted.emit(
            f"Building {self._aur_package} in ArchStore...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(
                    errors="replace").rstrip()))
        proc.finished.connect(self._aurBuildFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._aurBuildFinished(-1))
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("PACMAN_AUTH", "pkexec")
        proc.setProcessEnvironment(environment)
        proc.setWorkingDirectory(str(self._aur_build_dir))
        proc.start(
            "makepkg",
            aur_makepkg_args())

    def _aurBuildFinished(self, code: int, *_):
        self._finishAURBuild(code)

    def _finishAURBuild(self, code: int) -> None:
        if self.process is not None:
            self.process = None
        status = "Completed" if code == 0 else "Failed"
        error = package_operation_error(code, self.operation_output)
        if self.operation_id is not None:
            if code == 0:
                self.database.record_package_history(
                    self._aur_package,
                    "AUR",
                    "AUR install")
            self.database.finish_operation(
                self.operation_id,
                status,
                self.operation_output,
                "" if code == 0 else error)
            self.operation_id = None
        self.operationFinished.emit(error, code)
        self.operationHistoryReady.emit(self.database.operation_history())
        self.packageHistoryReady.emit(self.database.package_history())
        if self._aur_tempdir is not None:
            self._aur_tempdir.cleanup()
            self._aur_tempdir = None
        self._aur_build_dir = None
        self._aur_package = ""
        self._aur_package_base = ""
        self.backend.invalidate_caches()
        self.loadInstalled()

    @Slot()
    def confirmPreview(self) -> None:
        if self.pending_preview is None:
            return
        action, name, extra_names, source = self.pending_preview
        self.pending_preview = None
        if source == "AUR":
            names = list(dict.fromkeys(extra_names))
            if name not in names:
                names.insert(0, name)
            if action == "install":
                self.prepareAURBuild(name)
            else:
                helper_command = build_helper_command("remove", [name])
                if helper_command is None:
                    self.errorRaised.emit(
                        "The ArchStore privileged helper is unavailable.")
                    return
                self.operation_id = self.database.start_operation(
                    name, "Removal", "AUR")
                self.operation_output = ""
                self.operationStarted.emit(f"Removing {name}...")
                proc = self.process = QProcess(self)
                proc.setProcessChannelMode(
                    QProcess.ProcessChannelMode.MergedChannels)
                proc.readyReadStandardOutput.connect(
                    lambda: self._append_operation_output(
                        bytes(proc.readAllStandardOutput()).decode(
                            errors="replace").rstrip()))
                proc.finished.connect(self._operationFinished)
                proc.start(helper_command[0], helper_command[1:])
            return
        if action == "install" and extra_names:
            names = list(dict.fromkeys(extra_names))
            if name not in names:
                names.insert(0, name)
        else:
            names = list(dict.fromkeys(extra_names or [name]))

        source = "Official"
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        if Path("/var/lib/pacman/db.lck").exists():
            self.errorRaised.emit(
                "The pacman database is locked. Close other package managers and try again.")
            return

        helper_command = build_helper_command(
            "install" if action == "install" else "remove",
            names)
        if helper_command is None:
            self.errorRaised.emit(
                "The ArchStore privileged helper is not installed or is unavailable.")
            return
        status = f"Installing {name}..." if action == "install" else f"Removing {name}..."

        self.operation_id = self.database.start_operation(
            name, "Install" if action == "install" else "Removal", source)
        self.operation_output = ""
        self.operationStarted.emit(status)
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(errors="replace").rstrip()))
        proc.finished.connect(self._operationFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._operationFinished(-1))
        proc.start(helper_command[0], helper_command[1:])

    def _operationFinished(self, code: int, *_):
        if self.process is None:
            return
        self.process = None
        status = "Completed" if code == 0 else "Failed"
        error = package_operation_error(code, self.operation_output)
        if self.operation_id is not None:
            row = self.database.operation_history(100)
            matching = next(
                (item for item in row if item["id"] == self.operation_id),
                None)
            if matching and code == 0:
                action = (
                    "Updated" if matching["operation"] == "System upgrade"
                    else matching["operation"])
                self.database.record_package_history(
                    matching["name"],
                    matching["source"],
                    action)
            self.database.finish_operation(
                self.operation_id,
                status,
                self.operation_output,
                "" if code == 0 else error)
            self.operation_id = None
        self.operationFinished.emit(error, code)
        self.operationHistoryReady.emit(self.database.operation_history())
        self.packageHistoryReady.emit(self.database.package_history())
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
            self.tray.showMessage(
                "ArchStore",
                error,
                QSystemTrayIcon.MessageIcon.Information,
                5000)
        self.backend.invalidate_caches()
        self.loadInstalled()

    def _append_operation_output(self, output: str) -> None:
        if not output:
            return
        output = redact_sensitive_text(output)
        self.operation_output += output + "\n"
        self.operationOutput.emit(output)

    def startTerminal(self, args: list[str]) -> None:
        terminal = None
        flags = []
        for candidate, candidate_flags in (
                ("konsole", ["-e"]),
                ("alacritty", ["-e"]),
                ("kitty", ["-e"]),
                ("foot", ["-e"]),
                ("gnome-terminal", ["--"]),
                ("xterm", ["-e"])):
            terminal = shutil.which(candidate)
            if terminal:
                flags = candidate_flags
                break
        if terminal is None:
            self.errorRaised.emit(
                "No terminal found. Run manually: " + " ".join(args))
            return
        QProcess.startDetached(terminal, [*flags, *args])

    @Slot(str)
    def openTerminal(self, command: str) -> None:
        try:
            name = check_name(command)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        terminal = None
        flags = []
        for candidate, candidate_flags in (
                ("konsole", ["-e"]),
                ("alacritty", ["-e"]),
                ("kitty", ["-e"]),
                ("foot", ["-e"]),
                ("gnome-terminal", ["--"]),
                ("xterm", ["-e"])):
            terminal = shutil.which(candidate)
            if terminal:
                flags = candidate_flags
                break
        if terminal is None:
            self.errorRaised.emit(
                "No terminal found. Run 'yay -S -- " + name + "' manually.")
            return
        QProcess.startDetached(terminal, [*flags, "yay", "-S", "--", name])

    @Slot(str, str)
    def runAURCommand(self, name: str, action: str) -> None:
        try:
            name = check_name(name)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        if action not in ("install", "remove", "update"):
            return
        if not self.backend.yay:
            self.errorRaised.emit("Yay is not installed.")
            return
        if action == "install":
            self.prepareAURBuild(name)
            return
        if action == "update":
            if self.process is not None:
                self.errorRaised.emit("Another package operation is running.")
                return
            self.operation_id = self.database.start_operation(
                "AUR packages", "AUR update", "AUR")
            self.operation_output = ""
            self.operationStarted.emit("Updating AUR packages...")
            proc = self.process = QProcess(self)
            proc.setProcessChannelMode(
                QProcess.ProcessChannelMode.MergedChannels)
            proc.readyReadStandardOutput.connect(
                lambda: self._append_operation_output(
                    bytes(proc.readAllStandardOutput()).decode(
                        errors="replace").rstrip()))
            proc.finished.connect(self._operationFinished)
            proc.errorOccurred.connect(
                lambda _error: self.process is not None
                and self._operationFinished(-1))
            proc.start("yay", ["-Syu"])
            return
        args = ["yay", "-R", "--", name]
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        self.operation_id = self.database.start_operation(
            name, "Removal", "AUR")
        self.operation_output = ""
        self.operationStarted.emit(f"Removing {name}...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(
                    errors="replace").rstrip()))
        proc.finished.connect(self._operationFinished)
        proc.start("yay", args[1:])

    @Slot()
    def performSystemUpgrade(self) -> None:
        if self.process is not None:
            self.errorRaised.emit("Another package operation is running.")
            return
        if Path("/var/lib/pacman/db.lck").exists():
            self.errorRaised.emit(
                "The pacman database is locked. Close other package managers and try again.")
            return
        helper_command = build_helper_command("upgrade", [])
        if helper_command is None:
            self.errorRaised.emit(
                "The ArchStore privileged helper is not installed or is unavailable.")
            return
        self.operation_id = self.database.start_operation(
            "Full system", "System upgrade", "Official")
        self.operation_output = ""
        self.operationStarted.emit("Upgrading the system...")
        proc = self.process = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(
            lambda: self._append_operation_output(
                bytes(proc.readAllStandardOutput()).decode(errors="replace").rstrip()))
        proc.finished.connect(self._operationFinished)
        proc.errorOccurred.connect(
            lambda _error: self.process is not None
            and self._operationFinished(-1))
        proc.start(helper_command[0], helper_command[1:])

    @Slot(str, object)
    def setConfig(self, key: str, value) -> None:
        if key not in DEFAULTS:
            return
        self.config[key] = value
        try:
            save_config(self.config)
        except OSError as exc:
            self.errorRaised.emit(f"Could not save settings: {exc}")

    @Slot(str, str)
    def toggleFavourite(self, name: str, source: str) -> None:
        try:
            name = check_name(name)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        is_favourite = self.database.toggle_favourite(name, source)
        self.favouritesReady.emit(self.database.favourites())

    @Slot()
    def loadFavourites(self) -> None:
        self.favouritesReady.emit(self.database.favourites())

    @Slot()
    def loadOperationHistory(self) -> None:
        self.operationHistoryReady.emit(self.database.operation_history())

    @Slot()
    def loadPackageHistory(self) -> None:
        self.packageHistoryReady.emit(self.database.package_history())

    @Slot()
    def loadSearchHistory(self) -> None:
        self.searchHistoryReady.emit(self.database.recent_searches())

    @Slot()
    def loadRecentViews(self) -> None:
        self.recentViewsReady.emit(self.database.recent_views())

    @Slot(str, result=bool)
    def isFavourite(self, name: str) -> bool:
        return any(item["name"] == name for item in self.database.favourites())

    @Slot(str, str)
    def createCollection(self, name: str, description: str) -> None:
        name = name.strip()
        if not name:
            self.errorRaised.emit("Enter a collection name.")
            return
        try:
            self.database.create_collection(name, description)
        except Exception as exc:
            self.errorRaised.emit(str(exc))
            return
        self.collectionsReady.emit(self.database.collections())

    @Slot()
    def loadCollections(self) -> None:
        self.collectionsReady.emit(self.database.collections())

    @Slot(int)
    def deleteCollection(self, collection_id: int) -> None:
        self.database.delete_collection(collection_id)
        self.collectionsReady.emit(self.database.collections())

    @Slot(int, str, str)
    def addToCollection(
            self, collection_id: int, name: str, source: str) -> None:
        try:
            name = check_name(name)
        except ValueError as exc:
            self.errorRaised.emit(str(exc))
            return
        self.database.add_collection_package(collection_id, name, source)
        self.collectionsReady.emit(self.database.collections())

    @Slot(str)
    def exportProfile(self, path: str) -> None:
        if not path:
            return
        if path.startswith("file://"):
            from urllib.parse import urlparse, unquote
            destination = Path(unquote(urlparse(path).path))
        else:
            destination = Path(path)
        try:
            self.database.export_profile(destination)
        except OSError as exc:
            self.errorRaised.emit(f"Could not export profile: {exc}")

    @Slot(str)
    def importProfile(self, path: str) -> None:
        if not path:
            return
        source = Path(path)
        try:
            imported = self.database.import_profile(source)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self.errorRaised.emit(f"Could not import profile: {exc}")
            return
        self.loadFavourites()
        self.loadCollections()
        self.errorRaised.emit(f"Imported {imported} profile entries.")

    @Slot()
    def clearSearchHistory(self) -> None:
        self.database.clear_search_history()
        self.searchHistoryReady.emit([])

    @Slot(str)
    def copyText(self, text: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
