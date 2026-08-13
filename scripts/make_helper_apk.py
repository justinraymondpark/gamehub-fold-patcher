#!/usr/bin/env python3
"""Wrap one D8-produced classes.dex in a minimal APK-shaped ZIP for Apktool."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("classes_dex", type=Path)
    parser.add_argument("output_apk", type=Path)
    args = parser.parse_args()
    payload = args.classes_dex.read_bytes()
    if not payload.startswith(b"dex\n"):
        raise RuntimeError("D8 output is not a DEX file")
    args.output_apk.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output_apk, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("classes.dex", payload)


if __name__ == "__main__":
    main()
