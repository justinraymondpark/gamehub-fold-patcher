import hashlib
import struct
import unittest
import zlib

from scripts import patch_pcengine_101_2 as patcher


def valid_dex() -> bytes:
    data = bytearray(patcher.DEX_OFFSET + len(patcher.ORIGINAL_INSTRUCTION))
    data[:8] = b"dex\n039\0"
    data[patcher.DEX_OFFSET : patcher.DEX_OFFSET + 4] = patcher.ORIGINAL_INSTRUCTION
    data[12:32] = hashlib.sha1(data[32:]).digest()
    data[8:12] = struct.pack("<I", zlib.adler32(data[12:]) & 0xFFFFFFFF)
    return bytes(data)


class PatchDexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.original = valid_dex()

    def test_patch_updates_instruction_and_header_checksums(self) -> None:
        patched = patcher.patch_dex(self.original)

        self.assertEqual(
            patched[patcher.DEX_OFFSET : patcher.DEX_OFFSET + 4],
            patcher.PATCHED_INSTRUCTION,
        )
        self.assertEqual(patched[12:32], hashlib.sha1(patched[32:]).digest())
        self.assertEqual(
            patched[8:12],
            struct.pack("<I", zlib.adler32(patched[12:]) & 0xFFFFFFFF),
        )
        self.assertEqual(
            27, sum(before != after for before, after in zip(self.original, patched))
        )

    def test_rejects_bad_magic(self) -> None:
        malformed = bytearray(self.original)
        malformed[:8] = b"not-a-dx"
        with self.assertRaisesRegex(RuntimeError, "unexpected DEX magic"):
            patcher.patch_dex(bytes(malformed))

    def test_rejects_bad_sha1_header(self) -> None:
        malformed = bytearray(self.original)
        malformed[12] ^= 1
        with self.assertRaisesRegex(RuntimeError, "invalid SHA-1 header"):
            patcher.patch_dex(bytes(malformed))

    def test_rejects_bad_adler_header(self) -> None:
        malformed = bytearray(self.original)
        malformed[8] ^= 1
        with self.assertRaisesRegex(RuntimeError, "invalid Adler-32 header"):
            patcher.patch_dex(bytes(malformed))

    def test_rejects_unexpected_patch_anchor(self) -> None:
        malformed = bytearray(self.original)
        malformed[patcher.DEX_OFFSET] ^= 1
        malformed[12:32] = hashlib.sha1(malformed[32:]).digest()
        malformed[8:12] = struct.pack(
            "<I", zlib.adler32(malformed[12:]) & 0xFFFFFFFF
        )
        with self.assertRaisesRegex(RuntimeError, "unexpected instruction"):
            patcher.patch_dex(bytes(malformed))


class SignatureEntryTests(unittest.TestCase):
    def test_recognizes_v1_signature_files_case_insensitively(self) -> None:
        for name in (
            "META-INF/MANIFEST.MF",
            "META-INF/CERT.SF",
            "meta-inf/cert.rsa",
            "META-INF/CERT.DSA",
            "META-INF/CERT.EC",
        ):
            with self.subTest(name=name):
                self.assertTrue(patcher.is_old_signature(name))

    def test_preserves_non_signature_entries(self) -> None:
        for name in ("classes.dex", "META-INF/NOTICE", "assets/CERT.SF"):
            with self.subTest(name=name):
                self.assertFalse(patcher.is_old_signature(name))


if __name__ == "__main__":
    unittest.main()
