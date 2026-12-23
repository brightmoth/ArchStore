import unittest

from unittest.mock import patch

from archstore import Backend, Package, check_name, parse_info, parse_search, parse_updates


class ParserTests(unittest.TestCase):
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
                ("firefox", "146.0-1", "147.0-1", "Official"),
                ("librewolf", "1.2-1", "1.3-1", "Official"),
            ],
        )

    def test_package_name_validation(self):
        self.assertEqual(check_name("python-pyside6"), "python-pyside6")
        with self.assertRaises(ValueError):
            check_name("package;rm")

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


if __name__ == "__main__":
    unittest.main()
