#!/usr/bin/env python3
"""Apply the exact PC-engine 101-2 D-pad hold fix.

The output is unsigned. The caller must align and sign it before embedding it
in the patched GameHub host.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import zipfile
import zlib
from pathlib import Path


INPUT_SHA256 = "a46269a9d35f64c941c1299b41d74fc8f0d6f27e17eee4f35d62d71ca483978f"
DEX_OFFSET = 0x5EBFBC
ORIGINAL_INSTRUCTION = bytes.fromhex("38 06 06 00")
PATCHED_INSTRUCTION = bytes.fromhex("0e 00 00 00")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def patch_dex(original: bytes) -> bytes:
    if original[:8] != b"dex\n039\x00":
        raise RuntimeError(f"unexpected DEX magic: {original[:8]!r}")
    if hashlib.sha1(original[32:]).digest() != original[12:32]:
        raise RuntimeError("input classes.dex has an invalid SHA-1 header")
    expected_adler = struct.pack("<I", zlib.adler32(original[12:]) & 0xFFFFFFFF)
    if expected_adler != original[8:12]:
        raise RuntimeError("input classes.dex has an invalid Adler-32 header")
    if original[DEX_OFFSET : DEX_OFFSET + 4] != ORIGINAL_INSTRUCTION:
        actual = original[DEX_OFFSET : DEX_OFFSET + 4].hex(" ")
        raise RuntimeError(
            f"unexpected instruction at {DEX_OFFSET:#x}: {actual}; refusing to patch"
        )

    patched = bytearray(original)
    patched[DEX_OFFSET : DEX_OFFSET + 4] = PATCHED_INSTRUCTION
    patched[12:32] = hashlib.sha1(patched[32:]).digest()
    patched[8:12] = struct.pack("<I", zlib.adler32(patched[12:]) & 0xFFFFFFFF)

    changed = [i for i, pair in enumerate(zip(original, patched)) if pair[0] != pair[1]]
    if len(changed) != 27:
        raise RuntimeError(f"expected 27 changed DEX bytes, found {len(changed)}")
    return bytes(patched)


def is_old_signature(name: str) -> bool:
    upper = name.upper()
    if not upper.startswith("META-INF/"):
        return False
    return upper.endswith((".RSA", ".DSA", ".EC", ".SF")) or upper == "META-INF/MANIFEST.MF"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_apk", type=Path)
    parser.add_argument("output_unsigned_apk", type=Path)
    args = parser.parse_args()

    input_apk = args.input_apk.resolve()
    output_apk = args.output_unsigned_apk.resolve()
    actual_sha256 = sha256(input_apk)
    if actual_sha256 != INPUT_SHA256:
        raise RuntimeError(
            f"unsupported plugin input: expected {INPUT_SHA256}, got {actual_sha256}"
        )
    if input_apk == output_apk:
        raise RuntimeError("input and output paths must differ")

    with zipfile.ZipFile(input_apk, "r") as source:
        classes_dex = patch_dex(source.read("classes.dex"))
        with zipfile.ZipFile(output_apk, "w", allowZip64=True) as destination:
            for entry in source.infolist():
                if is_old_signature(entry.filename):
                    continue
                payload = classes_dex if entry.filename == "classes.dex" else source.read(entry)
                destination.writestr(entry, payload)

    print(f"Patched unsigned plugin: {output_apk}")
    print(f"Unsigned SHA-256: {sha256(output_apk)}")


if __name__ == "__main__":
    main()
