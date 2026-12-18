"""tools/release/make_update_zip.py: the small update ZIP between two single-ZIP releases.

Everything runs on tiny synthetic releases built with the packer's own build_release (the fake dist of
test_release_zips.py, three maps, two versions); no real bundle and no real release is read. The two releases are
built once for the class and never modified: tests that tamper copy a directory first."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools" / "release"))
sys.path.insert(0, str(HERE))
import make_release_zips as release
import make_update_zip as update
from test_release_zips import (COMMIT, MAPS, NOTICES_MD, PLUGIN, SERVER, csproj, fake_dist_files, quiet,
                               write_tree)

OLD_VERSION, NEW_VERSION = "1.0.0", "1.0.1"
CLIENT_DLL = f"{PLUGIN}/maschine-ArenaMapPort.Client.dll"
SERVER_DLL = f"{SERVER}/maschine-ArenaMapPort.Server.dll"
KEY_AIRPIT = f"{PLUGIN}/keys/arena_airpit.json"
ADDED = f"{PLUGIN}/loadscreens/arena_equator_3.jpg"
REMOVABLE = f"{PLUGIN}/loadscreens/arena_bay5_2.jpg"
README = f"{PLUGIN}/README.txt"
MANIFEST = f"{PLUGIN}/parts/full.json"
ZIP_NAME = f"maschine-ArenaMapPort-{NEW_VERSION}-update-from-{OLD_VERSION}.zip"
SHA_NAME = f"maschine-ArenaMapPort-{NEW_VERSION}-update-from-{OLD_VERSION}.sha256"


def make_release(tmp: Path, version: str, files: dict, single: bool = True) -> Path:
    """Build a release directory of `version` from `files` with the packer itself."""
    repo = tmp / f"repo-{version}-{'s' if single else 'm'}"
    dist = repo / "dist"
    for project, assembly in (("ArenaMapPort.Client", "maschine-ArenaMapPort.Client"),
                              ("ArenaMapPort.Server", "maschine-ArenaMapPort.Server")):
        (repo / project).mkdir(parents=True)
        (repo / project / f"{project}.csproj").write_text(csproj(assembly, version), encoding="utf-8")
    (repo / "THIRD-PARTY-NOTICES.md").write_text(NOTICES_MD, encoding="utf-8")
    write_tree(dist, files)
    spec = release.load_spec(repo, maps=MAPS)
    out = tmp / f"release-{version}-{'single' if single else 'parts'}"
    release.build_release(spec, dist, out, repo, commit=COMMIT, log=quiet, single=single)
    return out


def zip_entries(path: Path) -> list:
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, archive.read(info)) for info in archive.infolist()]


def write_zip(path: Path, entries) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as archive:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=release.ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, data)


class UpdateCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls._tmp.name)
        patcher = patch.object(release, "default_maps", return_value=MAPS)
        patcher.start()
        try:
            old_files = fake_dist_files()
            new_files = dict(old_files)
            new_files[CLIENT_DLL] = old_files[CLIENT_DLL][:-5] + b"NEW!!"
            new_files[KEY_AIRPIT] = old_files[KEY_AIRPIT] + b"wrap "
            new_files[ADDED] = b"\xff\xd8\xff" + b"\x07" * 500
            cls.old_files, cls.new_files = old_files, new_files
            cls.old_dir = make_release(cls.base, OLD_VERSION, old_files)
            cls.new_dir = make_release(cls.base, NEW_VERSION, new_files)
        finally:
            patcher.stop()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        patcher = patch.object(release, "default_maps", return_value=MAPS)
        patcher.start()
        self.addCleanup(patcher.stop)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)

    # --- helpers ---------------------------------------------------------------------------------------------

    def old_zip(self):
        return self.old_dir / f"maschine-ArenaMapPort-{OLD_VERSION}.zip"

    def new_zip(self):
        return self.new_dir / f"maschine-ArenaMapPort-{NEW_VERSION}.zip"

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = update.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def build(self, out_name="update", *extra, old=None, new=None):
        return self.cli("--from", str(old or self.old_dir), "--to", str(new or self.new_dir),
                        "--out", str(self.tmp / out_name), *extra)

    def verify(self, update_dir, *extra, old=None, new=None):
        return self.cli("--verify-only", str(update_dir), "--from", str(old or self.old_dir),
                        "--to", str(new or self.new_dir), *extra)

    def expected_difference(self):
        old = dict(zip_entries(self.old_zip()))
        return [name for name, data in zip_entries(self.new_zip()) if old.get(name) != data]

    def copy_dir(self, source: Path, name: str) -> Path:
        target = self.tmp / name
        shutil.copytree(source, target)
        return target

    def tampered_update(self, edit, rewrite_sha=True, name="tampered") -> Path:
        """A copy of a good update directory whose ZIP went through edit(entries) -> entries."""
        good = self.tmp / f"good-{name}"
        self.assertEqual(self.cli("--from", str(self.old_dir), "--to", str(self.new_dir), "--out", str(good))[0], 0)
        target = self.tmp / name
        target.mkdir()
        write_zip(target / ZIP_NAME, edit(zip_entries(good / ZIP_NAME)))
        if rewrite_sha:
            digest = hashlib.sha256((target / ZIP_NAME).read_bytes()).hexdigest()
            (target / SHA_NAME).write_bytes(f"{digest}  {ZIP_NAME}\n".encode("ascii"))
        else:
            shutil.copy(good / SHA_NAME, target / SHA_NAME)
        return target

    def nothing_written(self, name="update"):
        self.assertFalse((self.tmp / name).exists(), f"{name} must not exist after a refused run")

    # --- what goes into the update -----------------------------------------------------------------------------

    def test_the_update_is_exactly_the_changed_added_and_generated_entries(self):
        code, out, err = self.build()
        self.assertEqual((code, err), (0, ""), out)
        entries = zip_entries(self.tmp / "update" / ZIP_NAME)
        names = [n for n, _ in entries]
        self.assertEqual(names, self.expected_difference())
        for must in (CLIENT_DLL, KEY_AIRPIT, ADDED, README, MANIFEST):
            self.assertIn(must, names)
        self.assertNotIn(SERVER_DLL, names)       # byte-identical in both
        self.assertNotIn(f"{PLUGIN}/keys/arena_bay5.json", names)
        self.assertLess(len(names), len(zip_entries(self.new_zip())) // 2)
        new = dict(zip_entries(self.new_zip()))
        for name, data in entries:                # every entry carries the NEW bytes
            self.assertEqual(data, new[name], name)

    def test_the_changed_generated_entries_are_in_the_update(self):
        old = dict(zip_entries(self.old_zip()))
        new = dict(zip_entries(self.new_zip()))
        self.assertNotEqual(old[README], new[README])       # the generated README names the version
        self.assertNotEqual(old[MANIFEST], new[MANIFEST])
        self.build()
        names = [n for n, _ in zip_entries(self.tmp / "update" / ZIP_NAME)]
        self.assertIn(README, names)
        self.assertIn(MANIFEST, names)
        self.assertEqual(names[-1], MANIFEST)     # the manifest stays the last entry, as in the NEW ZIP

    def test_output_names_sha_format_and_summary_lines(self):
        code, out, err = self.build()
        self.assertEqual(code, 0)
        folder = self.tmp / "update"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted([ZIP_NAME, SHA_NAME]))
        digest = hashlib.sha256((folder / ZIP_NAME).read_bytes()).hexdigest()
        self.assertEqual((folder / SHA_NAME).read_bytes(), f"{digest}  {ZIP_NAME}\n".encode("ascii"))
        size = (folder / ZIP_NAME).stat().st_size
        lines = out.splitlines()
        built = f"UPDATE_ZIP_BUILT {ZIP_NAME} {size} bytes"
        self.assertIn(built, lines)
        total, k = len(zip_entries(self.new_zip())), len(self.expected_difference())
        verified = (f"UPDATE_ZIP_VERIFIED {NEW_VERSION} from {OLD_VERSION}: {k} entries in the update, "
                    f"{total - k} entries unchanged from {OLD_VERSION}, {total} entries in {NEW_VERSION}")
        self.assertEqual(lines[-1], verified)
        self.assertLess(lines.index(built), lines.index(verified))
        self.assertTrue(any(CLIENT_DLL in line for line in lines))

    def test_entry_order_follows_the_new_zip(self):
        self.build()
        names = [n for n, _ in zip_entries(self.tmp / "update" / ZIP_NAME)]
        new_order = [n for n, _ in zip_entries(self.new_zip())]
        self.assertEqual(names, [n for n in new_order if n in set(names)])

    def test_no_zip_comment_and_fixed_timestamps_and_allowed_methods(self):
        self.build()
        with zipfile.ZipFile(self.tmp / "update" / ZIP_NAME) as archive:
            self.assertEqual(archive.comment, b"")
            for info in archive.infolist():
                self.assertEqual(info.date_time, release.ZIP_EPOCH)
                self.assertIn(info.compress_type, (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            methods = {i.filename: i.compress_type for i in archive.infolist()}
        self.assertEqual(methods[CLIENT_DLL], zipfile.ZIP_STORED)      # random bytes: no gain
        self.assertEqual(methods[README], zipfile.ZIP_DEFLATED)        # text compresses

    def test_a_second_build_is_byte_identical(self):
        self.build("first")
        self.build("second")
        for name in (ZIP_NAME, SHA_NAME):
            self.assertEqual((self.tmp / "first" / name).read_bytes(), (self.tmp / "second" / name).read_bytes())

    # --- the overlay ---------------------------------------------------------------------------------------------

    def test_old_plus_update_extracts_to_exactly_the_new_release(self):
        scratch = self.tmp / "scratch"
        scratch.mkdir()
        code, out, err = self.build("update", "--extract-check", str(scratch))
        self.assertEqual((code, err), (0, ""), out)
        total = len(zip_entries(self.new_zip()))
        self.assertIn(f"extract-check OK: {total} files identical to maschine-ArenaMapPort-{NEW_VERSION}.zip after "
                      f"extracting {ZIP_NAME} over maschine-ArenaMapPort-{OLD_VERSION}.zip", out)
        # independent of the tool's own walk
        found = {p.relative_to(scratch).as_posix(): p.read_bytes() for p in scratch.rglob("*") if p.is_file()}
        self.assertEqual(found, dict(zip_entries(self.new_zip())))

    def test_extract_check_catches_an_update_that_is_not_enough(self):
        short = self.tampered_update(lambda entries: [e for e in entries if e[0] != KEY_AIRPIT], name="short")
        scratch = self.tmp / "scratch"
        scratch.mkdir()
        old = dict(zip_entries(self.old_zip()))
        with self.assertRaises(update.VerificationError) as caught:
            update.extract_check(self.old_zip(), short / ZIP_NAME, "new.zip",
                                 {n: (len(d), hashlib.sha256(d).hexdigest()) for n, d in zip_entries(self.new_zip())},
                                 scratch, log=quiet)
        self.assertIn("keys/arena_airpit.json", str(caught.exception))
        self.assertIn(KEY_AIRPIT, old)

    def test_extract_check_refuses_a_bad_scratch_before_any_work(self):
        full = self.tmp / "full"
        full.mkdir()
        (full / "x").write_text("x")
        (self.tmp / "update").mkdir()          # an existing output directory, so a scratch inside it can exist
        self.addCleanup(shutil.rmtree, self.tmp / "update", True)
        inside = {"inside old": self.old_dir / "scratch", "inside new": self.new_dir / "scratch",
                  "inside the output": self.tmp / "update" / "scratch"}
        for scratch in inside.values():
            scratch.mkdir()
            self.addCleanup(shutil.rmtree, scratch, True)
        cases = {"not empty": full, "missing": self.tmp / "nowhere", **inside}
        for label, scratch in cases.items():
            with self.subTest(label):
                code, out, err = self.build("update", "--extract-check", str(scratch))
                self.assertEqual(code, 1)
                self.assertIn("scratch", err)
                self.assertNotIn("verified single ZIP", out)       # refused before any verification
                self.assertEqual(list((self.tmp / "update").iterdir()), [self.tmp / "update" / "scratch"])

    def test_the_output_directory_inside_the_scratch_directory_is_refused(self):
        scratch = self.tmp / "scratch"
        scratch.mkdir()
        code, out, err = self.cli("--from", str(self.old_dir), "--to", str(self.new_dir),
                                  "--out", str(scratch / "o"), "--extract-check", str(scratch))
        self.assertEqual(code, 1)
        self.assertIn("scratch", err)
        self.assertNotIn("verified single ZIP", out)
        self.assertEqual(list(scratch.iterdir()), [])

    def test_extract_check_compares_the_bytes_and_the_file_set(self):
        new = {n: (len(d), hashlib.sha256(d).hexdigest()) for n, d in zip_entries(self.new_zip())}
        good = self.tmp / "good"
        self.assertEqual(self.build("good")[0], 0)
        def run(table):
            scratch = Path(tempfile.mkdtemp(dir=self.tmp))
            return update.extract_check(self.old_zip(), good / ZIP_NAME, "new.zip", table, scratch, log=quiet)
        self.assertEqual(run(new), len(new))
        unchanged = f"{PLUGIN}/keys/arena_bay5.json"       # same size, other digest: only the hash can tell
        wrong = dict(new)
        wrong[unchanged] = (new[unchanged][0], "0" * 64)
        with self.assertRaises(update.VerificationError) as caught:
            run(wrong)
        self.assertIn(unchanged, str(caught.exception))
        fewer = dict(new)
        del fewer[unchanged]
        with self.assertRaises(update.VerificationError) as caught:
            run(fewer)
        self.assertIn("unexpected", str(caught.exception))

    def test_a_damaged_zip_during_extract_check_is_an_error_line(self):
        scratch = self.tmp / "scratch"
        scratch.mkdir()
        with patch.object(update, "extract_all", side_effect=zipfile.BadZipFile("Bad CRC-32")):
            code, _out, err = self.build("update", "--extract-check", str(scratch))
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("ERROR:"), err)
        self.assertIn("could not be read", err)

    # --- refusals ------------------------------------------------------------------------------------------------

    def test_an_entry_the_new_release_lacks_is_refused_and_named(self):
        files = dict(self.new_files)
        del files[REMOVABLE]
        smaller = make_release(self.tmp, "1.0.2", files)
        code, out, err = self.build(new=smaller)
        self.assertEqual(code, 1)
        self.assertIn("cannot delete", err)
        self.assertIn(REMOVABLE, err)
        self.nothing_written()

    def test_plan_update_refuses_a_difference_free_pair_and_a_removal(self):
        table = {"a": (1, "x"), "b": (2, "y")}
        with self.assertRaises(update.PackagingError) as caught:
            update.plan_update(table, dict(table))
        self.assertIn("nothing to update", str(caught.exception))
        with self.assertRaises(update.PackagingError) as caught:   # a changed entry would otherwise be a difference
            update.plan_update(table, {"a": (1, "z")})
        self.assertIn("cannot delete", str(caught.exception))
        self.assertEqual(update.plan_update(table, {"a": (1, "x"), "b": (2, "z"), "c": (3, "w")}), ["b", "c"])

    def test_the_same_directory_twice_is_refused_before_any_hashing(self):
        code, out, err = self.build(new=self.old_dir)
        self.assertEqual(code, 1)
        self.assertIn("same directory", err)
        self.assertNotIn("verified single ZIP", out)
        self.nothing_written()

    def test_a_downgrade_is_refused(self):
        code, _out, err = self.build(old=self.new_dir, new=self.old_dir)
        self.assertEqual(code, 1)
        self.assertIn("older than", err)
        self.nothing_written()
        self.assertEqual(update.version_key("1.0.10"), (1, 0, 10))     # numeric, not textual
        self.assertGreater(update.version_key("1.0.10"), update.version_key("1.0.9"))

    def test_the_same_version_is_refused(self):
        copy = self.copy_dir(self.old_dir, "same-version")
        code, _out, err = self.build(new=copy)
        self.assertEqual(code, 1)
        self.assertIn("two different versions", err)
        self.nothing_written()

    def test_a_multi_part_release_is_refused(self):
        parts = make_release(self.tmp, "1.0.3", self.new_files, single=False)
        for kwargs in ({"new": parts}, {"old": parts}):
            with self.subTest(kwargs):
                code, _out, err = self.build(**kwargs)
                self.assertEqual(code, 1)
                self.assertIn("multi-part", err)
                self.nothing_written()

    def test_an_unsafe_entry_name_in_a_release_is_refused(self):
        bad = self.copy_dir(self.new_dir, "unsafe-new")
        zip_path = bad / f"maschine-ArenaMapPort-{NEW_VERSION}.zip"
        write_zip(zip_path, zip_entries(zip_path) + [("../evil.txt", b"x")])
        (bad / f"maschine-ArenaMapPort-{NEW_VERSION}.sha256").write_bytes(
            f"{hashlib.sha256(zip_path.read_bytes()).hexdigest()}  {zip_path.name}\n".encode("ascii"))
        code, _out, err = self.build(new=bad)
        self.assertEqual(code, 1)
        self.assertIn("unsafe", err)
        self.nothing_written()

    def test_a_tampered_old_or_new_set_is_refused_before_anything_is_written(self):
        for label, source, version in (("old", self.old_dir, OLD_VERSION), ("new", self.new_dir, NEW_VERSION)):
            with self.subTest(label):
                bad = self.copy_dir(source, f"bad-{label}")
                zip_path = bad / f"maschine-ArenaMapPort-{version}.zip"
                data = bytearray(zip_path.read_bytes())
                data[len(data) // 2] ^= 0xFF
                zip_path.write_bytes(bytes(data))
                code, _out, err = self.build(**{label: bad})
                self.assertEqual(code, 1)
                self.assertIn("SHA-256 mismatch", err)
                self.nothing_written()

    def test_an_existing_update_needs_force_and_a_refusal_changes_nothing(self):
        self.build()
        folder = self.tmp / "update"
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        code, _out, err = self.build()
        self.assertEqual(code, 1)
        self.assertIn("--force", err)
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)
        code, _out, err = self.build("update", "--force")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)   # deterministic

    def test_the_output_directory_must_not_be_or_lie_inside_a_release_directory(self):
        for label, target in (("old itself", self.old_dir), ("new itself", self.new_dir),
                              ("inside old", self.old_dir / "update"), ("inside new", self.new_dir / "a" / "b")):
            with self.subTest(label):
                before = sorted(p.name for p in self.old_dir.iterdir()), sorted(p.name for p in self.new_dir.iterdir())
                code, _out, err = self.cli("--from", str(self.old_dir), "--to", str(self.new_dir), "--out", str(target))
                self.assertEqual(code, 1)
                self.assertIn("output directory", err)
                self.assertEqual((sorted(p.name for p in self.old_dir.iterdir()),
                                  sorted(p.name for p in self.new_dir.iterdir())), before)
                self.assertFalse((self.old_dir / "update").exists())

    def test_the_output_directory_must_not_contain_a_release_directory(self):
        code, _out, err = self.cli("--from", str(self.old_dir), "--to", str(self.new_dir), "--out", str(self.base))
        self.assertEqual(code, 1)
        self.assertIn("must not contain", err)

    def test_a_failed_build_into_a_nested_new_directory_removes_every_directory_it_made(self):
        def explode(_zip, _names, dest):
            raise OSError("disk full")
        with patch.object(update, "write_update", explode):
            code, _out, _err = self.build("a/b/c")
        self.assertEqual(code, 1)
        self.nothing_written("a")
        keep = self.tmp / "keep"
        keep.mkdir()
        with patch.object(update, "write_update", explode):
            code, _out, _err = self.build("keep/x/y")
        self.assertEqual(code, 1)
        self.assertEqual(list(keep.iterdir()), [])            # the directory that existed before stays

    def test_the_build_is_verified_and_a_bad_archive_is_not_published(self):
        real = update.write_update
        for label, edit in (("missing entry", lambda e: [x for x in e if x[0] != KEY_AIRPIT]),
                            ("changed bytes", lambda e: [(n, d[:-1] + b"?") if n == CLIENT_DLL else (n, d)
                                                         for n, d in e]),
                            ("extra entry", lambda e: e + [(f"{PLUGIN}/extra.txt", b"x")])):
            with self.subTest(label):
                def bad(new_zip, names, dest, edit=edit):
                    real(new_zip, names, dest)
                    entries = zip_entries(dest)
                    os.remove(dest)
                    write_zip(dest, edit(entries))
                with patch.object(update, "write_update", bad):
                    code, out, err = self.build()
                self.assertEqual(code, 1)
                self.assertNotIn("UPDATE_ZIP_BUILT", out)
                self.assertTrue(err.startswith("ERROR:"), err)
                self.nothing_written()

    def test_a_stale_partial_needs_force_and_is_replaced_by_it(self):
        folder = self.tmp / "update"
        folder.mkdir()
        (folder / (ZIP_NAME + ".partial")).write_bytes(b"killed run")
        code, _out, err = self.build()
        self.assertEqual(code, 1)
        self.assertIn("--force", err)
        self.assertEqual((folder / (ZIP_NAME + ".partial")).read_bytes(), b"killed run")
        self.assertEqual(self.build("update", "--force")[0], 0)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted([ZIP_NAME, SHA_NAME]))

    def test_the_output_zip_is_never_overwritten_by_the_writer(self):
        target = self.tmp / "exists.zip"
        target.write_bytes(b"precious")
        with self.assertRaises(FileExistsError):
            update.write_update(self.new_zip(), [README], target)
        self.assertEqual(target.read_bytes(), b"precious")

    def test_a_failure_between_the_two_renames_leaves_no_inconsistent_pair(self):
        self.build()
        folder = self.tmp / "update"
        real = os.replace
        calls = []
        def flaky(src, dst):
            calls.append(dst)
            if len(calls) == 2:
                raise PermissionError("locked")
            return real(src, dst)
        with patch.object(update.os, "replace", flaky):
            code, _out, err = self.build("update", "--force")
        self.assertEqual(code, 1)
        self.assertIn("inconsistent", err)
        self.assertEqual(list(folder.iterdir()), [])

    def test_a_failed_build_leaves_nothing_behind(self):
        def explode(_zip, _names, dest):
            Path(dest).write_bytes(b"half")
            raise OSError("disk full")
        with patch.object(update, "write_update", explode):
            code, _out, err = self.build()
        self.assertEqual(code, 1)
        self.assertIn("disk full", err)
        self.nothing_written()
        existing = self.tmp / "existing"
        existing.mkdir()
        with patch.object(update, "write_update", explode):
            code, _out, _err = self.build("existing")
        self.assertEqual(code, 1)
        self.assertEqual(list(existing.iterdir()), [])

    def test_a_failed_force_rebuild_keeps_the_previous_update(self):
        self.build()
        folder = self.tmp / "update"
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        def explode(_zip, _names, dest):
            raise OSError("disk full")
        with patch.object(update, "write_update", explode):
            code, _out, _err = self.build("update", "--force")
        self.assertEqual(code, 1)
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)

    # --- verify-only ---------------------------------------------------------------------------------------------

    def test_verify_only_accepts_a_good_update_and_prints_the_summary(self):
        self.build()
        code, out, err = self.verify(self.tmp / "update")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.splitlines()[-1].startswith(f"UPDATE_ZIP_VERIFIED {NEW_VERSION} from {OLD_VERSION}: "))

    def test_verify_only_catches_changed_bytes(self):
        def edit(entries):
            return [(n, d + b"x" if n == CLIENT_DLL else d) for n, d in entries]
        code, _out, err = self.verify(self.tampered_update(edit))
        self.assertEqual(code, 1)
        self.assertIn("bytes differ", err)
        self.assertIn(CLIENT_DLL, err)

    def test_verify_only_catches_changed_bytes_of_the_same_size(self):
        def edit(entries):
            return [(n, d[:-1] + bytes([d[-1] ^ 0x01]) if n == CLIENT_DLL else d) for n, d in entries]
        original = dict(zip_entries(self.new_zip()))[CLIENT_DLL]
        self.assertEqual(len(edit([(CLIENT_DLL, original)])[0][1]), len(original))
        code, _out, err = self.verify(self.tampered_update(edit, name="samesize"))
        self.assertEqual(code, 1)
        self.assertIn("bytes differ", err)
        self.assertIn(CLIENT_DLL, err)

    def test_verify_only_refuses_stray_files_in_the_update_directory(self):
        self.build()
        for stray in ("junk.zip", ZIP_NAME + ".partial", "other.sha256"):
            with self.subTest(stray):
                folder = self.copy_dir(self.tmp / "update", f"stray-{stray}")
                (folder / stray).write_bytes(b"x")
                code, out, err = self.verify(folder)
                self.assertEqual(code, 1)
                self.assertIn(stray, err)
                self.assertNotIn("UPDATE_ZIP_VERIFIED", out)

    def test_verify_only_catches_a_removed_entry_of_the_old_release(self):
        self.build()
        old = {n: (len(d), hashlib.sha256(d).hexdigest()) for n, d in zip_entries(self.old_zip())}
        new = {n: (len(d), hashlib.sha256(d).hexdigest()) for n, d in zip_entries(self.new_zip())}
        old["gone.txt"] = (1, "0" * 64)
        with self.assertRaises(update.VerificationError) as caught:
            update.verify_update(self.tmp / "update" / ZIP_NAME, self.tmp / "update" / SHA_NAME, ZIP_NAME, old, new,
                                 OLD_VERSION, NEW_VERSION)
        self.assertIn("cannot delete", str(caught.exception))
        self.assertIn("gone.txt", str(caught.exception))

    def test_verify_only_catches_a_flipped_byte_in_the_archive(self):
        self.build()
        folder = self.copy_dir(self.tmp / "update", "flipped")
        data = bytearray((folder / ZIP_NAME).read_bytes())
        data[len(data) // 3] ^= 0x01
        (folder / ZIP_NAME).write_bytes(bytes(data))
        code, _out, err = self.verify(folder)                  # the .sha256 no longer matches
        self.assertEqual(code, 1)
        self.assertIn("SHA-256 mismatch", err)
        (folder / SHA_NAME).write_bytes(f"{hashlib.sha256(bytes(data)).hexdigest()}  {ZIP_NAME}\n".encode("ascii"))
        code, _out, err = self.verify(folder)                  # even with a matching .sha256 the content is checked
        self.assertEqual(code, 1)
        self.assertNotIn("UPDATE_ZIP_VERIFIED", _out)

    def test_verify_only_catches_a_missing_entry(self):
        code, _out, err = self.verify(self.tampered_update(lambda e: [x for x in e if x[0] != KEY_AIRPIT]))
        self.assertEqual(code, 1)
        self.assertIn("neither in the update nor identical", err)
        self.assertIn(KEY_AIRPIT, err)

    def test_verify_only_catches_an_entry_the_new_release_does_not_have(self):
        code, _out, err = self.verify(self.tampered_update(lambda e: e + [(f"{PLUGIN}/extra.txt", b"x")]))
        self.assertEqual(code, 1)
        self.assertIn("does not have", err)
        self.assertIn("extra.txt", err)

    def test_verify_only_catches_an_entry_that_is_identical_in_the_old_release(self):
        new = dict(zip_entries(self.new_zip()))
        def edit(entries):
            names = [n for n, _ in entries]
            index = names.index(MANIFEST)
            return entries[:index] + [(SERVER_DLL, new[SERVER_DLL])] + entries[index:]
        code, _out, err = self.verify(self.tampered_update(edit))
        self.assertEqual(code, 1)
        self.assertIn("identical in 1.0.0", err)
        self.assertIn(SERVER_DLL, err)

    def test_verify_only_catches_a_wrong_order_a_comment_and_a_duplicate(self):
        code, _out, err = self.verify(self.tampered_update(lambda e: list(reversed(e)), name="reversed"))
        self.assertEqual(code, 1)
        self.assertIn("order", err)
        commented = self.tampered_update(lambda e: e, name="commented")
        with zipfile.ZipFile(commented / ZIP_NAME, "a") as archive:
            archive.comment = b"hello"
        (commented / SHA_NAME).write_bytes(
            f"{sha256(commented / ZIP_NAME)}  {ZIP_NAME}\n".encode("ascii"))
        code, _out, err = self.verify(commented)
        self.assertEqual(code, 1)
        self.assertIn("comment", err)
        with warnings_ignored():
            dup = self.tampered_update(lambda e: e + [e[0]], name="dup")
        code, _out, err = self.verify(dup)
        self.assertEqual(code, 1)
        self.assertIn("duplicate", err)

    def test_verify_only_catches_a_wrong_or_malformed_sha256_file(self):
        self.build()
        folder = self.copy_dir(self.tmp / "update", "badsha")
        digest = sha256(folder / ZIP_NAME)
        cases = {"wrong digest": f"{'0' * 64}  {ZIP_NAME}\n", "wrong name": f"{digest}  other.zip\n",
                 "no newline": f"{digest}  {ZIP_NAME}", "two lines": f"{digest}  {ZIP_NAME}\n" * 2,
                 "crlf": f"{digest}  {ZIP_NAME}\r\n"}
        for label, text in cases.items():
            with self.subTest(label):
                (folder / SHA_NAME).write_bytes(text.encode("ascii"))
                code, _out, err = self.verify(folder)
                self.assertEqual(code, 1)
                self.assertTrue(err.startswith("ERROR:"), err)

    def test_verify_only_refuses_directory_encrypted_foreign_method_and_empty_archives(self):
        def hand_made(name, build):
            target = self.tmp / name
            target.mkdir()
            with zipfile.ZipFile(target / ZIP_NAME, "w") as archive:
                build(archive)
            (target / SHA_NAME).write_bytes(f"{sha256(target / ZIP_NAME)}  {ZIP_NAME}\n".encode("ascii"))
            return target
        def with_dir(archive):
            archive.writestr(zipfile.ZipInfo(f"{PLUGIN}/sub/", date_time=release.ZIP_EPOCH), b"")
        def with_bz2(archive):
            info = zipfile.ZipInfo(README, date_time=release.ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_BZIP2
            archive.writestr(info, b"text " * 100)
        def encrypted(archive):
            archive.writestr(zipfile.ZipInfo(README, date_time=release.ZIP_EPOCH), b"x")
        cases = {"directory": (with_dir, "unsafe path"),   # check_safe_name refuses a trailing slash first
                 "bzip2": (with_bz2, "compression method"),
                 "empty": (lambda a: None, "no entry")}
        for label, (build, fragment) in cases.items():
            with self.subTest(label):
                code, _out, err = self.verify(hand_made(f"hand-{label}", build))
                self.assertEqual(code, 1)
                self.assertIn(fragment, err)
        # the encrypted flag is set in the central directory by patching the flag bits of a stored entry
        folder = hand_made("hand-encrypted", encrypted)
        data = bytearray((folder / ZIP_NAME).read_bytes())
        for signature in (b"PK\x03\x04", b"PK\x01\x02"):
            at = data.index(signature)
            data[at + (6 if signature == b"PK\x03\x04" else 8)] |= 1
        (folder / ZIP_NAME).write_bytes(bytes(data))
        (folder / SHA_NAME).write_bytes(f"{sha256(folder / ZIP_NAME)}  {ZIP_NAME}\n".encode("ascii"))
        code, _out, err = self.verify(folder)
        self.assertEqual(code, 1)
        self.assertIn("directory or encrypted", err)

    def test_verify_only_refuses_an_unsafe_encrypted_or_missing_archive(self):
        code, _out, err = self.verify(self.tampered_update(lambda e: e + [("../up.txt", b"x")], name="unsafe"))
        self.assertEqual(code, 1)
        self.assertIn("unsafe", err)
        empty = self.tmp / "empty"
        empty.mkdir()
        code, _out, err = self.verify(empty)
        self.assertEqual(code, 1)
        self.assertIn("missing", err)

    def test_verify_only_can_extract_check(self):
        self.build()
        scratch = self.tmp / "scratch"
        scratch.mkdir()
        code, out, err = self.verify(self.tmp / "update", "--extract-check", str(scratch))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("extract-check OK", out)

    def test_command_line_rules(self):
        for argv in (["--from", "a", "--to", "b"],                                       # no --out
                     ["--from", "a", "--to", "b", "--verify-only", "c", "--out", "d"],   # build flags with verify-only
                     ["--from", "a", "--to", "b", "--verify-only", "c", "--force"],
                     ["--to", "b", "--out", "d"]):                                         # no --from
            with self.subTest(argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    update.parse_args(argv)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class warnings_ignored:
    """zipfile warns about a duplicate name when writing it; the test wants exactly that archive."""
    def __enter__(self):
        import warnings
        self._ctx = warnings.catch_warnings()
        self._ctx.__enter__()
        warnings.simplefilter("ignore")

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)


if __name__ == "__main__":
    unittest.main()
