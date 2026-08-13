#!/usr/bin/env python3
"""Write a path-free build report and checksum file."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-apk", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--checksums", type=Path, required=True)
    parser.add_argument("--host-sha256", required=True)
    parser.add_argument("--plugin-sha256")
    parser.add_argument("--patched-plugin-sha256")
    parser.add_argument("--panel-ratio", type=float, required=True)
    parser.add_argument("--revision", type=int, required=True)
    parser.add_argument("--signer-sha256", required=True)
    parser.add_argument("--java-version", required=True)
    parser.add_argument("--python-version", required=True)
    args = parser.parse_args()

    output_hash = sha256(args.output_apk)
    report = {
        "schema": 1,
        "built_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "profile": "gamehub-6.1.1-pcengine-101-2",
        "variant": "full" if args.plugin_sha256 else "orientation-only",
        "output": {
            "filename": args.output_apk.name,
            "package": "com.xiaoji.egggame.portrait",
            "version_code": 123000 + args.revision,
            "version_name": f"6.1.1-fold-r{args.revision}",
            "sha256": output_hash,
            "signer_certificate_sha256": args.signer_sha256,
        },
        "inputs": {
            "gamehub_sha256": args.host_sha256,
            "pcengine_sha256": args.plugin_sha256,
        },
        "patch": {
            "panel_ratio": args.panel_ratio,
            "dpad_fix": bool(args.plugin_sha256),
            "embedded_pcengine_sha256": args.patched_plugin_sha256,
            "optional_pcengine_update_guard": bool(args.plugin_sha256),
        },
        "tools": {
            "apktool": "2.12.1",
            "android_platform": "android-36",
            "android_build_tools": "36.0.0",
            "java": args.java_version,
            "python": args.python_version,
        },
    }
    args.metadata.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.checksums.write_text(f"{output_hash}  {args.output_apk.name}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
