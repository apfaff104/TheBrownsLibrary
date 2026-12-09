import subprocess
import tempfile
import unittest
from pathlib import Path

from desktop_app.library_manager import (
    GitOperationError,
    commit_and_push_catalog,
    refresh_repository,
)


class RepositoryGitTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.repository = self.root / "working"
        self.remote = self.root / "remote.git"
        self._git(self.root, "init", "--bare", "--initial-branch=main", str(self.remote))
        self._git(self.root, "init", "--initial-branch=main", str(self.repository))
        self._git(self.repository, "config", "user.name", "Library Test")
        self._git(self.repository, "config", "user.email", "library-test@example.invalid")
        assets = self.repository / "Assets"
        assets.mkdir()
        (assets / "thebrowns_library.csv").write_text("title\nOriginal\n", encoding="utf-8")
        (assets / "checkout_in_brownslibrary.csv").write_text("email\nprivate@example.invalid\n", encoding="utf-8")
        self._git(self.repository, "add", "Assets")
        self._git(self.repository, "commit", "-m", "Initial catalog")
        self._git(self.repository, "remote", "add", "origin", str(self.remote))
        self._git(self.repository, "push", "--set-upstream", "origin", "main")

    def tearDown(self):
        self.temporary_directory.cleanup()

    @staticmethod
    def _git(directory, *arguments):
        result = subprocess.run(
            ["git", *arguments],
            cwd=directory,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def _clone_remote(self):
        clone = self.root / "remote_working"
        self._git(self.root, "clone", str(self.remote), str(clone))
        self._git(clone, "config", "user.name", "Library Test")
        self._git(clone, "config", "user.email", "library-test@example.invalid")
        return clone

    def test_commit_push_includes_only_public_catalog(self):
        catalog = self.repository / "Assets" / "thebrowns_library.csv"
        checkout_log = self.repository / "Assets" / "checkout_in_brownslibrary.csv"
        catalog.write_text("title\nUpdated\n", encoding="utf-8")
        checkout_log.write_text("email\nnew-private@example.invalid\n", encoding="utf-8")
        unrelated = self.repository / "unrelated.txt"
        unrelated.write_text("keep staged", encoding="utf-8")
        self._git(self.repository, "add", "unrelated.txt")

        result = commit_and_push_catalog(self.repository)

        self.assertIn("origin/main", result)
        changed_files = self._git(self.repository, "show", "--format=", "--name-only", "HEAD").splitlines()
        self.assertEqual(changed_files, ["Assets/thebrowns_library.csv"])
        self.assertIn("M Assets/checkout_in_brownslibrary.csv", self._git(self.repository, "status", "--short"))
        self.assertIn("A  unrelated.txt", self._git(self.repository, "status", "--short"))
        remote_files = self._git(
            self.root,
            "--git-dir",
            str(self.remote),
            "show",
            "--format=",
            "--name-only",
            "refs/heads/main",
        ).splitlines()
        self.assertEqual(remote_files, ["Assets/thebrowns_library.csv"])

    def test_refresh_fast_forwards_while_preserving_private_checkout_edits(self):
        remote_working = self._clone_remote()
        remote_catalog = remote_working / "Assets" / "thebrowns_library.csv"
        remote_catalog.write_text("title\nRemote update\n", encoding="utf-8")
        self._git(remote_working, "commit", "-am", "Remote catalog update")
        self._git(remote_working, "push")

        checkout_log = self.repository / "Assets" / "checkout_in_brownslibrary.csv"
        checkout_log.write_text("email\nlocal-private@example.invalid\n", encoding="utf-8")
        message = refresh_repository(self.repository)

        self.assertTrue(message)
        self.assertIn("Remote update", (self.repository / "Assets" / "thebrowns_library.csv").read_text(encoding="utf-8"))
        self.assertIn("local-private@example.invalid", checkout_log.read_text(encoding="utf-8"))

    def test_refresh_refuses_other_local_changes(self):
        changed_file = self.repository / "README.local"
        changed_file.write_text("uncommitted", encoding="utf-8")

        with self.assertRaisesRegex(GitOperationError, "local changes"):
            refresh_repository(self.repository)


if __name__ == "__main__":
    unittest.main()
