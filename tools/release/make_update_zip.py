#!/usr/bin/env python3
"""Cut a small UPDATE ZIP between two published single-ZIP releases of ArenaMapPort.

A new release often differs from the previous one in a handful of files (1.0.1 against 1.0.0: the two DLLs and four key
files, about 1.8 MB, while the full ZIP is 9.13 GiB). This tool compares the two release ZIPs entry by entry and writes
a ZIP that holds exactly the entries of the NEW release that are not byte-identical in the OLD one (changed, added, and
the generated entries README.txt, the notices and parts/full.json when they differ). A player with a complete OLD
installation extracts that ZIP into the SPT root, over the OLD files, and ends with exactly what extracting the NEW
ZIP gives. Nothing is ever deleted by an overlay, so a release that REMOVES a file cannot be shipped this way: the tool
refuses it and names the files.

  make_update_zip.py --from OLD_DIR --to NEW_DIR --out OUT_DIR [--force] [--extract-check EMPTY_SCRATCH_DIR]
  make_update_zip.py --verify-only UPDATE_DIR --from OLD_DIR --to NEW_DIR [--extract-check EMPTY_SCRATCH_DIR]

OLD_DIR and NEW_DIR are release directories of the single-ZIP layout (maschine-ArenaMapPort-<version>.zip and its
.sha256, as tools/release/make_release_zips.py --single writes them). Both are verified first with that tool's own
verify_set (ZIP against its .sha256, every entry against the manifest inside); a multi-part set is refused. The versions
come from the verified sets and must differ.

Output, in OUT_DIR (deterministic: the same inputs give byte-identical files; fixed ZIP timestamps, entries in the NEW
ZIP's order, the packer's STORED-or-DEFLATED rule, no ZIP comment, no entry besides the difference):

  maschine-ArenaMapPort-<new>-update-from-<old>.zip
  maschine-ArenaMapPort-<new>-update-from-<old>.sha256      one line '<sha256>  <zip name>'

The entry names are those of the NEW ZIP (paths relative to the SPT root). OUT_DIR must be a directory of its own: not
a release directory and not inside OLD_DIR or NEW_DIR (a release directory holds exactly one .sha256 for the tools that
upload it) and must not contain them either. The update's names carry a label after the version, which the packer's
VERSION_RE accepts, so upload_pixeldrain.py and scan_virustotal.py would read this directory as a release of the
version '<new>-update-from-<old>': they refuse it (their verification fails), and the update is uploaded by hand or
with --files after `--verify-only`; keep it out of any directory those tools scan. A downgrade (NEW older than OLD) is
refused. Files are written as '<name>.partial' and renamed at the end, so a failed or refused run leaves nothing
behind (a failure between the two final renames removes the half-published pair and says so); an existing update
needs --force.

Verification (after every build, and alone with --verify-only) re-reads the update and proves that it is exactly the
difference: the .sha256 matches; no duplicate, unsafe, directory, encrypted or comment-carrying archive; only STORED
and DEFLATED; every update entry has the bytes of the NEW entry of the same name and differs from OLD; every NEW entry
that is not in the update is byte-identical in OLD; OLD has no entry that NEW lacks; the update follows the NEW order;
with --verify-only the directory holds nothing but the ZIP and its .sha256.
The last output line is `UPDATE_ZIP_VERIFIED <new> from <old>: <k> entries in the update, <m> entries unchanged from
<old>, <n> entries in <new>`.

--extract-check SCRATCH (an existing EMPTY directory, not inside any release or the output directory) extracts the OLD
ZIP completely, then the update over it, and compares every file with the NEW ZIP's entries by SHA-256: the offline
stand-in for what a player does (it writes the whole OLD release, about 10 GB, to the scratch directory).

Entries are compared by the SHA-256 of their actual bytes. verify_set has just read every entry of both ZIPs and
checked its size and SHA-256 against the manifest inside the ZIP, so the manifest's recorded values ARE the hashes of the
bytes (a mismatch would have stopped verify_set); they are reused for those entries instead of reading 2 x 9 GB a third
time. The manifest entry itself is not listed in its own manifest and is hashed directly. The update's own entries are
always hashed from the bytes. No network, no git; the only writes are OUT_DIR and the scratch directory.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_release_zips as release  # noqa: E402
from make_release_zips import (ALLOWED_METHODS, CHUNK, PACKAGE, PROBE_BYTES, PackagingError,  # noqa: E402
                               VerificationError, check_safe_name, manifest_name, sha256_file)

SHA_LINE_RE = re.compile(r"([0-9a-f]{64})  (\S+\.zip)")


def update_zip_name(new: str, old: str) -> str:
    return f"{PACKAGE}-{new}-update-from-{old}.zip"


def update_sha_name(new: str, old: str) -> str:
    return f"{PACKAGE}-{new}-update-from-{old}.sha256"


# --------------------------------------------------------------------------------------------------------------
# Reading a verified release
# --------------------------------------------------------------------------------------------------------------

def hash_entry(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> tuple:
    """(size, sha256) of the actual bytes of one entry, streamed."""
    digest = hashlib.sha256()
    count = 0
    with archive.open(info) as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
            count += len(block)
    if count != info.file_size:
        raise VerificationError(f"{info.filename}: size differs from the ZIP directory")
    return count, digest.hexdigest()


def load_release(directory: Path, label: str, log=print):
    """verify_set the directory (single layout only) and return (VerifiedSet, table) where table maps the entry name
    to (size, sha256) in the ZIP's own order."""
    verified = release.verify_set(directory, log=lambda message: log(f"{label}: {message}"))
    if verified.layout != release.LAYOUT_SINGLE:
        raise PackagingError(f"{label} {directory} is a multi-part release; update ZIPs are cut between single-ZIP "
                             "releases only")
    part = verified.parts[0]
    listed = {e["path"]: (e["size"], e["sha256"]) for e in part.manifest["entries"]}
    table = {}
    own_manifest = manifest_name(part.id)
    with zipfile.ZipFile(part.path) as archive:
        for info in archive.infolist():
            if info.filename == own_manifest:
                table[info.filename] = hash_entry(archive, info)
            else:
                table[info.filename] = listed[info.filename]  # verified against the bytes by verify_set (docstring)
    return verified, table


def version_key(version: str) -> tuple:
    return tuple(int(part) for part in version.split("-")[0].split("."))


def plan_update(old: dict, new: dict) -> list:
    """The names of the update, in NEW's order: what NEW has that OLD lacks or holds with other bytes. Refuses what
    an overlay cannot express (a removed entry) and an update with nothing in it."""
    removed = sorted(name for name in old if name not in new)
    if removed:
        raise PackagingError("an overlay cannot delete files; these entries of the old release are not in the new "
                             f"one: {removed}")
    changed = [name for name, value in new.items() if old.get(name) != value]
    if not changed:
        raise PackagingError("the two releases have identical entries; there is nothing to update")
    return changed


# --------------------------------------------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------------------------------------------

def check_out_dir(out_dir: Path, old_dir: Path, new_dir: Path) -> None:
    for label, directory in (("old", old_dir), ("new", new_dir)):
        if release._is_within(out_dir, directory):
            raise PackagingError(f"the output directory must not be, or be inside, the {label} release directory "
                                 f"({directory}): a release directory holds exactly one .sha256")
        if release._is_within(directory, out_dir):
            raise PackagingError(f"the output directory must not contain the {label} release directory "
                                 f"({directory}): use a directory of its own")


def check_scratch(scratch: Path, protected, out_dir: Path = None) -> None:
    if not scratch.is_dir() or any(scratch.iterdir()):
        raise PackagingError(f"extract-check scratch directory must be an existing EMPTY directory: {scratch}")
    if out_dir is not None and release._is_within(out_dir, scratch):
        raise PackagingError(f"the output directory must not be, or be inside, the extract-check scratch directory: "
                             f"{scratch}")
    for directory in protected:
        if release._is_within(scratch, directory):
            raise PackagingError(f"the extract-check scratch directory must not be inside a release or output "
                                 f"directory: {scratch}")


# --------------------------------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------------------------------

def write_update(new_zip: Path, names: list, dest: Path) -> None:
    """Copy the named entries of the NEW ZIP, in the order given, into a new ZIP (never overwrites). The compression
    rule is the packer's: the same probe over the first PROBE_BYTES of the entry, so an entry gets the method it has
    in the full ZIP."""
    with zipfile.ZipFile(new_zip) as source, zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_STORED,
                                                              allowZip64=True) as archive:
        for name in names:
            src_info = source.getinfo(name)
            with source.open(src_info) as stream:
                sample = stream.read(PROBE_BYTES)
            method = release._decide(name, src_info.file_size, lambda: sample).method
            info = release._zipinfo(name, method)
            info.file_size = src_info.file_size  # lets zipfile pick Zip64 up front for a huge entry
            if method == zipfile.ZIP_DEFLATED:
                try:
                    info._compresslevel = release.COMPRESS_LEVEL
                except AttributeError:
                    pass
            count = 0
            with source.open(src_info) as stream, archive.open(info, "w") as target:
                for block in iter(lambda: stream.read(CHUNK), b""):
                    count += len(block)
                    target.write(block)
            if count != src_info.file_size:
                raise PackagingError(f"{name}: read {count} bytes, expected {src_info.file_size}")


def read_sha_line(sha_path: Path, zip_name: str) -> str:
    try:
        text = sha_path.read_bytes().decode("ascii")
    except (OSError, UnicodeDecodeError) as exc:
        raise VerificationError(f"{sha_path.name}: {exc}") from exc
    lines = text.splitlines()
    match = SHA_LINE_RE.fullmatch(lines[0]) if len(lines) == 1 and text.endswith("\n") else None
    if not match or "\r" in text:
        raise VerificationError(f"{sha_path.name}: expected one line '<sha256>  <zip name>' with a final newline")
    if match.group(2) != zip_name:
        raise VerificationError(f"{sha_path.name}: names {match.group(2)!r}, expected {zip_name!r}")
    return match.group(1)


def verify_update(zip_path: Path, sha_path: Path, zip_name: str, old: dict, new: dict, old_version: str,
                  new_version: str) -> dict:
    """Prove that the update ZIP is exactly the difference between the two tables. Returns the update's table."""
    listed = read_sha_line(sha_path, zip_name)
    actual = sha256_file(zip_path)
    if actual != listed:
        raise VerificationError(f"SHA-256 mismatch: {zip_name} (listed {listed}, actual {actual})")
    table = {}
    try:
        with zipfile.ZipFile(zip_path) as archive:
            if archive.comment:
                raise VerificationError(f"{zip_name}: the archive carries a comment")
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if len(names) != len(set(names)):
                raise VerificationError(f"{zip_name}: duplicate entry names")
            for info in infos:
                try:
                    check_safe_name(info.filename)
                except PackagingError as exc:
                    raise VerificationError(f"{zip_name}: {exc}") from exc
                if info.is_dir() or info.flag_bits & 1:
                    raise VerificationError(f"{zip_name}: directory or encrypted entry {info.filename}")
                if info.compress_type not in ALLOWED_METHODS:
                    raise VerificationError(f"{zip_name}: {info.filename} uses compression method "
                                            f"{info.compress_type}; only STORED and DEFLATED are written")
                table[info.filename] = hash_entry(archive, info)
    except (zipfile.BadZipFile, OSError, release.zlib.error, NotImplementedError, EOFError, RuntimeError) as exc:
        raise VerificationError(f"{zip_name}: {exc}") from exc
    if not table:
        raise VerificationError(f"{zip_name}: the update holds no entry")
    removed = sorted(name for name in old if name not in new)
    if removed:
        raise VerificationError(f"entries of {old_version} that {new_version} lacks (an overlay cannot delete): {removed}")
    foreign = sorted(name for name in table if name not in new)
    if foreign:
        raise VerificationError(f"{zip_name}: entries that {new_version} does not have: {foreign}")
    wrong = sorted(name for name, value in table.items() if new[name] != value)
    if wrong:
        raise VerificationError(f"{zip_name}: entries whose bytes differ from {new_version}: {wrong}")
    same = sorted(name for name in table if old.get(name) == table[name])
    if same:
        raise VerificationError(f"{zip_name}: entries identical in {old_version} (not part of the difference): {same}")
    lacking = sorted(name for name, value in new.items() if name not in table and old.get(name) != value)
    if lacking:
        raise VerificationError(f"{zip_name}: {new_version} entries that are neither in the update nor identical in "
                                f"{old_version}: {lacking}")
    order = [name for name in new if name in table]
    if order != list(table):
        raise VerificationError(f"{zip_name}: entries are not in the order of the {new_version} ZIP")
    return table


def check_directory_content(directory: Path, zip_name: str, sha_name: str) -> None:
    stray = sorted(p.name for p in directory.iterdir() if p.name not in (zip_name, sha_name))
    if stray:
        raise VerificationError(f"{directory} holds files besides {zip_name} and {sha_name}: {stray}")


def summary(table: dict, old: dict, new: dict, old_version: str, new_version: str) -> list:
    lines = [f"  {size:>12,} B  {name}" for name, (size, _digest) in table.items()]
    lines.append(f"UPDATE_ZIP_VERIFIED {new_version} from {old_version}: {len(table)} entries in the update, "
                 f"{len(new) - len(table)} entries unchanged from {old_version}, {len(new)} entries in {new_version}")
    return lines


# --------------------------------------------------------------------------------------------------------------
# Extract check
# --------------------------------------------------------------------------------------------------------------

def extract_all(zip_path: Path, root: Path, overwrite: bool) -> None:
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            check_safe_name(info.filename)
            target = root.joinpath(*info.filename.split("/"))
            if root not in target.resolve().parents:
                raise VerificationError(f"{zip_path.name}: entry escapes the scratch directory: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with archive.open(info) as source, open(target, "wb" if overwrite else "xb") as sink:
                    shutil.copyfileobj(source, sink, CHUNK)
            except FileExistsError as exc:
                raise VerificationError(f"{info.filename} is extracted twice") from exc


def extract_check(old_zip: Path, update_zip: Path, new_zip_name: str, new: dict, scratch: Path, log=print) -> int:
    root = scratch.resolve()
    try:
        extract_all(old_zip, root, overwrite=False)
        extract_all(update_zip, root, overwrite=True)
    except (zipfile.BadZipFile, release.zlib.error, NotImplementedError, EOFError, RuntimeError) as exc:
        raise VerificationError(f"extract-check: a ZIP could not be read: {exc}") from exc
    found = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for filename in filenames:
            full = Path(dirpath, filename)
            found[full.relative_to(root).as_posix()] = full
    if set(found) != set(new):
        raise VerificationError(f"extracted files differ from {new_zip_name}: missing {sorted(set(new) - set(found))}, "
                                f"unexpected {sorted(set(found) - set(new))}")
    for name, path in sorted(found.items()):
        size, digest = new[name]
        if path.stat().st_size != size or sha256_file(path) != digest:
            raise VerificationError(f"extracted file differs from {new_zip_name}: {name}")
    log(f"extract-check OK: {len(found)} files identical to {new_zip_name} after extracting {update_zip.name} over "
        f"{old_zip.name}")
    return len(found)


# --------------------------------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------------------------------

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="old", metavar="OLD_DIR", required=True,
                        help="release directory (single-ZIP layout) the players already have")
    parser.add_argument("--to", dest="new", metavar="NEW_DIR", required=True,
                        help="release directory (single-ZIP layout) the update leads to")
    parser.add_argument("--out", metavar="OUT_DIR", help="output directory (build mode)")
    parser.add_argument("--force", action="store_true", help="replace an existing update in OUT_DIR")
    parser.add_argument("--verify-only", metavar="UPDATE_DIR", help="verify an existing update instead of building")
    parser.add_argument("--extract-check", metavar="SCRATCH",
                        help="extract OLD, then the update over it, into this EMPTY directory and compare with NEW")
    args = parser.parse_args(argv)
    if args.verify_only and (args.out or args.force):
        parser.error("--verify-only reads an existing directory; --out and --force do not apply")
    if not args.verify_only and not args.out:
        parser.error("--out is required (or use --verify-only)")
    return args


def run(args, log=print) -> int:
    old_dir, new_dir = Path(args.old), Path(args.new)
    verify_dir = Path(args.verify_only) if args.verify_only else None
    out_dir = verify_dir if verify_dir else Path(args.out)
    scratch = Path(args.extract_check) if args.extract_check else None
    # Cheap path checks first, before minutes of hashing.
    if verify_dir is None:
        check_out_dir(out_dir, old_dir, new_dir)
    if scratch is not None:
        check_scratch(scratch, [old_dir, new_dir, out_dir], out_dir)
    if old_dir.resolve() == new_dir.resolve():
        raise PackagingError("--from and --to are the same directory; an update needs two different releases")
    old_set, old = load_release(old_dir, "old", log)
    new_set, new = load_release(new_dir, "new", log)
    old_version, new_version = old_set.version, new_set.version
    if old_version == new_version:
        raise PackagingError(f"both releases are version {old_version}; an update needs two different versions")
    if version_key(new_version) < version_key(old_version):
        raise PackagingError(f"{new_version} is older than {old_version}; an update ZIP never rolls players back")
    zip_name, sha_name = update_zip_name(new_version, old_version), update_sha_name(new_version, old_version)
    final_zip, final_sha = out_dir / zip_name, out_dir / sha_name
    if verify_dir is not None:
        for path in (final_zip, final_sha):
            if not path.is_file():
                raise VerificationError(f"missing: {path}")
        check_directory_content(out_dir, zip_name, sha_name)
        table = verify_update(final_zip, final_sha, zip_name, old, new, old_version, new_version)
    else:
        names = plan_update(old, new)
        partial_zip, partial_sha = (Path(str(p) + ".partial") for p in (final_zip, final_sha))
        existing = [p for p in (final_zip, final_sha, partial_zip, partial_sha) if p.exists()]
        if existing and not args.force:
            raise PackagingError("refusing to overwrite existing output (pass --force): "
                                 + ", ".join(p.name for p in existing))
        missing = []  # directories this run creates, topmost first
        probe = out_dir
        while not probe.exists():
            missing.insert(0, probe)
            probe = probe.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        published = 0
        try:
            for stale in (partial_zip, partial_sha):
                stale.unlink(missing_ok=True)
            write_update(new_set.parts[0].path, names, partial_zip)
            partial_sha.write_text(f"{sha256_file(partial_zip)}  {zip_name}\n", encoding="ascii", newline="\n")
            table = verify_update(partial_zip, partial_sha, zip_name, old, new, old_version, new_version)
            os.replace(partial_zip, final_zip)
            published = 1
            os.replace(partial_sha, final_sha)
            published = 2
        except BaseException:
            if published == 1:
                for half in (final_zip, final_sha):
                    try:
                        half.unlink(missing_ok=True)
                    except OSError:
                        pass
                print(f"the update ZIP was renamed but its .sha256 was not: {zip_name} and {sha_name} were removed "
                      "again so that no inconsistent pair stays; rebuild with --force", file=sys.stderr)
            for leftover in (partial_zip, partial_sha):
                try:
                    leftover.unlink(missing_ok=True)
                except OSError:
                    pass
            for directory in reversed(missing):
                try:
                    directory.rmdir()  # only the directories this run created, only while empty
                except OSError:
                    break
            raise
        log(f"UPDATE_ZIP_BUILT {zip_name} {final_zip.stat().st_size} bytes")
    for line in summary(table, old, new, old_version, new_version):
        log(line)
    if scratch is not None:
        extract_check(old_set.parts[0].path, final_zip, new_set.parts[0].zip_name, new, scratch, log)
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except (PackagingError, OSError) as exc:  # OSError: unwritable --out, full disk, locked file, vanished input
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
