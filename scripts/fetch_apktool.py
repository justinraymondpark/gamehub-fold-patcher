#!/usr/bin/env python3
"""Fetch the pinned Apktool release with a size cap and digest check."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path


ALLOWED_HOSTS = {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
MAX_BYTES = 64 * 1024 * 1024


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    parsed = urllib.parse.urlparse(args.url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise RuntimeError("refusing unapproved dependency URL")
    if len(args.sha256) != 64 or any(c not in "0123456789abcdef" for c in args.sha256):
        raise RuntimeError("invalid pinned SHA-256")

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.is_file() and digest(output) == args.sha256:
        print(f"Pinned Apktool already present: {output.name}")
        return

    request = urllib.request.Request(args.url, headers={"User-Agent": "gamehub-fold-patcher/1"})
    descriptor, temporary_name = tempfile.mkstemp(prefix="apktool.", suffix=".tmp", dir=output.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        total = 0
        hasher = hashlib.sha256()
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as target:
            final_url = urllib.parse.urlparse(response.geturl())
            if final_url.scheme != "https" or final_url.hostname not in ALLOWED_HOSTS:
                raise RuntimeError("dependency redirect left the approved host allowlist")
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                total += len(block)
                if total > MAX_BYTES:
                    raise RuntimeError("dependency exceeded the 64 MiB limit")
                target.write(block)
                hasher.update(block)
            target.flush()
            os.fsync(target.fileno())
        actual = hasher.hexdigest()
        if actual != args.sha256:
            raise RuntimeError(f"Apktool digest mismatch: expected {args.sha256}, got {actual}")
        os.replace(temporary, output)
        print(f"Fetched verified Apktool: {output.name}")
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
