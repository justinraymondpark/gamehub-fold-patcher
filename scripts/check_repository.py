#!/usr/bin/env python3
"""Fail if source control contains artifacts, secrets, or local paths."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
MAX_SOURCE_SIZE = 1024 * 1024
FORBIDDEN_SUFFIXES = {
    ".7z",
    ".a",
    ".aab",
    ".apk",
    ".apks",
    ".arsc",
    ".bak",
    ".bin",
    ".bz2",
    ".class",
    ".db",
    ".dex",
    ".dll",
    ".dmg",
    ".dylib",
    ".exe",
    ".gz",
    ".idsig",
    ".jar",
    ".jceks",
    ".jks",
    ".keystore",
    ".log",
    ".o",
    ".p12",
    ".pfx",
    ".pyc",
    ".rar",
    ".so",
    ".sqlite",
    ".tar",
    ".tgz",
    ".war",
    ".xz",
    ".zip",
}
FORBIDDEN_NAMES = {
    ".env",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "id_rsa",
}
ARTIFACT_DIRECTORIES = {".tools", "private", "work"}
PLACEHOLDER_ONLY_DIRECTORIES = {
    "dist": {Path("dist/README.md")},
    "inputs": {Path("inputs/README.md")},
}
BINARY_SIGNATURES = {
    b"PK\x03\x04": "ZIP archive",
    b"\x7fELF": "ELF executable",
    b"dex\n": "DEX file",
    b"\xca\xfe\xba\xbe": "Java class",
    b"\x89PNG\r\n\x1a\n": "PNG image",
    b"SQLite format 3\x00": "SQLite database",
    b"%PDF-": "PDF document",
}
GIT_LFS_HEADER = b"version https://git-lfs.github.com/" + b"spec/v1\n"
TEXT_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "GitHub token": re.compile(
        r"\b(?:gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
    ),
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "generic bearer token": re.compile(
        r"(?i)authorization\s*[:=]\s*bearer\s+[A-Za-z0-9._~-]{16,}"
    ),
    "absolute home path": re.compile(
        r"(?:/(?:Users|home)/[^/\s]+/|[A-Za-z]:\\Users\\[^\\\s]+\\)"
    ),
}


def tracked_files(root: Path = ROOT) -> list[Path]:
    """Return working-tree paths named by Git's index (used by tests/tools)."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return [root / raw.decode("utf-8") for raw in result.stdout.split(b"\0") if raw]


def index_entries(root: Path = ROOT) -> list[tuple[Path, str, str]]:
    """Return (relative path, mode, blob id) directly from Git's index."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--stage", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    entries: list[tuple[Path, str, str]] = []
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        metadata, name = raw.split(b"\t", 1)
        mode, object_id, stage = metadata.decode("ascii").split()
        if stage != "0":
            raise RuntimeError("repository index contains an unresolved merge")
        relative = Path(name.decode("utf-8"))
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError(f"invalid path in repository index: {relative}")
        entries.append((relative, mode, object_id))
    return entries


def _path_failure(relative: Path) -> str | None:
    if relative.parts and relative.parts[0] in ARTIFACT_DIRECTORIES:
        return f"tracked artifact-directory file: {relative}"
    if relative.parts and relative.parts[0] in PLACEHOLDER_ONLY_DIRECTORIES:
        allowed = PLACEHOLDER_ONLY_DIRECTORIES[relative.parts[0]]
        if relative not in allowed:
            return f"tracked generated/input file: {relative}"
    lower_name = relative.name.lower()
    if lower_name in FORBIDDEN_NAMES or lower_name.startswith(".env."):
        return f"forbidden tracked file: {relative}"
    if relative.suffix.lower() in FORBIDDEN_SUFFIXES:
        return f"forbidden tracked file: {relative}"
    return None


def _check_data(relative: Path, data: bytes) -> list[str]:
    failures: list[str] = []
    if len(data) > MAX_SOURCE_SIZE:
        return [f"tracked source exceeds 1 MiB: {relative}"]
    if data.startswith(GIT_LFS_HEADER):
        return [f"Git LFS pointer is not source: {relative}"]
    signature = next(
        (label for magic, label in BINARY_SIGNATURES.items() if data.startswith(magic)),
        None,
    )
    if signature:
        return [f"disguised {signature}: {relative}"]
    if b"\0" in data:
        return [f"unexpected binary tracked file: {relative}"]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [f"unexpected binary tracked file: {relative}"]
    for label, pattern in TEXT_PATTERNS.items():
        if pattern.search(text):
            failures.append(f"{label} found in {relative}")
    return failures


def check_files(paths: Iterable[Path], root: Path = ROOT) -> list[str]:
    """Return policy violations for supplied working-tree paths."""
    failures: list[str] = []
    for path in paths:
        try:
            relative = path.relative_to(root)
        except ValueError:
            failures.append(f"tracked path escapes repository: {path}")
            continue
        path_failure = _path_failure(relative)
        if path_failure:
            failures.append(path_failure)
        elif path.is_symlink():
            failures.append(f"tracked symbolic link: {relative}")
        elif not path.is_file():
            failures.append(f"tracked path is not a regular file: {relative}")
        else:
            failures.extend(_check_data(relative, path.read_bytes()))
    return failures


def check_index(root: Path = ROOT) -> list[str]:
    """Inspect the exact modes and blob bytes that the next commit would contain."""
    failures: list[str] = []
    for relative, mode, object_id in index_entries(root):
        path_failure = _path_failure(relative)
        if path_failure:
            failures.append(path_failure)
            continue
        if mode == "120000":
            failures.append(f"tracked symbolic link: {relative}")
            continue
        if mode not in {"100644", "100755"}:
            failures.append(f"tracked path has unsupported Git mode {mode}: {relative}")
            continue
        result = subprocess.run(
            ["git", "cat-file", "blob", object_id],
            cwd=root,
            check=True,
            capture_output=True,
        )
        failures.extend(_check_data(relative, result.stdout))

    return failures


def main() -> None:
    entries = index_entries()
    failures = check_index()
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Repository guard passed ({len(entries)} staged source files).")


if __name__ == "__main__":
    main()
