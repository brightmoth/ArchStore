"""SQLite-backed storage for ArchStore."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from threading import RLock
from time import time


class ArchStoreDatabase:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.lock = RLock()
        self.connection = sqlite3.connect(str(path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    def _migrate(self) -> None:
        with self.connection:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS favourites (
                    name TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS operation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    completed_at REAL,
                    output TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS search_history (
                    query TEXT NOT NULL,
                    source TEXT NOT NULL,
                    searched_at REAL NOT NULL,
                    PRIMARY KEY (query, source)
                );

                CREATE TABLE IF NOT EXISTS recently_viewed (
                    name TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    viewed_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS metadata_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    cached_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS collections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS collection_packages (
                    collection_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    source TEXT NOT NULL,
                    PRIMARY KEY (collection_id, name),
                    FOREIGN KEY (collection_id) REFERENCES collections(id)
                        ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS package_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    source TEXT NOT NULL,
                    action TEXT NOT NULL,
                    version TEXT NOT NULL DEFAULT '',
                    recorded_at REAL NOT NULL
                );
                """
            )

    def toggle_favourite(self, name: str, source: str) -> bool:
        with self.lock, self.connection:
            row = self.connection.execute(
                "SELECT 1 FROM favourites WHERE name = ?", (name,)).fetchone()
            if row:
                self.connection.execute(
                    "DELETE FROM favourites WHERE name = ?", (name,))
                return False
            self.connection.execute(
                "INSERT INTO favourites(name, source, created_at) VALUES (?, ?, ?)",
                (name, source, time()))
            return True

    def add_favourite(self, name: str, source: str) -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO favourites(name, source, created_at)"
                " VALUES (?, ?, ?)"
                " ON CONFLICT(name) DO UPDATE SET source = excluded.source",
                (name, source, time()))

    def favourites(self) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT name, source, created_at FROM favourites "
                "ORDER BY created_at DESC").fetchall()
            return [dict(row) for row in rows]

    def create_collection(self, name: str, description: str = "") -> int:
        with self.lock, self.connection:
            cursor = self.connection.execute(
                "INSERT INTO collections(name, description, created_at)"
                " VALUES (?, ?, ?)",
                (name.strip(), description.strip(), time()))
            return int(cursor.lastrowid)

    def collections(self) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT c.id, c.name, c.description, c.created_at,"
                " COUNT(p.name) AS package_count"
                " FROM collections c"
                " LEFT JOIN collection_packages p ON p.collection_id = c.id"
                " GROUP BY c.id ORDER BY c.created_at DESC").fetchall()
            return [dict(row) for row in rows]

    def add_collection_package(
            self, collection_id: int, name: str, source: str) -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO collection_packages(collection_id, name, source)"
                " VALUES (?, ?, ?)"
                " ON CONFLICT(collection_id, name)"
                " DO UPDATE SET source = excluded.source",
                (collection_id, name, source))

    def collection_packages(self, collection_id: int) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT name, source FROM collection_packages"
                " WHERE collection_id = ? ORDER BY name",
                (collection_id,)).fetchall()
            return [dict(row) for row in rows]

    def delete_collection(self, collection_id: int) -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "DELETE FROM collections WHERE id = ?", (collection_id,))

    def clear_search_history(self) -> None:
        with self.lock, self.connection:
            self.connection.execute("DELETE FROM search_history")

    def export_profile(self, path: Path) -> None:
        profile = {
            "format": "archstore-profile",
            "version": 1,
            "favourites": self.favourites(),
            "collections": [],
        }
        for collection in self.collections():
            profile["collections"].append({
                "name": collection["name"],
                "description": collection["description"],
                "packages": self.collection_packages(collection["id"]),
            })
        path.write_text(json.dumps(profile, indent=2), encoding="utf-8")

    def import_profile(self, path: Path) -> int:
        profile = json.loads(path.read_text(encoding="utf-8"))
        if profile.get("format") != "archstore-profile":
            raise ValueError("Unsupported ArchStore profile format.")
        imported = 0
        for favourite in profile.get("favourites", []):
            name = str(favourite.get("name", "")).strip()
            source = str(favourite.get("source", "Official"))
            if name:
                self.add_favourite(name, source)
                imported += 1
        for collection in profile.get("collections", []):
            name = str(collection.get("name", "")).strip()
            if not name:
                continue
            try:
                collection_id = self.create_collection(
                    name, str(collection.get("description", "")))
            except sqlite3.IntegrityError:
                existing = next(
                    (item for item in self.collections()
                     if item["name"] == name), None)
                collection_id = existing["id"] if existing else None
            if collection_id is None:
                continue
            for package in collection.get("packages", []):
                package_name = str(package.get("name", "")).strip()
                if package_name:
                    self.add_collection_package(
                        collection_id,
                        package_name,
                        str(package.get("source", "Official")))
                    imported += 1
        return imported

    def record_search(self, query: str, source: str) -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO search_history(query, source, searched_at) "
                "VALUES (?, ?, ?) "
                "ON CONFLICT(query, source) DO UPDATE SET searched_at = excluded.searched_at",
                (query.strip(), source, time()))

    def recent_searches(self, limit: int = 10) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT query, source, searched_at FROM search_history "
                "ORDER BY searched_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def record_view(self, name: str, source: str) -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO recently_viewed(name, source, viewed_at) "
                "VALUES (?, ?, ?) "
                "ON CONFLICT(name) DO UPDATE SET "
                "source = excluded.source, viewed_at = excluded.viewed_at",
                (name, source, time()))

    def recent_views(self, limit: int = 12) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT name, source, viewed_at FROM recently_viewed "
                "ORDER BY viewed_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def start_operation(self, name: str, operation: str, source: str) -> int:
        with self.lock, self.connection:
            cursor = self.connection.execute(
                "INSERT INTO operation_history"
                "(name, operation, source, status, started_at) "
                "VALUES (?, ?, ?, 'Running', ?)",
                (name, operation, source, time()))
            return int(cursor.lastrowid)

    def finish_operation(
            self, operation_id: int, status: str, output: str = "", error: str = "") -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "UPDATE operation_history SET status = ?, completed_at = ?, "
                "output = ?, error = ? WHERE id = ?",
                (status, time(), output[-10000:], error[-4000:], operation_id))

    def operation_history(self, limit: int = 100) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT id, name, operation, source, status, started_at, "
                "completed_at, output, error FROM operation_history "
                "ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def record_package_history(
            self, name: str, source: str, action: str, version: str = "") -> None:
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO package_history"
                "(name, source, action, version, recorded_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (name, source, action, version, time()))

    def package_history(self, limit: int = 100) -> list[dict]:
        with self.lock:
            rows = self.connection.execute(
                "SELECT id, name, source, action, version, recorded_at"
                " FROM package_history ORDER BY recorded_at DESC LIMIT ?",
                (limit,)).fetchall()
            return [dict(row) for row in rows]

    def close(self) -> None:
        with self.lock:
            self.connection.close()
