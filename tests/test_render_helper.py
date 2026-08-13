import tempfile
import unittest
from pathlib import Path

from scripts.render_helper import render_helper


UPSTREAM = "a" * 64
PATCHED = "b" * 64
TEMPLATE = "package @@HOST_PACKAGE@@;\n// @@UPSTREAM_SHA256@@\n// @@PATCHED_SHA256@@\n"


class RenderHelperTests(unittest.TestCase):
    def render(self, template_text: str = TEMPLATE) -> str:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            template = root / "template.java"
            output = root / "nested" / "Helper.java"
            template.write_text(template_text, encoding="utf-8")
            render_helper(template, output, "com.example.clone", UPSTREAM, PATCHED)
            return output.read_text(encoding="utf-8")

    def test_renders_all_tokens_and_creates_output_directory(self) -> None:
        rendered = self.render()
        self.assertEqual(
            rendered,
            f"package com.example.clone;\n// {UPSTREAM}\n// {PATCHED}\n",
        )

    def test_rejects_invalid_package(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "template"
            path.write_text(TEMPLATE, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "invalid host package"):
                render_helper(path, path.with_name("out"), "bad-package", UPSTREAM, PATCHED)

    def test_rejects_invalid_or_uppercase_hash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "template"
            path.write_text(TEMPLATE, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "invalid upstream SHA-256"):
                render_helper(path, path.with_name("out"), "com.example", "A" * 64, PATCHED)

    def test_requires_each_known_token_exactly_once(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "exactly one template token"):
            self.render(TEMPLATE + "@@HOST_PACKAGE@@")

    def test_rejects_unknown_unresolved_token(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "unresolved helper template token"):
            self.render(TEMPLATE + "@@UNKNOWN@@")


if __name__ == "__main__":
    unittest.main()
