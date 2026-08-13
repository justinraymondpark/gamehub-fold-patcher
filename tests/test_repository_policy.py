import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.check_repository import MAX_SOURCE_SIZE, check_files, check_index


class RepositoryPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write(self, relative: str, data: bytes = b"source\n") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def violations(self, *paths: Path) -> str:
        return "\n".join(check_files(paths, self.root))

    def test_accepts_utf8_source_and_documentation(self) -> None:
        paths = [
            self.write("script.py", "print('safe')\n".encode()),
            self.write("inputs/README.md", b"placeholder\n"),
            self.write("dist/README.md", b"placeholder\n"),
        ]
        self.assertEqual([], check_files(paths, self.root))

    def test_rejects_forbidden_suffix_case_insensitively(self) -> None:
        path = self.write("release.APK")
        self.assertIn("forbidden tracked file", self.violations(path))

    def test_rejects_content_in_local_artifact_directories(self) -> None:
        for relative in ("inputs/vendor.txt", "dist/result.txt", "private/key.txt", "work/x"):
            with self.subTest(relative=relative):
                path = self.write(relative)
                self.assertTrue(check_files([path], self.root))

    def test_rejects_disguised_binary_by_magic(self) -> None:
        path = self.write("apparently-source.txt", b"PK\x03\x04payload")
        self.assertIn("disguised ZIP archive", self.violations(path))

    def test_rejects_nul_and_non_utf8_files(self) -> None:
        nul = self.write("nul.txt", b"text\0data")
        non_utf8 = self.write("encoded.txt", b"\xff\xfe")
        failures = self.violations(nul, non_utf8)
        self.assertEqual(2, failures.count("unexpected binary tracked file"))

    def test_rejects_git_lfs_pointer(self) -> None:
        header = b"version https://git-lfs.github.com/" + b"spec/v1\n"
        path = self.write("asset.txt", header + b"oid sha256:123\nsize 4\n")
        self.assertIn("Git LFS pointer is not source", self.violations(path))

    @unittest.skipUnless(hasattr(os, "symlink"), "symbolic links unavailable")
    def test_rejects_symbolic_link(self) -> None:
        target = self.write("target.txt")
        link = self.root / "link.txt"
        link.symlink_to(target)
        self.assertIn("tracked symbolic link", self.violations(link))

    def test_rejects_secrets_and_absolute_home_paths(self) -> None:
        secret = b"-----BEGIN " + b"PRIVATE KEY-----\n"
        home = b"path=/" + b"Users/example/project/file\n"
        failures = self.violations(
            self.write("secret.txt", secret), self.write("metadata.txt", home)
        )
        self.assertIn("private key found", failures)
        self.assertIn("absolute home path found", failures)

    def test_rejects_oversized_source(self) -> None:
        path = self.write("large.txt", b"x" * (MAX_SOURCE_SIZE + 1))
        self.assertIn("tracked source exceeds 1 MiB", self.violations(path))

    def test_rejects_path_outside_repository(self) -> None:
        with tempfile.NamedTemporaryFile() as outside:
            self.assertIn(
                "tracked path escapes repository",
                self.violations(Path(outside.name)),
            )

    def test_index_scan_reads_staged_blob_not_changed_worktree(self) -> None:
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        path = self.write("staged.txt", b"PK\x03\x04proprietary")
        subprocess.run(["git", "add", "staged.txt"], cwd=self.root, check=True)
        path.write_text("clean working copy\n", encoding="utf-8")
        failures = "\n".join(check_index(self.root))
        self.assertIn("disguised ZIP archive", failures)


if __name__ == "__main__":
    unittest.main()
