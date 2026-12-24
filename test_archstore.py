import unittest
import tempfile
from pathlib import Path
import json

from unittest.mock import patch

from archstore import (
    Backend,
    Package,
    check_name,
    parse_info,
    parse_optional_dependencies,
    parse_package_preview,
    parse_required_dependencies,
    parse_aur_rpc,
    format_transaction_preview,
    package_provenance,
    aur_makepkg_args,
    aur_clone_url,
    redact_sensitive_text,
    parse_search,
    parse_updates,
)
from src.database.database import ArchStoreDatabase
from src.system.errors import package_operation_error
from src.system.privileges import build_helper_command
from src.metadata.appstream import (
    parse_appstream_details,
    expand_search,
    VERIFIED_ALTERNATIVES,
)
from src.system.snapshots import snapshot_status


class ParserTests(unittest.TestCase):
    def test_redacts_sensitive_log_values(self):
        text = "password=secret authorization: hidden https://user:pass@example.com/repo"
        redacted = redact_sensitive_text(text)
        self.assertIn("[REDACTED]", redacted)
        self.assertNotIn("secret", redacted)
        self.assertNotIn("hidden", redacted)

    def test_parse_search_official_and_installed(self):
        text = (
            "extra/bash 5.3-1 [installed]\n"
            "    GNU Bourne Again shell\n"
            "aur/yay 12.5-1\n"
            "    Yet another Yogurt - An AUR Helper written in Go\n"
        )
        packages = parse_search(text)

        self.assertEqual(len(packages), 2)
        self.assertEqual(packages[0].name, "bash")
        self.assertTrue(packages[0].installed)
        self.assertEqual(packages[0].source, "Official")
        self.assertEqual(packages[1].source, "AUR")
        self.assertIn("AUR Helper", packages[1].description)

    def test_parse_info_handles_wrapped_values(self):
        text = (
            "Name : demo\n"
            "Description : A package\n"
            "               with a wrapped description\n"
            "URL : https://example.com\n"
        )
        info = parse_info(text)[0]

        self.assertEqual(info["Name"], "demo")
        self.assertIn("wrapped description", info["Description"])
        self.assertEqual(info["URL"], "https://example.com")

    def test_parse_updates(self):
        text = "firefox 146.0-1 -> 147.0-1\nlibrewolf 1.2-1 -> 1.3-1"
        rows = parse_updates(text, "Official")

        self.assertEqual(
            rows,
            [
                ("firefox", "146.0-1", "147.0-1", "Official", ""),
                ("librewolf", "1.2-1", "1.3-1", "Official", ""),
            ],
        )

    def test_package_name_validation(self):
        self.assertEqual(check_name("python-pyside6"), "python-pyside6")
        with self.assertRaises(ValueError):
            check_name("package;rm")

    def test_in_app_aur_build_commands_are_validated(self):
        args = aur_makepkg_args()
        self.assertIn("--syncdeps", args)
        self.assertIn("--install", args)
        self.assertNotIn("--noconfirm", args)
        self.assertEqual(
            aur_clone_url("yay"),
            "https://aur.archlinux.org/yay.git")

    def test_parse_optional_dependencies(self):
        value = (
            "python-gobject: Python bindings\n"
            "  ffmpeg: Audio/video support  gtk3>=3.24: GTK integration"
        )
        self.assertEqual(
            parse_optional_dependencies(value),
            ["python-gobject", "ffmpeg", "gtk3"],
        )

    def test_parse_required_dependencies(self):
        value = "glibc>=2.40  gtk3  bash"
        self.assertEqual(
            parse_required_dependencies(value),
            ["glibc", "gtk3", "bash"],
        )

    def test_package_provenance_is_separated_by_stage(self):
        provenance = package_provenance(
            "firefox",
            "Official",
            {
                "Developer": "Mozilla",
                "Packager": "Arch Packager",
                "Repository": "extra",
                "Installed Version": "147.0-1",
            },
            installed=True)
        stages = [item["stage"] for item in provenance]
        self.assertIn("Upstream project", stages)
        self.assertIn("Arch package maintainer", stages)
        self.assertIn("Distribution channel", stages)
        self.assertIn("Your system", stages)

    def test_parse_aur_rpc(self):
        text = (
            '{"results":[{"Name":"yay","Version":"12.5.0-1",'
            '"Maintainer":"juliendehos","NumVotes":1234,'
            '"PackageBase":"yay","Depends":["git"]}]}'
        )
        aur = parse_aur_rpc(text)
        self.assertEqual(aur["Name"], "yay")
        self.assertEqual(aur["Maintainer"], "juliendehos")

    def test_parse_package_preview(self):
        preview = parse_package_preview(
            "firefox|147.0|extra/firefox|12.5 MiB\n"
            "libfoo|2.0|extra/libfoo|3 MiB")
        self.assertEqual(preview["install"], ["firefox", "libfoo"])
        self.assertGreater(preview["download_bytes"], 0)

    def test_dependency_preview_lists_all_sections(self):
        preview = {
            "install": ["mailcap", "firefox"],
            "upgrade": ["glibc"],
            "remove": [],
            "download_bytes": 50 * 1024 * 1024,
        }
        text = format_transaction_preview(preview, ["firefox-i18n"])
        self.assertIn("Requested dependencies:", text)
        self.assertIn("- firefox-i18n", text)
        self.assertIn("- mailcap", text)
        self.assertIn("- firefox", text)
        self.assertIn("Packages to upgrade:", text)

    def test_appstream_details_parser(self):
        text = (
            "Identifier: org.mozilla.firefox [desktop-application]\n"
            "Name: Firefox\n"
            "Summary: Fast and private browser\n"
            "Package: firefox\n"
            "Homepage: https://www.mozilla.org/firefox/\n"
            "Icon: firefox_firefox.jxl\n"
            "Developer: Mozilla\n"
            "License: MPL-2.0\n"
            "Categories:\n"
            "  - Network\n"
            "  - WebBrowser\n"
        )
        metadata = parse_appstream_details(text)
        self.assertEqual(len(metadata), 1)
        self.assertEqual(metadata[0].name, "Firefox")
        self.assertEqual(metadata[0].package, "firefox")
        self.assertEqual(metadata[0].kind, "Application")
        self.assertIn("WebBrowser", metadata[0].categories)
        self.assertNotIn("Media types:", metadata[0].categories)

    def test_appstream_search_synonyms(self):
        expanded = expand_search("code editor")
        self.assertIn("code", expanded)
        self.assertIn("neovim", expanded)

    def test_verified_alternatives_are_named_packages(self):
        alternatives = VERIFIED_ALTERNATIVES["firefox"]
        self.assertIn("chromium", alternatives)
        self.assertIn("librewolf", alternatives)

    @patch("src.system.snapshots.subprocess.run")
    @patch("src.system.snapshots.shutil.which", return_value=None)
    def test_snapshot_status_is_read_only(self, _which, run):
        run.return_value.returncode = 0
        run.return_value.stdout = "btrfs\n"
        status = snapshot_status()
        self.assertEqual(status["filesystem"], "btrfs")
        self.assertTrue(status["btrfs"])
        self.assertEqual(status["command"], "")

    @patch("archstore.run", return_value="bash\nfirefox\n")
    def test_reconcile_installed_status(self, _run):
        backend = Backend({"theme": "system", "aur": True, "source": "All"})
        packages = [
            Package("bash", source="Official"),
            Package("vlc", source="Official"),
        ]

        backend.reconcile_installed(packages)

        self.assertTrue(packages[0].installed)
        self.assertFalse(packages[1].installed)

    @patch("archstore.monotonic")
    @patch("archstore.run", return_value="bash\nfirefox\n")
    def test_installed_names_are_cached_until_ttl(self, run, clock):
        clock.side_effect = [100.0, 130.0, 161.0, 162.0]
        backend = Backend({"theme": "system", "aur": True, "source": "All"})

        first = backend.installed_names()
        second = backend.installed_names()
        third = backend.installed_names()

        self.assertEqual(first, {"bash", "firefox"})
        self.assertEqual(second, first)
        self.assertEqual(third, first)
        self.assertEqual(run.call_count, 2)

    def test_database_favourites_and_operation_history(self):
        with tempfile.TemporaryDirectory() as directory:
            database = ArchStoreDatabase(Path(directory) / "archstore.db")
            self.assertTrue(database.toggle_favourite("firefox", "Official"))
            self.assertEqual(database.favourites()[0]["name"], "firefox")
            self.assertFalse(database.toggle_favourite("firefox", "Official"))
            operation_id = database.start_operation(
                "firefox", "Install", "Official")
            database.finish_operation(operation_id, "Completed", "done")
            history = database.operation_history()
            self.assertEqual(history[0]["status"], "Completed")
            database.close()

    def test_database_collections_and_profile_export(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            database = ArchStoreDatabase(base / "archstore.db")
            collection_id = database.create_collection(
                "Developer workstation", "Essential tools")
            database.add_collection_package(
                collection_id, "git", "Official")
            collections = database.collections()
            self.assertEqual(collections[0]["package_count"], 1)
            profile = base / "profile.json"
            database.export_profile(profile)
            self.assertTrue(profile.is_file())
            database.close()

    def test_database_package_history(self):
        with tempfile.TemporaryDirectory() as directory:
            database = ArchStoreDatabase(Path(directory) / "archstore.db")
            database.record_package_history(
                "firefox", "Official", "Install", "147.0-1")
            history = database.package_history()
            self.assertEqual(history[0]["name"], "firefox")
            self.assertEqual(history[0]["action"], "Install")
            database.close()

    def test_fuzzy_package_expansion(self):
        backend = Backend({"theme": "system", "aur": True, "source": "All"})
        matches = backend.fuzzy_expand(
            "firefo",
            ["firefox", "firefox-developer-edition", "chromium"])
        self.assertIn("firefox", matches)

    def test_package_operation_error_translation(self):
        self.assertEqual(
            package_operation_error(126, ""),
            "Authentication was cancelled.")
        self.assertIn(
            "locked",
            package_operation_error(1, "error: could not get lock /var/lib/pacman/db.lck"))

    @patch("src.system.privileges.helper_available", return_value=True)
    @patch("src.system.privileges.shutil.which", return_value="/usr/bin/pkexec")
    def test_privileged_command_blocks_critical_removal(self, _which, _available):
        self.assertIsNone(build_helper_command("remove", ["glibc"]))
        self.assertIsNotNone(build_helper_command("install", ["firefox"]))
        self.assertIsNone(build_helper_command("upgrade", ["firefox"]))

    @patch("archstore.run", return_value="orphan-a\norphan-b\n")
    def test_orphan_package_detection(self, _run):
        backend = Backend({"theme": "system", "aur": True, "source": "All"})
        self.assertEqual(backend.orphan_packages(), ["orphan-a", "orphan-b"])


if __name__ == "__main__":
    unittest.main()
