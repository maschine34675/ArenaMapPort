"""The BundleCrypt tool (tools/bundle/ArenaMapPort.BundleCrypt, docs/PLAN-ENCRYPTION.md TOOL) and the Python pieces built on it.

Every test runs the BUILT tool (`dotnet build` once per process through tools/bundle/bundle_crypt.py) on synthetic data:
bundle-like files of random bytes and a synthetic "Arena" folder the test creates (resource files of random bytes). The tool's
test seam (--arena-unverified, enabled by ARENAMAPPORT_TOOL_TEST=1 in the environment of these tests only) stands in for the
installation check a fake folder could never pass; the staging build and the validators never use it. Nothing here reads the
real Arena except the pin tests at the end, which skip without it. The crypto itself (known answers, container, key derivation)
is proved by the xunit tests of ArenaMapPort.Crypto (BundleCryptoTests.cs); these tests prove the tool, the files it writes,
the key store, the staging and the Python validators that read through it."""
import ast
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "bundle"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "release"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bundle_crypt
import fix_stored_blocks
import make_release_zips as release
import validate_bundle_blocks as bundle_blocks
import validate_bundle_names as bundle_names
import validate_distribution as distribution
from test_bundle_blocks import build_unityfs, equal_size_chunk, packed, stored

MIB = 1 << 20
REAL_ARENA = Path(os.environ.get("ARENAMAPPORT_ARENA_DIR", r"D:\Battlestate Games\Escape from Tarkov Arena"))
KEY_SOURCES = REPO / "tools" / "bundle" / "key-sources.json"


def setUpModule():
    if not os.environ.get(bundle_crypt.ENV_OVERRIDE) and shutil.which("dotnet") is None:
        raise unittest.SkipTest("dotnet is not installed")
    bundle_crypt.ensure_built()


def random_bytes(seed, size):
    return random.Random(seed).randbytes(size)


def synthetic_unityfs(names, *, at_end=False, fmt=7, data_size=3000, seed=1):
    """A minimal uncompressed UnityFS bundle with the given directory-table names (what validate_bundle_names parses)."""
    info = bytes(16) + struct.pack(">i", 1) + struct.pack(">IIH", data_size, data_size, 0) + struct.pack(">i", len(names))
    offset = 0
    for name in names:
        info += struct.pack(">qqI", offset, 10, 4) + name.encode() + b"\0"
        offset += 10
    header = b"UnityFS\0" + struct.pack(">I", fmt) + b"5.x.x\0" + b"2022.3.43f1\0"
    data = random_bytes(seed, data_size)
    flags = 0x80 if at_end else 0
    header += struct.pack(">qIII", 64 + len(info) + data_size, len(info), len(info), flags)
    if fmt >= 7:
        header += bytes((16 - len(header) % 16) % 16)
    return header + (data + info if at_end else info + data)


class ToolCase(unittest.TestCase):
    """A temporary folder, the tool's test environment and a few helpers."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        environment = patch.dict(os.environ, {"ARENAMAPPORT_TOOL_TEST": "1"})
        environment.start()
        self.addCleanup(environment.stop)
        self.store = self.tmp / "store"

    def tool(self, *args, expect=0):
        proc = bundle_crypt.run(*args, check=False)
        self.assertEqual(proc.returncode, expect, proc.stdout.decode(errors="replace") + proc.stderr.decode(errors="replace"))
        return proc

    def expect_fail(self, *args, fragment=None, code=1):
        """The tool refuses: the exit code and one FAIL/USAGE line naming the cause (never an 'unexpected' crash)."""
        proc = bundle_crypt.run(*args, check=False)
        text = proc.stderr.decode(errors="replace").strip()
        self.assertEqual(proc.returncode, code, text + proc.stdout.decode(errors="replace"))
        self.assertTrue(text.startswith("FAIL " if code == 1 else "USAGE "), text)
        self.assertFalse(text.startswith("FAIL unexpected "), text)  # that is the format of a crash, not of a refusal
        if fragment is not None:
            self.assertEqual(len(text.splitlines()), 1, text)
            self.assertIn(fragment, text)
        return text

    def plain(self, name, size, seed=1, folder=None):
        path = (folder or self.tmp) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"UnityFS\0" + random_bytes(seed, size - 8))
        return path

    def encrypt(self, plain, out, key="arena_test", *extra):
        return self.tool("encrypt", "--map-key", key, "--in", plain, "--out", out, "--key-store", self.store, "--create-key", *extra)

    @staticmethod
    def flip(path, offset):
        data = bytearray(Path(path).read_bytes())
        data[offset] ^= 0x01
        Path(path).write_bytes(bytes(data))


class EncryptRoundTripTests(ToolCase):
    SIZE = 3 * MIB + 123  # four chunks of 1 MiB, the last one 123 bytes

    def setUp(self):
        super().setUp()
        self.source = self.plain("plain.bundle", self.SIZE)
        self.enc = self.tmp / "enc.bundle"

    def test_encrypt_inspect_read_range_decrypt_round_trip(self):
        proc = self.encrypt(self.source, self.enc)
        self.assertIn("CREATED", proc.stdout.decode())
        self.assertRegex(proc.stdout.decode(), r"OK encrypt arena_test enc\.bundle: 3,145,851 B plaintext, .* 4 chunks, written")
        data = self.enc.read_bytes()
        plain = self.source.read_bytes()
        self.assertEqual(data[:4], b"AMPB")
        self.assertNotIn(plain[100:140], data)

        facts = bundle_crypt.inspect(self.enc, key_store=False)
        self.assertEqual((facts["version"], facts["flags"], facts["map_key"], facts["chunk_size"], facts["chunk_count"], facts["plaintext_length"]),
                         (1, 0, "arena_test", MIB, 4, self.SIZE))
        self.assertEqual(facts["file_length"], len(data))
        self.assertEqual(facts["payload_offset"] + self.SIZE, len(data))
        self.assertIsNone(facts["mac_verified"])
        checked = bundle_crypt.inspect(self.enc, key_store=self.store, verify_chunks=True)
        self.assertEqual((checked["mac_verified"], checked["chunks"]), (True, "verified"))
        self.assertNotIn("k_map", json.dumps(checked))

        for offset, length in ((0, 8), (0, self.SIZE), (MIB - 10, 20), (3 * MIB - 1, 124), (5, 0), (self.SIZE - 100, 100), (2 * MIB, MIB)):
            with self.subTest(offset=offset, length=length):
                self.assertEqual(bundle_crypt.read_range(self.enc, offset, length, self.store), plain[offset:offset + length])
        for offset, length in ((-100, 100), (-1, 1), (-self.SIZE, 50), (-(MIB + 7), MIB + 7)):
            with self.subTest(negative=offset):
                self.assertEqual(bundle_crypt.read_range(self.enc, offset, length, self.store), plain[offset:][:length])
        self.assertEqual(bundle_crypt.read_range(self.enc, self.SIZE - 5, 50, self.store, clip=True), plain[-5:])
        self.assertEqual(bundle_crypt.read_range(self.enc, self.SIZE, 10, self.store, clip=True), b"")
        self.expect_fail("read-range", "--in", self.enc, "--offset", self.SIZE - 5, "--length", 50, "--key-store", self.store,
                  fragment="reaches past the end")
        self.expect_fail("read-range", "--in", self.enc, "--offset", self.SIZE + 1, "--length", 1, "--key-store", self.store, "--clip",
                  fragment="outside the plaintext")
        self.expect_fail("read-range", "--in", self.enc, "--offset", -(self.SIZE + 1), "--length", 1, "--key-store", self.store, "--clip",
                  fragment="outside the plaintext")

        out = self.tmp / "dec.bundle"
        self.tool("decrypt", "--in", self.enc, "--out", out, "--key-store", self.store)
        self.assertEqual(out.read_bytes(), plain)
        digest, length = bundle_crypt.plain_sha256(self.enc, self.store)
        self.assertEqual((digest, length), (hashlib.sha256(plain).hexdigest(), self.SIZE))
        range_file = self.tmp / "range.bin"
        self.tool("read-range", "--in", self.enc, "--offset", 1000, "--length", 5000, "--out", range_file, "--key-store", self.store)
        self.assertEqual(range_file.read_bytes(), plain[1000:6000])

    def test_small_chunks_and_odd_sizes(self):
        for size in (1 + 8, 16 + 8, 17 + 8, 4096, 4097, 8192, 4096 * 3 + 5):
            with self.subTest(size=size):
                source = self.plain(f"p{size}.bundle", size, seed=size)
                enc = self.tmp / f"e{size}.bundle"
                self.encrypt(source, enc, "arena_test", "--chunk-size", 4096)
                self.assertEqual(bundle_crypt.inspect(enc, key_store=self.store, verify_chunks=True)["chunk_count"], -(-size // 4096))
                self.assertEqual(bundle_crypt.read_range(enc, 0, size, self.store), source.read_bytes())
                self.assertEqual(bundle_crypt.read_range(enc, -3, 3, self.store), source.read_bytes()[-3:])

    def test_an_unchanged_rebuild_leaves_the_output_alone_and_a_changed_input_does_not(self):
        self.encrypt(self.source, self.enc)
        first, stamp = self.enc.read_bytes(), self.enc.stat().st_mtime_ns
        proc = self.encrypt(self.source, self.enc)
        self.assertIn("unchanged", proc.stdout.decode())
        self.assertEqual((self.enc.read_bytes(), self.enc.stat().st_mtime_ns), (first, stamp))
        self.assertFalse(Path(str(self.enc) + ".tmp").exists())
        self.flip(self.source, 70_000)
        proc = self.encrypt(self.source, self.enc)
        self.assertIn("written", proc.stdout.decode())
        second = self.enc.read_bytes()
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), len(second))
        # the nonce follows the plaintext: another plaintext, another nonce
        self.assertNotEqual(first[32:40], second[32:40])
        self.assertEqual(bundle_crypt.read_range(self.enc, 70_000, 1, self.store), self.source.read_bytes()[70_000:70_001])

    def test_a_plaintext_file_of_the_same_name_is_replaced(self):
        self.enc.write_bytes(b"UnityFS\0 the old copy step left a plaintext file here")
        proc = self.encrypt(self.source, self.enc)
        self.assertIn("written", proc.stdout.decode())
        self.assertEqual(self.enc.read_bytes()[:4], b"AMPB")

    def test_both_crypto_providers_write_identical_bytes(self):
        managed, cng = self.tmp / "managed.bundle", self.tmp / "cng.bundle"
        self.encrypt(self.source, managed, "arena_test", "--provider", "managed")
        proc = bundle_crypt.run("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", cng, "--key-store", self.store,
                                "--provider", "cng", check=False)
        if proc.returncode != 0:
            self.skipTest("Windows CNG is unavailable here: " + proc.stderr.decode(errors="replace").strip())
        self.assertEqual(managed.read_bytes(), cng.read_bytes())
        self.assertIn("crypto: managed", self.tool("verify", "--map-key", "arena_test", "--plain", self.source, "--enc", cng,
                                                  "--key-store", self.store, "--provider", "managed").stdout.decode())

    def test_the_content_key_is_created_only_on_request_and_never_printed(self):
        text = self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", self.enc, "--key-store", self.store,
                         fragment="no content key for 'arena_test'")
        self.assertIn("--create-key", text)
        self.assertFalse(self.store.exists())
        proc = self.encrypt(self.source, self.enc)
        entry = json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))
        self.assertEqual((entry["schema"], entry["map_key"], entry["wraps"]), (2, "arena_test", []))
        self.assertRegex(entry["k_map"], r"^[0-9a-f]{64}$")
        shown = proc.stdout.decode() + proc.stderr.decode() + json.dumps(bundle_crypt.inspect(self.enc, key_store=self.store))
        self.assertNotIn(entry["k_map"], shown)
        self.assertNotIn(entry["k_map"], self.enc.read_bytes().hex())
        # a second run does not make a new key
        self.encrypt(self.source, self.enc)
        self.assertEqual(json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))["k_map"], entry["k_map"])
        # a store file of another map under this name is refused
        other = json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))
        other["map_key"] = "arena_other"
        (self.store / "arena_test.key").write_text(json.dumps(other), encoding="utf-8")
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", self.enc, "--key-store", self.store,
                  fragment="belongs to 'arena_other'")

    def test_input_that_is_already_encrypted_or_missing_is_refused(self):
        self.encrypt(self.source, self.enc)
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.enc, "--out", self.tmp / "again.bundle", "--key-store", self.store,
                  fragment="already an AMPB container")
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.tmp / "missing.bundle", "--out", self.tmp / "o.bundle",
                  "--key-store", self.store, fragment="file not found")
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", self.source, "--key-store", self.store, code=2)
        empty = self.tmp / "empty.bundle"
        empty.write_bytes(b"")
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", empty, "--out", self.tmp / "e.bundle", "--key-store", self.store,
                         fragment="is empty: there is nothing to encrypt")
        for size in ("0", "4095", "4100", str(32 * MIB)):
            self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", self.tmp / "c.bundle", "--key-store", self.store,
                             "--chunk-size", size, code=2, fragment="--chunk-size must be a multiple of 16")

    def test_a_missing_input_creates_no_content_key(self):
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.tmp / "typo.bundle", "--out", self.enc, "--key-store", self.store,
                         "--create-key", fragment="file not found")
        self.assertFalse(self.store.exists())

    def test_damage_is_reported_by_kind_and_a_corrupt_chunk_fails_only_the_reads_that_touch_it(self):
        self.encrypt(self.source, self.enc)
        payload = bundle_crypt.inspect(self.enc, key_store=False)["payload_offset"]
        damaged = self.tmp / "damaged.bundle"
        shutil.copy(self.enc, damaged)
        self.flip(damaged, payload + MIB + 5)  # inside chunk 1
        text = self.expect_fail("inspect", "--in", damaged, "--key-store", self.store, "--verify-chunks", fragment="ChunkIntegrity")
        self.assertIn("chunk 1 (offset 1048576)", text)
        self.assertEqual(bundle_crypt.read_range(damaged, 0, 100, self.store), self.source.read_bytes()[:100])
        self.assertEqual(bundle_crypt.read_range(damaged, 2 * MIB, 100, self.store), self.source.read_bytes()[2 * MIB:2 * MIB + 100])
        self.expect_fail("read-range", "--in", damaged, "--offset", MIB + 1, "--length", 10, "--key-store", self.store, fragment="chunk 1")
        self.expect_fail("decrypt", "--in", damaged, "--out", self.tmp / "d.bundle", "--key-store", self.store, fragment="chunk 1")
        self.assertFalse((self.tmp / "d.bundle").exists())
        self.assertFalse((self.tmp / "d.bundle.tmp").exists())
        # without a key the table cannot be trusted, but a damaged chunk is still found against it
        self.expect_fail("inspect", "--in", damaged, "--verify-chunks", fragment="ChunkIntegrity")

    def test_every_kind_of_header_damage_is_a_clean_failure(self):
        self.encrypt(self.plain("small.bundle", 3000), self.enc, "arena_test", "--chunk-size", 4096)
        header_end = bundle_crypt.inspect(self.enc, key_store=False)["payload_offset"]
        for offset in (0, 3, 4, 6, 8, 12, 16, 24, 32, 40, 42, 45, 52, header_end - 33, header_end - 32, header_end - 1):
            with self.subTest(offset=offset):
                bad = self.tmp / f"bad{offset}.bundle"
                shutil.copy(self.enc, bad)
                self.flip(bad, offset)
                self.expect_fail("inspect", "--in", bad, "--key-store", self.store)
                self.expect_fail("read-range", "--in", bad, "--offset", 0, "--length", 8, "--key-store", self.store)
        truncated = self.tmp / "truncated.bundle"
        data = self.enc.read_bytes()
        for cut in (0, 3, 20, header_end - 1, len(data) - 1):
            truncated.write_bytes(data[:cut])
            self.expect_fail("inspect", "--in", truncated, "--key-store", self.store)
        truncated.write_bytes(data + b"x")
        self.expect_fail("inspect", "--in", truncated, "--key-store", self.store, fragment="unexpected bytes after the payload")
        self.expect_fail("inspect", "--in", self.source, fragment="not an AMPB container")
        self.expect_fail("inspect", "--in", self.tmp / "nothing", fragment="file not found")

    def test_a_key_of_another_map_does_not_open_the_container(self):
        self.encrypt(self.source, self.enc)
        other = self.tmp / "other.bundle"
        self.encrypt(self.source, other, "arena_other")
        # the container names its map; the store entry of that map is the only key tried
        self.assertEqual(bundle_crypt.inspect(other, key_store=self.store)["map_key"], "arena_other")
        entry = self.store / "arena_other.key"
        swapped = self.tmp / "store2"
        swapped.mkdir()
        shutil.copy(self.store / "arena_test.key", swapped / "arena_other.key")
        text = (swapped / "arena_other.key")
        stored = json.loads(text.read_text(encoding="utf-8"))
        stored["map_key"] = "arena_other"
        text.write_text(json.dumps(stored), encoding="utf-8")
        self.expect_fail("inspect", "--in", other, "--key-store", swapped, fragment="HeaderAuth")
        self.assertTrue(entry.exists())

    def test_verify_proves_that_the_output_is_exactly_the_encryption_of_the_input(self):
        self.encrypt(self.source, self.enc)
        proc = self.tool("verify", "--map-key", "arena_test", "--plain", self.source, "--enc", self.enc, "--key-store", self.store)
        self.assertIn("is exactly the encryption of plain.bundle", proc.stdout.decode())
        self.assertIn("OK verify", bundle_crypt.verify("arena_test", self.source, self.enc, self.store))
        changed = self.tmp / "changed.bundle"
        shutil.copy(self.source, changed)
        self.flip(changed, MIB + 9)
        self.expect_fail("verify", "--map-key", "arena_test", "--plain", changed, "--enc", self.enc, "--key-store", self.store,
                  fragment="is not the encryption of changed.bundle")
        self.expect_fail("verify", "--map-key", "arena_test", "--plain", self.source, "--enc", self.tmp / "missing.bundle", "--key-store", self.store,
                  fragment="file not found")
        longer = self.tmp / "longer.bundle"
        longer.write_bytes(self.enc.read_bytes() + b"\0")
        self.expect_fail("verify", "--map-key", "arena_test", "--plain", self.source, "--enc", longer, "--key-store", self.store)
        self.assertEqual(bundle_crypt.read_range(self.enc, 0, 8, self.store), b"UnityFS\0")

    def test_rotating_the_key_needs_yes_and_invalidates_the_old_bundles(self):
        self.encrypt(self.source, self.enc)
        old = json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))["k_map"]
        self.expect_fail("rotate-key", "--map-key", "arena_test", "--key-store", self.store, code=2)
        self.assertEqual(json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))["k_map"], old)
        proc = self.tool("rotate-key", "--map-key", "arena_test", "--key-store", self.store, "--yes")
        self.assertIn("previous store file is kept as", proc.stdout.decode())
        self.assertNotEqual(json.loads((self.store / "arena_test.key").read_text(encoding="utf-8"))["k_map"], old)
        self.assertEqual(len(list(self.store.glob("arena_test.key.rotated-*"))), 1)
        self.expect_fail("inspect", "--in", self.enc, "--key-store", self.store, fragment="HeaderAuth")
        self.encrypt(self.source, self.enc)
        self.assertEqual(bundle_crypt.read_range(self.enc, 0, 8, self.store), b"UnityFS\0")

    def test_usage_errors_exit_2(self):
        self.assertEqual(bundle_crypt.run(check=False).returncode, 2)
        self.assertEqual(bundle_crypt.run("help", check=False).returncode, 0)
        self.assertIn(b"stage", bundle_crypt.run("help").stdout)
        self.expect_fail("nonsense", code=2)
        self.expect_fail("encrypt", "--map-key", "arena_test", "--bogus", "x", code=2, fragment="unknown option --bogus")
        self.expect_fail("encrypt", "--map-key", "Arena Test", "--in", self.source, "--out", self.enc, "--key-store", self.store, code=2)
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, code=2, fragment="--out is required")
        self.expect_fail("inspect", "--in", self.enc, "--create-key", code=2, fragment="does not apply to this command")
        self.expect_fail("read-range", "--in", self.enc, "--offset", "abc", "--length", 1, "--key-store", self.store, code=2)
        self.encrypt(self.source, self.enc)
        self.expect_fail("read-range", "--in", self.enc, "--offset", 0, "--length", 1, code=2, fragment="a key source is required")
        self.expect_fail("inspect", "--in", self.enc, "--key-store", self.store, "--keys-file", self.tmp / "k.json", code=2)
        self.expect_fail("encrypt", "--map-key", "arena_test", "--in", self.source, "--out", self.enc, "--key-store", self.store, "--provider", "rot13", code=2)

    def test_the_container_may_be_the_positional_argument_and_stdout_carries_only_the_data(self):
        self.encrypt(self.source, self.enc)
        self.assertIn("OK inspect enc.bundle", self.tool("inspect", self.enc).stdout.decode())
        proc = self.tool("read-range", self.enc, "--offset", 0, "--length", 8, "--key-store", self.store)
        self.assertEqual(proc.stdout, b"UnityFS\0")  # nothing but the bytes: the OK line goes to stderr
        self.assertIn("OK read-range", proc.stderr.decode())
        self.assertEqual(self.tool("read-range", self.enc, "--offset", 0, "--length", 0, "--key-store", self.store).stdout, b"")
        self.expect_fail("inspect", self.enc, "--in", self.enc, code=2, fragment="not both")
        self.expect_fail("inspect", self.enc, self.enc, code=2, fragment="unexpected argument")
        self.expect_fail("encrypt", "stray", "--map-key", "arena_test", code=2, fragment="unexpected argument 'stray'")

    def test_the_benchmark_prints_a_rate_per_provider(self):
        text = self.tool("bench", "--size-mib", "4").stdout.decode()
        self.assertRegex(text, r"BENCH managed \(4 MiB, best of 3, MiB/s\): aes-ctr \d+, sha256 \d+, hmac-sha256 \d+")
        self.assertIn("OK bench", text)


def sample_digest(path, data, block_size, blocks):
    """Python reference of the tool's per-file digest (docs/PLAN-ENCRYPTION.md section 6): SHA-256 of a header naming the file, its size
    and the sample, then the whole file when it is small, else `blocks` blocks at k * (size - block_size) // (blocks - 1)."""
    size = len(data)
    sha = hashlib.sha256(b"ArenaMapPort file sample v2\0" + f"{path}\0{size}\0{block_size}\0{blocks}\0".encode())
    if size <= block_size * blocks:
        sha.update(data)
    else:
        for k in range(blocks):
            offset = k * (size - block_size) // (blocks - 1)
            sha.update(data[offset:offset + block_size])
    return sha.hexdigest()


class FakeArenaCase(ToolCase):
    """A synthetic Arena folder (the resource files of scenes 2, 3 and 10: numeric order is not text order; scene 3 has both kinds, so
    .assets.resS comes before .resource) and a key sources table for two maps, sampled in 4 blocks of 4 KiB."""

    MAP = "arena_test"
    SOURCES = ("sharedassets2.assets.resS", "sharedassets3.assets.resS", "sharedassets3.resource", "sharedassets10.assets.resS")
    SIZES = {"sharedassets2.assets.resS": 34_000, "sharedassets3.assets.resS": 41_000, "sharedassets3.resource": 3_000,
             "sharedassets10.assets.resS": 90_000}
    BLOCK_SIZE, BLOCKS = 4096, 4

    def setUp(self):
        super().setUp()
        self.arena = self.tmp / "arena"
        for n, name in enumerate(self.SOURCES):
            self.write_source(name, random_bytes(100 + n, self.SIZES[name]))
        self.sources = self.tmp / "key-sources.json"
        self.sources.write_text(json.dumps({"schema": 2, "sample": {"block_size": self.BLOCK_SIZE, "blocks": self.BLOCKS}, "maps": {
            self.MAP: [{"index": 2, "scene": "A", "files": ["sharedassets2.assets.resS"]},
                       {"index": 3, "scene": "B", "files": ["sharedassets3.assets.resS", "sharedassets3.resource"]},
                       {"index": 7, "scene": "D", "files": []},
                       {"index": 10, "scene": "C", "files": ["sharedassets10.assets.resS"]}],
            "arena_airpit": [{"index": 2, "scene": "A", "files": ["sharedassets2.assets.resS"]}]}}), encoding="utf-8")
        self.plugin = self.tmp / "plugin"
        self.bundles = {kind: self.plain(f"{self.MAP}_{kind}.bundle", size, seed=n, folder=self.tmp / "build")
                        for n, (kind, size) in enumerate((("scenes", 2 * MIB + 77), ("navmesh", 40_000), ("preset", 6_000)), 5)}

    def source_path(self, name):
        return self.arena / "EscapeFromTarkovArena_Data" / name

    def write_source(self, name, data):
        path = self.source_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def gap_offset(self, name):
        """An offset between the first and the second sampled block of a sampled file: not part of the key."""
        size = self.SIZES[name]
        assert size > self.BLOCK_SIZE * self.BLOCKS
        return self.BLOCK_SIZE + ((size - self.BLOCK_SIZE) // (self.BLOCKS - 1) - self.BLOCK_SIZE) // 2

    def key_file(self, key=None):
        return self.plugin / "keys" / f"{key or self.MAP}.json"

    def stage(self, *extra, built_for="Arena-1", key=None, create=True, bundles=None, out_dir=None):
        key = key or self.MAP
        args = ["stage", "--map-key", key]
        for bundle in bundles if bundles is not None else self.bundles.values():
            args += ["--bundle", bundle]
        args += ["--out-dir", out_dir or self.plugin, "--key-store", self.store, "--sources", self.sources,
                 "--arena-unverified", self.arena, "--built-for", built_for]
        if create:
            args.append("--create-key")
        return self.tool(*args, *extra)

    def verify_keys(self, built_for="Arena-1", expect=0, key=None):
        key = key or self.MAP
        return self.tool("verify-keys", "--map-key", key, "--keys-file", self.key_file(key), "--key-store", self.store,
                         "--arena-unverified", self.arena, "--built-for", built_for, expect=expect)

    def snapshot(self):
        names = sorted(p for p in self.plugin.rglob("*") if p.is_file())
        return {p.relative_to(self.plugin).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in names}


class KeysTests(FakeArenaCase):
    def test_the_key_file_names_files_sizes_and_the_sample_but_carries_no_hash(self):
        out = self.tmp / "keys.json"
        proc = self.tool("keys", "--map-key", self.MAP, "--arena-unverified", self.arena, "--built-for", "Arena-1", "--key-store", self.store,
                         "--sources", self.sources, "--out", out, "--create-key")
        sampled = sum(min(size, self.BLOCK_SIZE * self.BLOCKS) for size in self.SIZES.values())
        self.assertIn(f"OK keys arena_test: new wrap for Arena Arena-1, 1 wrap(s) in the file (written), 4 files, {sampled:,} of "
                      f"{sum(self.SIZES.values()):,} B sampled", proc.stdout.decode())
        text = out.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("\n") and "\r" not in text and not text.startswith("\ufeff"))
        data = json.loads(text)
        self.assertEqual(list(data), ["schema", "map_key", "wraps"])
        self.assertEqual((data["schema"], data["map_key"], len(data["wraps"])), (2, self.MAP, 1))
        wrap = data["wraps"][0]
        self.assertEqual(list(wrap), ["built_for", "sample", "files", "salt", "wrapped_key", "check"])
        self.assertEqual(wrap["built_for"], "Arena-1")
        self.assertEqual(wrap["sample"], {"block_size": self.BLOCK_SIZE, "blocks": self.BLOCKS})
        self.assertEqual([f["path"] for f in wrap["files"]], [f"EscapeFromTarkovArena_Data/{name}" for name in self.SOURCES])
        self.assertEqual([f["size"] for f in wrap["files"]], [self.SIZES[name] for name in self.SOURCES])
        for value in (wrap["salt"], wrap["wrapped_key"], wrap["check"]):
            self.assertRegex(value, r"^[0-9a-f]{64}$")
        # the store keeps the digest each file contributed (never shipped), equal to the Python reference of the sample
        key_store = json.loads((self.store / f"{self.MAP}.key").read_text(encoding="utf-8"))
        self.assertEqual(key_store["schema"], 2)
        self.assertEqual(key_store["wraps"][0]["scheme"], "sample-v2")
        digests = [sample_digest(f"EscapeFromTarkovArena_Data/{name}", self.source_path(name).read_bytes(), self.BLOCK_SIZE, self.BLOCKS)
                   for name in self.SOURCES]
        self.assertEqual([f["sample_sha256"] for f in key_store["wraps"][0]["files"]], digests)
        # no hash of an Arena file (whole or sampled), and not the content key, anywhere in the shipped file
        for name, digest in zip(self.SOURCES, digests):
            self.assertNotIn(hashlib.sha256(self.source_path(name).read_bytes()).hexdigest(), text)
            self.assertNotIn(digest, text)
        self.assertNotIn(key_store["k_map"], text)
        self.assertNotIn(wrap["wrapped_key"], key_store["k_map"])
        self.assertEqual(distribution.check_key_file_schema(out, self.MAP), None)  # the synthetic names follow the release rule

    def test_the_players_derivation_unlocks_the_store_key_and_every_defect_is_named(self):
        self.stage()
        self.assertIn("unlocks the store's content key", self.verify_keys().stdout.decode())
        self.assertIn("OK verify-keys", bundle_crypt.verify_keys(self.MAP, self.key_file(), self.store, arena_unverified=self.arena,
                                                                  built_for="Arena-1"))
        original = json.loads(self.key_file().read_text(encoding="utf-8"))

        def write(change, name="edited.json"):
            data = json.loads(json.dumps(original))
            change(data)
            path = self.tmp / name
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
            return path

        def refuse(path, fragment, key=None):
            return self.expect_fail("verify-keys", "--map-key", key or self.MAP, "--keys-file", path, "--key-store", self.store,
                             "--arena-unverified", self.arena, "--built-for", "Arena-1", fragment=fragment)

        # a wrong size entry (the player has another build of that file)
        refuse(write(lambda d: d["wraps"][0]["files"][0].update(size=d["wraps"][0]["files"][0]["size"] + 1)),
               "SizeDiffers: 'EscapeFromTarkovArena_Data/sharedassets2.assets.resS' is")
        # right sizes, another content: one digit of the check value, the salt, the sample parameters, or one flipped byte inside a sampled block
        refuse(write(lambda d: d["wraps"][0].update(check=("0" if d["wraps"][0]["check"][0] != "0" else "1") + d["wraps"][0]["check"][1:])),
               "ContentDiffers")
        refuse(write(lambda d: d["wraps"][0].update(salt="0" * 64)), "ContentDiffers")
        refuse(write(lambda d: d["wraps"][0]["sample"].update(blocks=5)), "ContentDiffers")
        for name, offset in (("sharedassets3.assets.resS", 100), ("sharedassets3.resource", 2_999), ("sharedassets10.assets.resS", 89_999)):
            self.flip(self.source_path(name), offset)
            refuse(self.key_file(), "ContentDiffers")
            self.flip(self.source_path(name), offset)
        self.verify_keys()
        # a byte between two sampled blocks is not part of the key (an update that touches only such bytes keeps the maps working)
        self.flip(self.source_path("sharedassets10.assets.resS"), self.gap_offset("sharedassets10.assets.resS"))
        self.verify_keys()
        self.flip(self.source_path("sharedassets10.assets.resS"), self.gap_offset("sharedassets10.assets.resS"))
        # a missing file, a file that grew
        saved = self.source_path("sharedassets10.assets.resS").read_bytes()
        self.source_path("sharedassets10.assets.resS").unlink()
        refuse(self.key_file(), "ArenaFileUnreadable: the file does not exist")
        self.write_source("sharedassets10.assets.resS", saved + b"x")
        refuse(self.key_file(), "SizeDiffers")
        self.write_source("sharedassets10.assets.resS", saved)
        self.verify_keys()
        # a key file of another map, a key file naming a file outside the installation, malformed files
        other = self.tool("encrypt", "--map-key", "arena_airpit", "--in", self.bundles["preset"], "--out", self.tmp / "ap.bundle",
                          "--key-store", self.store, "--create-key")
        self.assertIn("OK encrypt", other.stdout.decode())
        refuse(self.key_file(), "the key file is for 'arena_test', not for 'arena_airpit'", key="arena_airpit")
        refuse(write(lambda d: d["wraps"][0]["files"][0].update(path="../outside")), "is not a plain relative path")
        refuse(write(lambda d: d["wraps"][0]["files"][0].update(path="C:/Windows/notepad.exe")), "is not a plain relative path")
        refuse(write(lambda d: d.update(schema=1)), "unsupported key file schema 1")  # the retired level-file scheme
        refuse(write(lambda d: d.update(schema=3)), "unsupported key file schema 3")
        refuse(write(lambda d: d["wraps"][0]["sample"].update(blocks=1)), "sample blocks must be from 2")
        refuse(write(lambda d: d.update(wraps=[])), "lists no wraps")
        refuse(write(lambda d: d["wraps"][0].update(salt="zz")), "must be 64 hex digits")
        bad = self.tmp / "bad.json"
        bad.write_text("{", encoding="utf-8")
        refuse(bad, "KeyFileInvalid")
        refuse(self.tmp / "missing.json", "KeyFileMissing")
        # the store's key is required: a key file made with another store does not verify
        elsewhere = self.tmp / "store2"
        shutil.copytree(self.store, elsewhere)
        entry = json.loads((elsewhere / f"{self.MAP}.key").read_text(encoding="utf-8"))
        entry["k_map"] = "ab" * 32
        (elsewhere / f"{self.MAP}.key").write_text(json.dumps(entry), encoding="utf-8")
        self.expect_fail("verify-keys", "--map-key", self.MAP, "--keys-file", self.key_file(), "--key-store", elsewhere,
                  "--arena-unverified", self.arena, "--built-for", "Arena-1", fragment="not the one in the key store")

    def test_files_come_from_the_table_and_a_manifest_must_agree(self):
        out = self.tmp / "keys.json"
        base = ["keys", "--map-key", self.MAP, "--arena-unverified", self.arena, "--key-store", self.store, "--out", out, "--create-key"]
        manifest = self.tmp / "manifest.json"
        manifest.write_text(json.dumps({"source": {"scene_registry": [{"index": 3, "name": "B"}, {"index": 2, "name": "A"}, {"index": 10, "name": "C"},
                                                                       {"index": 7, "name": "D"}]}}), encoding="utf-8")
        self.tool(*base, "--manifest", manifest, "--sources", self.sources)
        self.tool(*base, "--levels", self.sources)  # the older name of --sources
        self.expect_fail(*base, "--manifest", manifest, code=2, fragment="--sources FILE")  # a manifest names scenes, not files
        manifest.write_text(json.dumps({"source": {"scene_registry": [{"index": 2}, {"index": 3}]}}), encoding="utf-8")
        self.expect_fail(*base, "--manifest", manifest, "--sources", self.sources, fragment="list different scenes")
        manifest.write_text(json.dumps({"source": {"scenes": []}}), encoding="utf-8")
        self.expect_fail(*base, "--manifest", manifest, "--sources", self.sources, fragment="no source.scene_registry")
        self.expect_fail(*base, code=2, fragment="--sources FILE")
        self.expect_fail(*base, "--sources", self.tmp / "nothing.json", fragment="file not found")
        original = json.loads(self.sources.read_text(encoding="utf-8"))

        def table(change, fragment):
            data = json.loads(json.dumps(original))
            change(data)
            self.sources.write_text(json.dumps(data), encoding="utf-8")
            self.expect_fail(*base, "--sources", self.sources, fragment=fragment)

        entries = lambda d: d["maps"][self.MAP]
        table(lambda d: entries(d).append({"index": 10, "scene": "dup", "files": []}), "scene 10 is listed twice")
        table(lambda d: entries(d).reverse(), "not in ascending index order")
        table(lambda d: entries(d)[0]["files"].append("sharedassets3.assets.resS"), "only sharedassets2.assets.resS and sharedassets2.resource belong to it")
        table(lambda d: entries(d)[0].update(files=["level2"]), "only sharedassets2.assets.resS")
        table(lambda d: entries(d)[0].update(files=["sharedassets2.assets"]), "only sharedassets2.assets.resS")
        table(lambda d: entries(d)[1].update(files=["sharedassets3.resource", "sharedassets3.assets.resS"]), ".assets.resS before .resource")
        table(lambda d: entries(d)[0].update(files=["sharedassets2.assets.resS", "sharedassets2.assets.resS"]), ".assets.resS before .resource")
        table(lambda d: entries(d)[0].pop("files"), "has no 'files' array")
        table(lambda d: d["maps"].update({self.MAP: [{"index": 2, "scene": "A", "files": []}]}), "lists no files for 'arena_test'")
        table(lambda d: entries(d).append({"index": 999, "scene": "X", "files": ["sharedassets999.assets.resS"]}),
              "'EscapeFromTarkovArena_Data/sharedassets999.assets.resS' is missing")
        table(lambda d: d.update(schema=1), "must have schema 2")
        table(lambda d: d.pop("sample"), "has no 'sample' object")
        table(lambda d: d["sample"].update(block_size=1000), "sample block_size must be a multiple of 4096")
        self.sources.write_text(json.dumps(original), encoding="utf-8")
        self.expect_fail("keys", "--map-key", "arena_nomap", "--arena-unverified", self.arena, "--key-store", self.store, "--out", out, "--create-key",
                  "--sources", self.sources, fragment="no entry for 'arena_nomap'")

    def test_the_installation_check_cannot_be_skipped_without_the_test_environment(self):
        out = self.tmp / "keys.json"
        args = ("keys", "--map-key", self.MAP, "--arena-unverified", self.arena, "--key-store", self.store, "--sources", self.sources,
                "--out", out, "--create-key")
        with patch.dict(os.environ):
            os.environ.pop("ARENAMAPPORT_TOOL_TEST")
            self.expect_fail(*args, code=2, fragment="needs ARENAMAPPORT_TOOL_TEST=1")
        os.environ["ARENAMAPPORT_TOOL_TEST"] = "0"
        self.expect_fail(*args, code=2, fragment="needs ARENAMAPPORT_TOOL_TEST=1")
        os.environ["ARENAMAPPORT_TOOL_TEST"] = "1"
        self.expect_fail("keys", "--map-key", self.MAP, "--arena-unverified", self.arena, "--arena", "auto", "--key-store", self.store,
                  "--sources", self.sources, "--out", out, code=2, fragment="exclude each other")
        self.expect_fail("keys", "--map-key", self.MAP, "--built-for", "x", "--key-store", self.store, "--sources", self.sources, "--out", out,
                  code=2, fragment="--built-for belongs to --arena-unverified")
        # an explicit folder is verified like the registry's: a synthetic one cannot pass the floors
        text = self.expect_fail("keys", "--map-key", self.MAP, "--arena", self.arena, "--key-store", self.store, "--sources", self.sources, "--out", out,
                         "--create-key", fragment="the Arena installation is not verified")
        self.assertNotIn("FAIL unexpected", text)
        self.assertFalse(out.exists())
        self.assertFalse(self.store.exists())  # no Arena, no key: a refused run leaves no store entry behind


class StageTests(FakeArenaCase):
    def test_stage_writes_three_encrypted_bundles_and_the_key_file_and_a_second_run_changes_nothing(self):
        proc = self.stage()
        text = proc.stdout.decode()
        self.assertIn("CREATED", text)
        self.assertIn("OK stage arena_test: 3 bundles encrypted (3 written), key file keys/arena_test.json: new wrap for Arena Arena-1", text)
        self.assertEqual(sorted(p.name for p in (self.plugin / "bundles").iterdir()),
                         [f"arena_test_{kind}.bundle" for kind in ("navmesh", "preset", "scenes")])
        self.assertEqual([p.name for p in (self.plugin / "keys").iterdir()], ["arena_test.json"])
        for kind, source in self.bundles.items():
            staged = self.plugin / "bundles" / source.name
            self.assertEqual(staged.read_bytes()[:4], b"AMPB")
            self.assertEqual(bundle_crypt.read_range(staged, 0, 8, self.store), b"UnityFS\0")
            self.assertEqual(bundle_crypt.plain_sha256(staged, self.store)[0], hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(bundle_crypt.inspect(staged, key_store=self.store, verify_chunks=True)["map_key"], "arena_test")
            bundle_crypt.verify("arena_test", source, staged, self.store)
        self.verify_keys()
        # a player holding the same Arena files derives the key from the SHIPPED file alone and opens every bundle
        for source in self.bundles.values():
            staged = self.plugin / "bundles" / source.name
            self.tool("read-range", "--in", staged, "--offset", 0, "--length", 8, "--keys-file", self.key_file(), "--arena-unverified", self.arena,
                      "--built-for", "Arena-1", "--out", self.tmp / "head.bin")
            self.assertEqual((self.tmp / "head.bin").read_bytes(), b"UnityFS\0")
        store_before = (self.store / "arena_test.key").read_bytes()
        before = self.snapshot()
        text = self.stage().stdout.decode()
        self.assertIn("3 bundles encrypted (0 written)", text)
        self.assertIn("(unchanged)", text)
        self.assertNotIn("CREATED", text)
        self.assertEqual(self.snapshot(), before)  # identical bytes AND untouched files
        self.assertEqual((self.store / "arena_test.key").read_bytes(), store_before)
        self.assertEqual(len(before), 4)

    def test_staging_into_a_dist_that_holds_the_old_plaintext_copies_replaces_them(self):
        (self.plugin / "bundles").mkdir(parents=True)
        for source in self.bundles.values():
            shutil.copy(source, self.plugin / "bundles" / source.name)
        self.stage()
        self.assertTrue(all(p.read_bytes()[:4] == b"AMPB" for p in (self.plugin / "bundles").iterdir()))

    def test_a_second_arena_build_adds_a_wrap_and_leaves_the_bundles_unchanged(self):
        self.stage()
        before = self.snapshot()
        first = json.loads(self.key_file().read_text(encoding="utf-8"))
        original = {name: self.source_path(name).read_bytes() for name in self.SOURCES}
        # the Arena is updated: other content (and size) in one resource file, another version
        self.write_source("sharedassets3.assets.resS", original["sharedassets3.assets.resS"] + b"patched by the next Arena build")
        self.tool("verify-keys", "--map-key", self.MAP, "--keys-file", self.key_file(), "--key-store", self.store,
                  "--arena-unverified", self.arena, "--built-for", "Arena-2", expect=1)
        text = self.stage(built_for="Arena-2").stdout.decode()
        self.assertIn("new wrap for Arena Arena-2, 2 wrap(s) in the file (written)", text)
        after = self.snapshot()
        for name in before:
            if name.startswith("bundles/"):
                self.assertEqual(after[name], before[name], name)  # nothing re-encrypted, nothing touched
        self.assertNotEqual(after["keys/arena_test.json"], before["keys/arena_test.json"])
        data = json.loads(self.key_file().read_text(encoding="utf-8"))
        self.assertEqual([w["built_for"] for w in data["wraps"]], ["Arena-1", "Arena-2"])
        self.assertEqual(data["wraps"][0], first["wraps"][0])  # the first wrap is carried over untouched
        # the same shipped file opens against BOTH Arena builds
        self.assertIn("wrap 1 (built for Arena-2)", self.verify_keys("Arena-2").stdout.decode())
        for name, data_ in original.items():
            self.write_source(name, data_)
        self.assertIn("wrap 0 (built for Arena-1)", self.verify_keys("Arena-1").stdout.decode())
        # and restaging the old Arena again adds nothing
        self.assertIn("2 wrap(s) in the file (unchanged)", self.stage().stdout.decode())

    def test_a_hotfix_with_the_same_sizes_and_version_adds_a_wrap_too(self):
        self.stage()
        self.flip(self.source_path("sharedassets2.assets.resS"), 500)  # inside the first sampled block
        self.tool("verify-keys", "--map-key", self.MAP, "--keys-file", self.key_file(), "--key-store", self.store,
                  "--arena-unverified", self.arena, "--built-for", "Arena-1", expect=1)
        self.assertIn("2 wrap(s) in the file", self.stage().stdout.decode())
        self.assertIn("wrap 1", self.verify_keys().stdout.decode())
        self.flip(self.source_path("sharedassets2.assets.resS"), 500)
        self.assertIn("wrap 0", self.verify_keys().stdout.decode())

    def test_a_hotfix_that_leaves_the_sampled_bytes_alone_needs_no_new_wrap(self):
        self.stage()
        before = self.snapshot()
        self.flip(self.source_path("sharedassets2.assets.resS"), self.gap_offset("sharedassets2.assets.resS"))
        self.assertIn("wrap 0", self.verify_keys().stdout.decode())
        self.assertIn("1 wrap(s) in the file (unchanged)", self.stage().stdout.decode())
        self.assertEqual(self.snapshot(), before)

    def test_a_store_of_the_retired_level_file_scheme_keeps_its_key_and_its_wraps_and_ships_only_the_new_wrap(self):
        # a schema 1 store as the 2026-10-19 build wrote it: the content key and one wrap over whole level files
        self.store.mkdir()
        k_map = "5a" * 32
        retired = {"built_for": "0.6.1.0.48206", "files": [{"path": "EscapeFromTarkovArena_Data/level41", "size": 18935904, "sha256": "ab" * 32}],
                   "salt": "01" * 32, "wrapped_key": "02" * 32, "check": "03" * 32}
        (self.store / f"{self.MAP}.key").write_text(json.dumps({"schema": 1, "map_key": self.MAP, "k_map": k_map, "created_utc": "2026-10-19T20:56:00Z",
                                                                "wraps": [retired]}, indent=2), encoding="utf-8")
        text = self.stage(create=False).stdout.decode()
        self.assertNotIn("CREATED", text)
        self.assertIn("new wrap for Arena Arena-1, 1 wrap(s) in the file (written) and 1 retired level-file wrap(s) kept in the store", text)
        store = json.loads((self.store / f"{self.MAP}.key").read_text(encoding="utf-8"))
        self.assertEqual((store["schema"], store["k_map"], store["created_utc"]), (2, k_map, "2026-10-19T20:56:00Z"))
        self.assertEqual(len(store["wraps"]), 2)
        self.assertEqual(store["wraps"][0], {"scheme": "level-files-v1", **retired})  # kept as it was, the scheme named in front
        self.assertEqual(store["wraps"][1]["scheme"], "sample-v2")
        shipped = json.loads(self.key_file().read_text(encoding="utf-8"))
        self.assertEqual(len(shipped["wraps"]), 1)
        self.assertNotIn("level41", self.key_file().read_text(encoding="utf-8"))
        self.verify_keys()
        # restaging changes nothing, and the retired wrap stays
        store_bytes = (self.store / f"{self.MAP}.key").read_bytes()
        self.assertIn("1 wrap(s) in the file (unchanged) and 1 retired level-file wrap(s) kept in the store", self.stage(create=False).stdout.decode())
        self.assertEqual((self.store / f"{self.MAP}.key").read_bytes(), store_bytes)
        # a wrap of an unknown scheme is refused, not dropped
        broken = json.loads(store_bytes)
        broken["wraps"][0]["scheme"] = "level-files-v0"
        (self.store / f"{self.MAP}.key").write_text(json.dumps(broken), encoding="utf-8")
        self.expect_fail("verify-keys", "--map-key", self.MAP, "--keys-file", self.key_file(), "--key-store", self.store,
                         "--arena-unverified", self.arena, "--built-for", "Arena-1", fragment="unknown scheme 'level-files-v0'")

    def test_a_lost_key_store_is_never_recreated_silently(self):
        self.stage()
        shutil.rmtree(self.store)
        text = self.expect_fail("stage", "--map-key", self.MAP, *sum((["--bundle", b] for b in self.bundles.values()), []), "--out-dir", self.plugin,
                         "--key-store", self.store, "--sources", self.sources, "--arena-unverified", self.arena, "--built-for", "Arena-1",
                         fragment="no content key for 'arena_test'")
        self.assertIn("restored from its backup", text)

    def test_a_store_kept_across_builds_gives_the_same_bundles_for_the_same_inputs(self):
        self.stage()
        first = self.snapshot()
        shutil.rmtree(self.plugin)
        self.stage()
        again = self.snapshot()
        self.assertEqual({k: v[0] for k, v in again.items()}, {k: v[0] for k, v in first.items()})

    def test_the_grass_pack_of_a_map_is_staged_encrypted_like_its_bundles(self):
        # 2026-11-21 (native grass, stage 2): <map key>_grass.bundle is the project's own pack (magic AMGP, not a Unity AssetBundle); the stage command encrypts it with the map's key
        # like the three Unity bundles, and the tool does not look at what the plaintext is
        grass = self.tmp / "build" / f"{self.MAP}_grass.bundle"
        grass.write_bytes(b"AMGP" + random_bytes(77, 150_000))
        bundles = [*self.bundles.values(), grass]
        self.stage(bundles=bundles)
        staged = self.plugin / "bundles" / grass.name
        self.assertEqual(staged.read_bytes()[:4], b"AMPB")
        self.assertEqual(sorted(p.name for p in (self.plugin / "bundles").iterdir()),
                         sorted([b.name for b in bundles]))
        out = self.tmp / "grass.decrypted"
        self.tool("decrypt", "--in", staged, "--out", out, "--key-store", self.store)
        self.assertEqual(out.read_bytes(), grass.read_bytes())
        # deterministic like the others: the same inputs and key give the same bytes
        first = {k: v[0] for k, v in self.snapshot().items()}
        shutil.rmtree(self.plugin)
        self.stage(create=False, bundles=bundles)
        self.assertEqual({k: v[0] for k, v in self.snapshot().items()}, first)
        # a grass pack of another map is not a bundle of this one, and no other suffix is accepted
        stray = self.plain("arena_other_grass.bundle", 5000, folder=self.tmp / "strays")
        self.expect_fail("stage", "--map-key", self.MAP, "--bundle", stray, "--out-dir", self.plugin, "--key-store", self.store, "--sources", self.sources,
                         "--arena-unverified", self.arena, fragment="is not a bundle of 'arena_test'")
        for name in (f"{self.MAP}_grass2.bundle", f"{self.MAP}_Grass.bundle", f"{self.MAP}_grass.bundle.bak", f"x{self.MAP}_grass.bundle"):
            self.expect_fail("stage", "--map-key", self.MAP, "--bundle", self.plain(name, 5000, folder=self.tmp / "strays"), "--out-dir", self.plugin,
                             "--key-store", self.store, "--sources", self.sources, "--arena-unverified", self.arena, fragment="is not a bundle of")

    def test_stage_refuses_what_is_not_a_bundle_of_the_map(self):
        stray = self.plain("arena_other_scenes.bundle", 5000)
        self.expect_fail("stage", "--map-key", self.MAP, "--bundle", stray, "--out-dir", self.plugin, "--key-store", self.store, "--sources", self.sources,
                  "--arena-unverified", self.arena, "--create-key", fragment="is not a bundle of 'arena_test'")
        for name in ("arena_test_other.bundle", "arena_test_scenes.bundle.bak", "xarena_test_scenes.bundle", "arena_test_scenes.BUNDLE"):
            self.expect_fail("stage", "--map-key", self.MAP, "--bundle", self.plain(name, 5000, folder=self.tmp / "strays"), "--out-dir", self.plugin,
                             "--key-store", self.store,
                      "--sources", self.sources, "--arena-unverified", self.arena, "--create-key", fragment="is not a bundle of")
        self.expect_fail("stage", "--map-key", self.MAP, "--bundle", self.bundles["scenes"], "--bundle", self.bundles["scenes"], "--out-dir", self.plugin,
                  "--key-store", self.store, "--sources", self.sources, "--arena-unverified", self.arena, code=2, fragment="listed twice")
        self.expect_fail("stage", "--map-key", self.MAP, "--bundle", self.tmp / "missing" / "arena_test_scenes.bundle", "--out-dir", self.plugin,
                         "--key-store", self.store,
                  "--sources", self.sources, "--arena-unverified", self.arena, "--create-key", fragment="file not found")
        self.expect_fail("stage", "--map-key", self.MAP, "--out-dir", self.plugin, "--key-store", self.store, "--sources", self.sources,
                  "--arena-unverified", self.arena, code=2, fragment="--bundle")
        self.assertFalse(self.plugin.exists())
        self.assertFalse(self.store.exists())  # nothing was created by a refused stage

    def test_a_plaintext_input_that_is_an_ampb_container_is_refused(self):
        self.stage()
        staged = self.plugin / "bundles" / self.bundles["preset"].name
        self.expect_fail("stage", "--map-key", self.MAP, "--bundle", staged, "--out-dir", self.tmp / "again", "--key-store", self.store,
                  "--sources", self.sources, "--arena-unverified", self.arena, fragment="already an AMPB container")

    def test_two_maps_keep_separate_keys(self):
        self.stage()
        other = {kind: self.plain(f"arena_airpit_{kind}.bundle", 9_000 + n, seed=50 + n, folder=self.tmp / "build2")
                 for n, kind in enumerate(("scenes", "navmesh", "preset"))}
        self.stage(key="arena_airpit", bundles=other.values())
        keys = {k: json.loads((self.store / f"{k}.key").read_text(encoding="utf-8"))["k_map"] for k in (self.MAP, "arena_airpit")}
        self.assertNotEqual(*keys.values())
        self.assertEqual(sorted(p.name for p in (self.plugin / "keys").iterdir()), ["arena_airpit.json", "arena_test.json"])
        # a bundle of one map is not opened by the key of the other (the container names its own map)
        copied = self.tmp / "swap_store"
        copied.mkdir()
        shutil.copy(self.store / f"{self.MAP}.key", copied / "arena_airpit.key")
        swapped = json.loads((copied / "arena_airpit.key").read_text(encoding="utf-8"))
        swapped["map_key"] = "arena_airpit"
        (copied / "arena_airpit.key").write_text(json.dumps(swapped), encoding="utf-8")
        self.expect_fail("inspect", "--in", self.plugin / "bundles" / "arena_airpit_scenes.bundle", "--key-store", copied, fragment="HeaderAuth")
        self.verify_keys(key="arena_airpit")


class ValidatorsWithTheRealToolTests(FakeArenaCase):
    """The Python validators and the packer on real AMPB containers made by the tool (the stubbed unit tests are in
    test_validate_distribution.py and test_release_zips.py)."""

    def staged(self):
        self.stage()
        return self.plugin / "bundles"

    def test_validate_bundle_names_reads_an_encrypted_bundle_like_the_plain_one(self):
        names = ["CAB-0123456789abcdef", "BuildPlayer-Arena_Test.sharedAssets", "BuildPlayer-Arena_Test"]
        for at_end in (False, True):
            for fmt in (6, 7, 8):
                with self.subTest(at_end=at_end, fmt=fmt):
                    plain = self.tmp / f"{self.MAP}_scenes.bundle"
                    plain.write_bytes(synthetic_unityfs(names, at_end=at_end, fmt=fmt))
                    shutil.rmtree(self.plugin, ignore_errors=True)
                    self.stage(bundles=[plain])
                    staged = self.plugin / "bundles" / plain.name
                    self.assertEqual(bundle_names.read_directory_names(plain), names)
                    self.assertEqual(bundle_names.read_directory_names(staged, self.store), names)
                    self.assertEqual(bundle_names.read_directory_names_checked(staged, self.store), names)
        # a duplicate across containers is found through the tool, exactly as for plain files
        other = self.tmp / "arena_airpit_scenes.bundle"
        other.write_bytes(synthetic_unityfs(["CAB-0123456789abcdef", "unique"]))
        self.stage(key="arena_airpit", bundles=[other], built_for="Arena-1")
        failures = bundle_names.check_unique_names([self.plugin / "bundles" / "arena_test_scenes.bundle", self.plugin / "bundles" / "arena_airpit_scenes.bundle"],
                                                   self.store)
        self.assertEqual(len(failures), 1)
        self.assertIn("'CAB-0123456789abcdef'", failures[0])

    def test_the_reader_reads_only_the_header_and_the_blocks_info(self):
        plain = self.tmp / f"{self.MAP}_scenes.bundle"
        plain.write_bytes(synthetic_unityfs(["CAB-a", "CAB-b"], at_end=True, data_size=3 * MIB))
        self.stage(bundles=[plain])
        staged = self.plugin / "bundles" / plain.name
        reads = []
        real = bundle_crypt.read_range

        def spy(path, offset, length, **kwargs):
            reads.append((offset, length))
            return real(path, offset, length, **kwargs)

        with patch.object(bundle_names.bundle_crypt, "read_range", spy):
            self.assertEqual(bundle_names.read_directory_names(staged, self.store), ["CAB-a", "CAB-b"])
        self.assertEqual(len(reads), 2)
        self.assertEqual(reads[0], (0, 64))
        self.assertLess(reads[1][1], 200)  # the blocks-info blob: far smaller than the 3 MiB of data
        self.assertLess(reads[1][0], 0)    # counted from the end: BlocksInfoAtTheEnd

    def test_the_block_table_check_reads_an_encrypted_bundle_through_the_tool(self):
        """tools/validate/validate_bundle_blocks.py on a real AMPB container: the defective block (a valid LZ4 stream as long as its
        content) is found in the plaintext the tool serves, the repaired bundle passes, and only the header and the table are read."""
        data, stream = equal_size_chunk(600)
        pieces = [stored(b"head" * 50), (stream, 600, 3), packed(b"tail " * 4000), stored(random_bytes(7, 2 * MIB))]
        plain = self.tmp / f"{self.MAP}_scenes.bundle"
        plain.write_bytes(build_unityfs(pieces))
        self.stage(bundles=[plain])
        staged = self.plugin / "bundles" / plain.name
        reads = []
        real = bundle_crypt.read_range

        def spy(path, offset, length, **kwargs):
            reads.append((offset, length))
            return real(path, offset, length, **kwargs)

        with patch.object(bundle_blocks.bundle_crypt, "read_range", spy):
            report = bundle_blocks.check_bundle(staged, key_store=self.store)
        self.assertEqual(len(report.problems), 1, report.problems)
        self.assertIn("block 1 of 4: lz4hc flag 0x3, csize 600 >= usize 600", report.problems[0])
        self.assertEqual(len(reads), 2)
        self.assertEqual(reads[0], (0, fix_stored_blocks.HEADER_PROBE))
        self.assertLess(reads[1][1], 400)          # the table only: far smaller than the 2 MiB of data
        # the repaired plaintext, staged again, passes
        fix_stored_blocks.repair_file(plain)
        shutil.rmtree(self.plugin, ignore_errors=True)
        self.stage(bundles=[plain])
        self.assertEqual(bundle_blocks.check_bundle(staged, key_store=self.store).problems, [])
        # and the same through validate_distribution's own function
        with self.assertRaisesRegex(ValueError, "Bundle arena_test_scenes.bundle fails the block table check: cannot be read through the BundleCrypt tool"):
            distribution.validate_block_tables(self.plugin / "bundles", [self.MAP], self.tmp / "no-store")

    @unittest.skipUnless((REPO / "work/build/preset/arena_bowl_preset.bundle").is_file(), "work/build/preset/arena_bowl_preset.bundle is not built here")
    def test_the_unitypy_fallback_decrypts_to_a_temporary_file_and_removes_it(self):
        real = REPO / "work/build/preset/arena_bowl_preset.bundle"
        plain = self.tmp / "arena_test_preset.bundle"
        shutil.copy(real, plain)
        self.stage(bundles=[plain])
        staged = self.plugin / "bundles" / plain.name
        expected = bundle_names.read_directory_names(real)
        scratch = self.tmp / "work-tmp"
        with patch.object(bundle_names, "TMP_DIR", scratch), \
                patch.object(bundle_names, "read_directory_names", side_effect=NotImplementedError("forced fast-parse failure")):
            self.assertEqual(bundle_names.read_directory_names_checked(staged, self.store), expected)
        self.assertEqual(list(scratch.iterdir()), [])  # the decrypted copy is gone

    def test_a_container_that_cannot_be_read_is_an_actionable_failure_not_a_fallback(self):
        self.stage()
        staged = self.plugin / "bundles" / "arena_test_navmesh.bundle"
        with self.assertRaises(SystemExit) as caught, patch.object(sys, "stderr") as stderr:
            bundle_names.read_directory_names_checked(staged, self.tmp / "no-store")
        self.assertEqual(caught.exception.code, 1)
        printed = "".join(call.args[0] for call in stderr.write.call_args_list)
        self.assertIn("cannot be read through the BundleCrypt tool", printed)
        self.assertIn("no content key for 'arena_test'", printed)

    def test_the_distribution_checks_accept_the_staged_files_and_name_every_defect(self):
        bundles = self.staged()
        keys = [self.MAP]
        distribution.validate_encrypted_bundles(bundles, keys, self.store)
        distribution.validate_key_files(self.plugin, keys, self.store, arena_unverified=self.arena)
        distribution.validate_no_plaintext_unityfs(self.plugin)
        distribution.validate_not_spike_build(bundles, self.store)

        # a bundle damaged in transit
        scenes = bundles / "arena_test_scenes.bundle"
        original = scenes.read_bytes()
        payload = bundle_crypt.inspect(scenes, key_store=False)["payload_offset"]
        self.flip(scenes, payload + MIB + 3)
        with self.assertRaisesRegex(ValueError, "Bundle arena_test_scenes.bundle failed inspection: FAIL ChunkIntegrity: chunk 1"):
            distribution.validate_encrypted_bundles(bundles, keys, self.store)
        scenes.write_bytes(original)
        # a plaintext bundle, a container of another map under this name, a key store without the key
        scenes.write_bytes(self.bundles["scenes"].read_bytes())
        with self.assertRaisesRegex(ValueError, "Plaintext bundle in dist .*: arena_test_scenes.bundle"):
            distribution.validate_encrypted_bundles(bundles, keys, self.store)
        self.assertRaisesRegex(ValueError, "Plaintext UnityFS file in dist: bundles/arena_test_scenes.bundle",
                               distribution.validate_no_plaintext_unityfs, self.plugin)
        scenes.write_bytes(original)
        airpit = self.tmp / "arena_airpit_scenes.bundle"
        airpit.write_bytes(self.bundles["scenes"].read_bytes())
        self.stage(key="arena_airpit", bundles=[airpit], out_dir=self.tmp / "plugin2")
        shutil.copy(self.tmp / "plugin2" / "bundles" / "arena_airpit_scenes.bundle", bundles / "arena_test_navmesh.bundle")
        with self.assertRaisesRegex(ValueError, "Bundle arena_test_navmesh.bundle belongs to map 'arena_airpit', not 'arena_test'"):
            distribution.validate_encrypted_bundles(bundles, keys, self.store)
        self.stage()  # restores the navmesh bundle
        distribution.validate_encrypted_bundles(bundles, keys, self.store)
        with self.assertRaisesRegex(ValueError, "failed inspection: FAIL there is no content key for 'arena_test'"):
            distribution.validate_encrypted_bundles(bundles, keys, self.tmp / "empty-store")

        # the key file: a wrong size entry and a flipped byte inside the sample do not unlock
        key_path = self.key_file()
        good = key_path.read_bytes()
        data = json.loads(good)
        data["wraps"][0]["files"][1]["size"] += 1
        key_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        with self.assertRaisesRegex(ValueError, "Key file arena_test.json does not unlock: .*SizeDiffers: 'EscapeFromTarkovArena_Data/sharedassets3.assets.resS'"):
            distribution.validate_key_files(self.plugin, keys, self.store, arena_unverified=self.arena)
        key_path.write_bytes(good)
        self.flip(self.source_path("sharedassets10.assets.resS"), 9)
        with self.assertRaisesRegex(ValueError, "does not unlock: .*ContentDiffers"):
            distribution.validate_key_files(self.plugin, keys, self.store, arena_unverified=self.arena)
        self.flip(self.source_path("sharedassets10.assets.resS"), 9)
        distribution.validate_key_files(self.plugin, keys, self.store, arena_unverified=self.arena)
        (self.plugin / "keys" / "arena_other.json").write_bytes(good)
        with self.assertRaisesRegex(ValueError, "Key file set mismatch: missing=\\[\\] unexpected=\\['arena_other.json'\\]"):
            distribution.validate_key_files(self.plugin, keys, self.store, arena_unverified=self.arena)

    def test_the_spike_check_decrypts_only_when_the_plaintext_length_matches(self):
        bundles = self.staged()
        airpit = self.tmp / "arena_airpit_navmesh.bundle"
        airpit.write_bytes(b"UnityFS\0" + random_bytes(77, 5_000))
        self.stage(key="arena_airpit", bundles=[airpit])
        staged = bundles / airpit.name
        digest = hashlib.sha256(airpit.read_bytes()).hexdigest()
        stale = {airpit.name: (airpit.stat().st_size, digest)}
        with patch.object(distribution, "STALE_SPIKE_BUNDLES", stale):
            with self.assertRaisesRegex(ValueError, "Stale AirPit bundle: arena_airpit_navmesh.bundle"):
                distribution.validate_not_spike_build(bundles, self.store)
        with patch.object(distribution, "STALE_SPIKE_BUNDLES", {airpit.name: (airpit.stat().st_size, "0" * 64)}):
            distribution.validate_not_spike_build(bundles, self.store)  # same length, another digest: a rebuilt bundle
        with patch.object(distribution, "STALE_SPIKE_BUNDLES", {airpit.name: (airpit.stat().st_size + 1, digest)}):
            distribution.validate_not_spike_build(bundles, self.store)  # another length: not even hashed
        # the ENCRYPTED size is never compared: it differs from the recorded plaintext size by the container overhead
        self.assertNotEqual(staged.stat().st_size, airpit.stat().st_size)

    def test_the_packer_accepts_a_real_container_and_refuses_the_plaintext(self):
        bundles = self.staged()
        scenes = release.DistFile("BepInEx/plugins/maschine-ArenaMapPort/bundles/arena_test_scenes.bundle", bundles / "arena_test_scenes.bundle", 1)
        release.require_encrypted_bundle(scenes)
        plain = release.DistFile(scenes.rel, self.bundles["scenes"], 1)
        with self.assertRaisesRegex(release.PackagingError, "plaintext bundle in dist"):
            release.require_encrypted_bundle(plain)
        self.assertTrue(release.BUNDLE_ENTRY_RE.fullmatch("BepInEx/plugins/maschine-ArenaMapPort/bundles/arena_bowl_scenes.bundle"))
        self.assertIsNone(release.BUNDLE_ENTRY_RE.fullmatch("BepInEx/plugins/maschine-ArenaMapPort/bundles/arena_bowl_scenes.bundle.bak"))


class KeySourcesTests(unittest.TestCase):
    """tools/bundle/key-sources.json names the scenes of each map and the raw resource streams of those scenes its key depends on
    (docs/PLAN-ENCRYPTION.md section 6). The scenes are pinned against the tracked extractor tables and extraction plans always and against the
    extraction manifests when they are present; the files and their sizes against the installed Arena when there is one."""

    # files and listed bytes per map on Arena 0.6.1.0.48206 (2026-10-20)
    LISTED = {"arena_equator": (3, 218_007_984), "arena_bay5": (8, 358_204_848), "arena_airpit": (7, 603_532_272), "arena_bowl": (8, 754_464_336),
              "arena_iceberg": (4, 560_470_032),
              # Autoservice (PLAN-AUTOSERVICE item 5, 2026-11-08): measured on 0.6.2.0.48473, the three streams are byte-size-identical on 0.6.1
              "arena_autoservice": (3, 464_942_688),
              # Yard (PLAN-YARD item 7, 2026-11-20): measured on 0.6.2.0.48473 (sharedassets72 + 74 + 310, no .resource), sizes only
              "arena_yard": (3, 639_778_432),
              # Prison (release 1.0.0 Phase A, 2026-11-28): measured on 0.6.2.0.48473 (sharedassets98 + 100 + 102 + 103, no .resource), sizes only
              "arena_prison": (4, 682_664_032),
              # Railway Station (release 1.0.0 Phase A, 2026-11-28): measured on 0.6.2.0.48473 (sharedassets156 + 158 + 159 + 161, no .resource), sizes only
              "arena_railwaystation": (4, 345_816_576)}
    # maps with a row but not yet in the released set (their package or their promotion is pending); a map leaves this set when it joins RELEASE_MAP_KEYS
    # (Autoservice left it at its promotion, PLAN-AUTOSERVICE item 12, 2026-11-11; the set is empty and stays as the place for the next map's row)
    # Yard (PLAN-YARD item 7) left it at its promotion (item 15, 2026-11-21): the key-source row stays, no content key exists until item 17
    # Railway Station (release 1.0.0 Phase A) is pending until its lock-step promotion: the row exists, the map is Catalog-only; it leaves this tuple then
    # Prison (release 1.0.0 Phase A) is pending until the same lock-step promotion
    PENDING_MAPS: tuple = ("arena_prison", "arena_railwaystation")
    # maps whose accepted package carries more scenes than the key lists (the script, sound, ai and culling roles of the plan): the key scenes must be in it
    ROLE_SCENE_MAPS = ("arena_autoservice", "arena_yard", "arena_prison", "arena_railwaystation")

    @classmethod
    def setUpClass(cls):
        cls.table = json.loads(KEY_SOURCES.read_text(encoding="utf-8"))

    @staticmethod
    def literal_assignment(path, name):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else None
            if isinstance(target, ast.Name) and target.id == name:
                return ast.literal_eval(node.value)
        raise AssertionError(f"{name} not found in {path}")

    def entries(self, key):
        return {e["index"]: e["scene"] for e in self.table["maps"][key]}

    def test_the_table_is_well_formed_and_lists_exactly_the_released_maps(self):
        from validate_map_descriptors import RELEASE_MAP_KEYS
        self.assertEqual(self.table["schema"], 2)
        self.assertEqual(list(self.table), ["schema", "arena_build", "note", "sample", "maps"])
        self.assertEqual(self.table["sample"], {"block_size": 65536, "blocks": 16})
        # exactly the released maps plus the pending ones (a row lands before the promotion, as Iceberg's did in PLAN-ICEBERG item 6)
        self.assertEqual(sorted(self.table["maps"]), sorted(list(RELEASE_MAP_KEYS) + list(self.PENDING_MAPS)))
        self.assertFalse(set(self.PENDING_MAPS) & set(RELEASE_MAP_KEYS), "a promoted map leaves PENDING_MAPS")
        self.assertEqual(sorted(self.LISTED), sorted(self.table["maps"]))
        text = KEY_SOURCES.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"[0-9a-f]{40,}")  # indices and names only, never a hash
        for key, entries in self.table["maps"].items():
            with self.subTest(key=key):
                indices = [e["index"] for e in entries]
                self.assertEqual(indices, sorted(set(indices)), "ascending and unique")
                self.assertTrue(all(isinstance(i, int) and 0 < i < 10_000 for i in indices))
                self.assertTrue(all(set(e) == {"index", "scene", "files"} and e["scene"].startswith("Arena_") for e in entries))
                for e in entries:
                    allowed = [f"sharedassets{e['index']}.assets.resS", f"sharedassets{e['index']}.resource"]
                    self.assertEqual(e["files"], [name for name in allowed if name in e["files"]], f"scene {e['index']}: its own streams, .assets.resS first")
                self.assertEqual(sum(len(e["files"]) for e in entries), self.LISTED[key][0])

    def test_equator_and_bay5_match_their_extractor_tables(self):
        equator = self.literal_assignment(REPO / "tools/extract/extract_equator.py", "SCENE_REGISTRY")
        bay5 = self.literal_assignment(REPO / "tools/extract/extract_bay5.py", "BAY5_SCENE_NAMES")
        self.assertEqual(self.entries("arena_equator"), equator)
        self.assertEqual(self.entries("arena_bay5"), bay5)

    def test_airpit_bowl_and_iceberg_match_their_extraction_plans(self):
        for key, plan_name in (("arena_airpit", "airpit"), ("arena_bowl", "bowl"), ("arena_iceberg", "iceberg"),
                              ("arena_autoservice", "autoservice"), ("arena_yard", "yard"), ("arena_prison", "prison"), ("arena_railwaystation", "railwaystation")):
            plan = json.loads((REPO / "tools/extract/plans" / f"{plan_name}.json").read_text(encoding="utf-8"))
            planned = {e["index"]: e["name"] for e in plan["scenes"] + plan["anchor_scenes"]}
            with self.subTest(key=key):
                self.assertEqual(self.entries(key), planned)

    def test_the_accepted_manifests_agree_when_they_are_present(self):
        packages = {"arena_equator": "equator-native-v5", "arena_bay5": "bay5-native-v5", "arena_airpit": "airpit-native-v10", "arena_bowl": "bowl-native-v2",
                    "arena_iceberg": "iceberg-native-v2",
                    # the accepted package of Phase A (v2 adds the ambient-audio export); a missing manifest is skipped like every other map's
                    "arena_autoservice": "autoservice-native-v2",
                    # no accepted package yet (PLAN-YARD items 5 and 6: v1, then v2 with the audio export); a missing manifest is skipped
                    "arena_yard": "yard-native-v2",
                    # the accepted package of Phase A (v2 adds the ambient-audio export; v1 is superseded); a missing manifest is skipped
                    "arena_prison": "prison-native-v2",
                    # the accepted package of Phase A (v2 adds the ambient-audio export; v1 is superseded); a missing manifest is skipped
                    "arena_railwaystation": "railwaystation-native-v2"}
        checked = 0
        for key, package in packages.items():
            path = REPO / "work/extract" / package / "manifest.json"
            if not path.is_file():
                continue
            manifest = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(key=key):
                registry = manifest["source"].get("scene_registry")
                if key in self.ROLE_SCENE_MAPS:  # the package carries more scenes than the key lists (script, sound, ai, culling roles): the key scenes must be in it
                    self.assertEqual({i: n for i, n in self.entries(key).items()},
                                     {e["index"]: e["name"] for e in registry if e["index"] in self.entries(key)})
                elif registry is not None:
                    self.assertEqual({e["index"]: e["name"] for e in registry}, self.entries(key))
                else:  # Equator and Bay5 name their scenes only
                    self.assertEqual(sorted(manifest["scenes"]), sorted(self.entries(key).values()))
                checked += 1
        if not checked:
            self.skipTest("no accepted extraction package under work/extract")

    @unittest.skipUnless((REAL_ARENA / "EscapeFromTarkovArena_Data").is_dir(), "no Arena installation here")
    def test_the_installed_arena_has_exactly_the_listed_resource_streams(self):
        data = REAL_ARENA / "EscapeFromTarkovArena_Data"
        installed = json.loads((REAL_ARENA / "ConsistencyInfo").read_text(encoding="utf-8")).get("Version")
        for key, entries in self.table["maps"].items():
            listed = 0
            for entry in entries:
                with self.subTest(key=key, scene=entry["index"]):
                    self.assertTrue((data / f"level{entry['index']}").is_file(), f"level{entry['index']} is missing: the scene indices may have shifted")
                    present = [name for name in (f"sharedassets{entry['index']}.assets.resS", f"sharedassets{entry['index']}.resource")
                               if (data / name).is_file()]
                    self.assertEqual(entry["files"], present, "the table must name exactly the resource streams this Arena build has")
                    listed += sum((data / name).stat().st_size for name in present)
            # the sizes are measured on 0.6.1 and re-checked on 0.6.2 (the resource streams are byte-size-identical across the hotfix)
            if installed == self.table["arena_build"] or str(installed).startswith("0.6.2."):
                with self.subTest(key=key):
                    self.assertEqual(listed, self.LISTED[key][1])


class BuildWiringTests(unittest.TestCase):
    """Source-level guards on the project files that wire the tool in (the staging itself is exercised by the build)."""

    def test_the_tool_links_the_shared_crypto_sources_and_uses_no_package(self):
        text = (REPO / "tools/bundle/ArenaMapPort.BundleCrypt/ArenaMapPort.BundleCrypt.csproj").read_text(encoding="utf-8")
        self.assertIn(r'<Compile Include="..\..\..\ArenaMapPort.Crypto\*.cs"', text)
        self.assertIn(r'<Compile Include="..\..\..\ArenaMapPort.Shared\ArenaInstallation.cs"', text)
        # ArenaInstallation.cs names ArenaInstallCause, which lives in the status contract (map notices, 2026-10-22)
        self.assertIn(r'<Compile Include="..\..\..\ArenaMapPort.Shared\ArenaStatusContract.cs"', text)
        self.assertIn("<TargetFramework>net10.0</TargetFramework>", text)
        self.assertIn("<AllowUnsafeBlocks>true</AllowUnsafeBlocks>", text)
        self.assertNotIn("PackageReference", text)
        client = (REPO / "ArenaMapPort.Client/ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
        self.assertIn(r'<Compile Include="..\ArenaMapPort.Crypto\*.cs"', client)

    def test_the_staging_target_encrypts_every_released_map_and_dllonly_still_skips_it(self):
        from validate_map_descriptors import RELEASE_MAP_KEYS
        text = (REPO / "ArenaMapPort.Client/ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
        target = re.search(r'<Target Name="ArenaMapPortStageWpOutputs"(.*?)</Target>', text, re.S)
        self.assertIsNotNone(target)
        header = text[target.start():text.index(">", target.start())]
        self.assertIn('DependsOnTargets="ArenaMapPortBuildBundleCrypt"', header)
        self.assertIn("'$(ArenaMapPortDllOnly)'!='true'", header)
        body = target.group(1)
        self.assertNotRegex(body, r'<Copy SourceFiles="@\(ArenaMapPortBundles\)"')  # the plaintext copy is gone
        for key in RELEASE_MAP_KEYS:
            with self.subTest(key=key):
                self.assertEqual(len(re.findall(rf'stage --map-key {key} @\(ArenaMapPortBundles->WithMetadataValue\(\'MapKey\',\'{key}\'\)', body)), 1)
                self.assertEqual(len(re.findall(rf'<MapKey>{key}</MapKey></ArenaMapPortBundles>', body)), 3)
        self.assertEqual(len(re.findall(r"<ArenaMapPortBundles Include=", body)), 3 * len(RELEASE_MAP_KEYS))
        self.assertEqual(len(re.findall(r'<Exec Command="[^"]*stage --map-key', body.replace("&quot;", ""))), len(RELEASE_MAP_KEYS))
        self.assertIn("--sources", body)
        self.assertNotIn("--levels", body)
        self.assertIn("--key-store", body)
        build_target = re.search(r'<Target Name="ArenaMapPortBuildBundleCrypt">(.*?)</Target>', text, re.S)
        self.assertIsNotNone(build_target)
        self.assertIn("tools\\bundle\\ArenaMapPort.BundleCrypt", text)
        self.assertIn("dotnet build", build_target.group(1))

    def test_the_grass_packs_are_a_separate_hard_input_of_the_three_grass_maps_and_never_seen_by_the_unityfs_validator(self):
        """Native grass, stage 2 (2026-11-21): the grass bundles of Bowl, Iceberg and Yard are staged by the same stage commands as the maps' own bundles but are
        listed apart (validate_bundle_blocks.py reads UnityFS headers) and a missing pack stops a full build with the Error that names the extractor."""
        from validate_map_descriptors import NATIVE_GRASS_MAP_KEYS
        text = (REPO / "ArenaMapPort.Client/ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
        target = re.search(r'<Target Name="ArenaMapPortStageWpOutputs"(.*?)</Target>', text, re.S)
        self.assertIsNotNone(target)
        body = target.group(1)
        self.assertEqual(len(re.findall(r"<ArenaMapPortGrassBundles Include=", body)), len(NATIVE_GRASS_MAP_KEYS))
        for key in NATIVE_GRASS_MAP_KEYS:
            with self.subTest(key=key):
                self.assertEqual(len(re.findall(rf'<ArenaMapPortGrassBundles Include="\$\(ArenaMapPortGrassBuildDir\)\\{key}_grass\.bundle"><MapKey>{key}</MapKey>', body)), 1)
                self.assertEqual(len(re.findall(rf"stage --map-key {key} [^\"]*@\(ArenaMapPortGrassBundles->WithMetadataValue\('MapKey','{key}'\)", body)), 1)
        self.assertEqual(len(re.findall(r"@\(ArenaMapPortGrassBundles->WithMetadataValue", body)), len(NATIVE_GRASS_MAP_KEYS))
        validator = [line for line in body.splitlines() if "validate_bundle_blocks.py" in line and "<Exec" in line]
        self.assertEqual(len(validator), 1)
        self.assertNotIn("Grass", validator[0])
        self.assertIn("python tools/extract/extract_grass.py pack --map all", body)
        self.assertIn("work\\build\\grass</ArenaMapPortGrassBuildDir>", body)

    def test_staging_creates_a_content_key_only_on_request(self):
        """Integration review (2026-10-19): a lost work/release-keys must never become a new content key by an ordinary build, because
        every released bundle of the map would stop unlocking. --create-key is passed only with -p:ArenaMapPortCreateReleaseKeys=true AND for the
        ONE map that -p:ArenaMapPortCreateKeyMap names (2026-10-30, second integration review of Iceberg: before, the one flag reached the stage
        command of every map, so a released map whose key file had gone missing would have been recreated silently during Iceberg's first stage)."""
        from validate_map_descriptors import RELEASE_MAP_KEYS
        text = (REPO / "ArenaMapPort.Client/ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
        self.assertNotIn("ArenaMapPortCreateKeyArg", text)  # the one shared create-key property is gone
        args = re.findall(r'<ArenaMapPortCreateKey_(\w+) Condition="([^"]*)">([^<]*)</ArenaMapPortCreateKey_\1>', text)
        self.assertEqual([a[0] for a in args], list(RELEASE_MAP_KEYS))
        for key, condition, value in args:
            with self.subTest(key=key):
                self.assertEqual(condition, f"'$(ArenaMapPortCreateReleaseKeys)'=='true' and '$(ArenaMapPortCreateKeyMap)'=='{key}'")
                self.assertEqual(value, "--create-key")
        self.assertEqual(text.count("--create-key"), len(RELEASE_MAP_KEYS))  # the conditional properties above are the only places it appears
        stage_common = re.search(r'<ArenaMapPortStageCommon>([^<]*)</ArenaMapPortStageCommon>', text).group(1)
        self.assertNotIn("create-key", stage_common)
        self.assertNotIn("ArenaMapPortCreateKey", stage_common)
        execs = re.findall(r'<Exec Command="([^"]*stage --map-key[^"]*)"', text.replace("&quot;", ""))
        self.assertEqual(len(execs), len(RELEASE_MAP_KEYS))
        for exec_command in execs:
            key = re.search(r"stage --map-key (\w+)", exec_command).group(1)
            self.assertNotIn("--create-key", exec_command)
            self.assertIn("$(ArenaMapPortStageCommon)", exec_command)  # which carries nothing secret and no create flag
            # each stage command carries the create property of ITS map and of no other
            self.assertEqual(re.findall(r"\$\(ArenaMapPortCreateKey_(\w+)\)", exec_command), [key])
        # the flag alone is refused, and so is a map that is not one of the five (a typo would otherwise create nothing and fail late)
        error = re.search(r'<Error Condition="([^"]*ArenaMapPortCreateReleaseKeys[^"]*)"\s+Text="([^"]*)"', text)
        self.assertIsNotNone(error)
        self.assertTrue(error.group(1).startswith("'$(ArenaMapPortCreateReleaseKeys)'=='true' And "))
        for key in RELEASE_MAP_KEYS:
            self.assertIn(f"'$(ArenaMapPortCreateKeyMap)'!='{key}'", error.group(1))
        self.assertIn("ArenaMapPortCreateKeyMap", error.group(2))

    def test_the_key_store_and_the_tool_output_are_ignored_by_git(self):
        ignore = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("work/", ignore)  # work/release-keys lives below it
        self.assertIn("**/bin/", ignore)
        self.assertIn("**/obj/", ignore)
        self.assertIn("dist/", ignore)


if __name__ == "__main__":
    unittest.main()
