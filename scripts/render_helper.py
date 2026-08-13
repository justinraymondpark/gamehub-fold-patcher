#!/usr/bin/env python3
"""Render the self-repair helper with hashes from the current local build."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


TOKENS = {
    "@@HOST_PACKAGE@@": "host_package",
    "@@UPSTREAM_SHA256@@": "upstream_sha256",
    "@@PATCHED_SHA256@@": "patched_sha256",
}


def render_helper(
    template: Path,
    output: Path,
    host_package: str,
    upstream_sha256: str,
    patched_sha256: str,
) -> None:
    """Validate substitutions and render one helper source file."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]+", host_package):
        raise RuntimeError("invalid host package")
    for label, value in (
        ("upstream", upstream_sha256),
        ("patched", patched_sha256),
    ):
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            raise RuntimeError(f"invalid {label} SHA-256")

    values = {
        "host_package": host_package,
        "upstream_sha256": upstream_sha256,
        "patched_sha256": patched_sha256,
    }
    text = template.read_text(encoding="utf-8")
    for token, argument in TOKENS.items():
        if text.count(token) != 1:
            raise RuntimeError(f"expected exactly one template token: {token}")
        text = text.replace(token, values[argument])
    if "@@" in text:
        raise RuntimeError("unresolved helper template token")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--host-package", required=True)
    parser.add_argument("--upstream-sha256", required=True)
    parser.add_argument("--patched-sha256", required=True)
    args = parser.parse_args()

    render_helper(
        args.template,
        args.output,
        args.host_package,
        args.upstream_sha256,
        args.patched_sha256,
    )


if __name__ == "__main__":
    main()
