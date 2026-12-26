"""FM-AUDIT-EXPORT 1.3 — filesystem snapshot and symlink-safe file access (no Git needed).

A snapshot records EVERY entry under the source root — candidates, excluded cache/temp files, files with
secret-looking names (stat only, never read), symlinks (target text, never followed), directories — with
type, size, mtime_ns, device, inode and (for readable regular files) SHA-256.  Two snapshots are compared
with `diff_snapshots`: additions, deletions, content/metadata changes, renames and type changes.

All access goes through directory file descriptors with O_NOFOLLOW, so a file or directory that is
replaced by a symlink between two steps can never be followed: the open fails (ELOOP / ENOTDIR) or the
(device, inode) check fails.  POSIX only (Linux/macOS).
"""
from __future__ import annotations

import datetime as dt
import errno
import hashlib
import os
import stat
from pathlib import PurePosixPath

MB = 1024 * 1024
O_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
O_FILE = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0)


def fs_type(path) -> str | None:
    """Filesystem type of the mount that holds `path` (Linux /proc/self/mountinfo); None if unknown."""
    try:
        real = os.path.realpath(str(path))
        best, typ = "", None
        with open("/proc/self/mountinfo", encoding="utf-8") as f:
            for line in f:
                left, _, right = line.partition(" - ")
                mp = left.split()[4].replace("\\040", " ")
                if (real == mp or real.startswith(mp.rstrip("/") + "/")) and len(mp) >= len(best):
                    best, typ = mp, right.split()[0]
        return typ
    except OSError:
        return None


def inode_stable(path) -> bool:
    """FUSE filesystems (e.g. rclone) hand out synthetic inode numbers that can change between two walks
    of the same unchanged file. There (dev, inode) is not used as identity; content hashes still are."""
    t = fs_type(path)
    return not (t or "").startswith("fuse")


def ident(e: dict, stable: bool) -> dict:
    # ctime_ns cannot be reset by an ordinary writer, unlike mtime_ns. Keep it on FUSE too.
    keys = ("size", "mtime_ns", "ctime_ns", "dev", "ino", "mode") if stable else (
        "size", "mtime_ns", "ctime_ns", "mode")
    return {k: e[k] for k in keys}


class RaceError(Exception):
    """The filesystem changed under us (entry replaced, symlink swapped in, inode changed)."""


def open_root(root) -> tuple[int, os.stat_result]:
    fd = os.open(str(root), O_DIR)
    return fd, os.fstat(fd)


def open_nofollow(root_fd: int, rel: str) -> int:
    """Open root/rel for reading without following ANY symlink on the way. Raises RaceError."""
    parts = PurePosixPath(rel).parts
    if not parts or any(p in ("..", "/", "") for p in parts):
        raise RaceError(f"unsafe relative path {rel!r}")
    fd = os.dup(root_fd)
    try:
        for comp in parts[:-1]:
            try:
                nfd = os.open(comp, O_DIR, dir_fd=fd)
            except OSError as e:
                if e.errno in (errno.ELOOP, errno.ENOTDIR, errno.ENOENT):
                    raise RaceError(f"{rel}: directory component {comp!r} replaced or missing ({e.strerror})")
                raise
            os.close(fd)
            fd = nfd
        try:
            ffd = os.open(parts[-1], O_FILE, dir_fd=fd)
        except OSError as e:
            if e.errno in (errno.ELOOP, errno.ENOENT, errno.ENOTDIR):
                raise RaceError(f"{rel}: file replaced by symlink or missing ({e.strerror})")
            raise
        st = os.fstat(ffd)
        if not stat.S_ISREG(st.st_mode):
            os.close(ffd)
            raise RaceError(f"{rel}: not a regular file any more")
        return ffd
    finally:
        os.close(fd)


def sig(st: os.stat_result) -> dict:
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
            "dev": st.st_dev, "ino": st.st_ino, "mode": stat.S_IMODE(st.st_mode)}


def hash_fd(fd: int, sink=None) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    while True:
        b = os.read(fd, MB)
        if not b:
            break
        h.update(b); n += len(b)
        if sink is not None:
            sink.write(b)
    return h.hexdigest(), n


def fs_snapshot(root, *, no_read=lambda rel, name: False, max_entries: int = 200_000) -> dict:
    """Full snapshot of everything under `root`. `no_read(rel, name)` -> True: stat only (never opened)."""
    rfd, rst = open_root(root)
    stable = inode_stable(root)
    entries: dict[str, dict] = {}

    def walk(dfd: int, prefix: str):
        for name in sorted(os.listdir(dfd)):
            if len(entries) >= max_entries:
                raise RaceError(f"more than {max_entries} entries under the source root")
            rel = prefix + name
            st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
            if stat.S_ISLNK(st.st_mode):
                entries[rel] = {"type": "symlink", "target": os.readlink(name, dir_fd=dfd), **sig(st)}
            elif stat.S_ISDIR(st.st_mode):
                entries[rel] = {"type": "dir", **sig(st)}
                try:
                    cfd = os.open(name, O_DIR, dir_fd=dfd)
                except OSError as e:
                    raise RaceError(f"{rel}/: directory replaced during snapshot ({e.strerror})")
                try:
                    cst = os.fstat(cfd)
                    if stable and (cst.st_dev, cst.st_ino) != (st.st_dev, st.st_ino):
                        raise RaceError(f"{rel}/: directory replaced during snapshot")
                    walk(cfd, rel + "/")
                finally:
                    os.close(cfd)
            elif stat.S_ISREG(st.st_mode):
                e = {"type": "file", **sig(st), "sha256": None}
                if not no_read(rel, name):
                    try:
                        ffd = os.open(name, O_FILE, dir_fd=dfd)
                    except OSError as ex:
                        raise RaceError(f"{rel}: replaced during snapshot ({ex.strerror})")
                    try:
                        st2 = os.fstat(ffd)
                        if ident(sig(st2), stable) != ident(sig(st), stable) or not stat.S_ISREG(st2.st_mode):
                            raise RaceError(f"{rel}: replaced during snapshot")
                        e["sha256"], n = hash_fd(ffd)
                        st3 = os.fstat(ffd)
                        if n != st.st_size or ident(sig(st3), stable) != ident(sig(st2), stable):
                            raise RaceError(f"{rel}: changed while being hashed")
                    finally:
                        os.close(ffd)
                entries[rel] = e
            else:
                entries[rel] = {"type": "other", **sig(st)}

    try:
        walk(rfd, "")
    finally:
        os.close(rfd)
    return {"root_dev": rst.st_dev, "root_ino": rst.st_ino, "root_sig": sig(rst),
            "inode_stable": stable, "fs_type": fs_type(root),
            "entries": entries, "count": len(entries),
            "taken_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")}


def _content(e: dict):
    return (e["type"], e.get("sha256"), e["size"]) if e["type"] == "file" else (e["type"], e.get("target"))


def diff_snapshots(a: dict, b: dict) -> dict:
    """Additions, deletions, modifications, renames, type changes. (dev, inode) is used only when both
    snapshots say inode numbers are stable on that filesystem; content hashes are always compared."""
    stable = a.get("inode_stable", True) and b.get("inode_stable", True)
    ea, eb = a["entries"], b["entries"]
    added = sorted(set(eb) - set(ea))
    deleted = sorted(set(ea) - set(eb))
    modified, type_changed = [], []
    for p in sorted(set(ea) & set(eb)):
        x, y = ea[p], eb[p]
        if x["type"] != y["type"]:
            type_changed.append(p)
        elif _content(x) != _content(y) or ident(x, stable) != ident(y, stable):
            # Compare metadata for directories, symlinks and files alike.
            modified.append(p)
    renamed = []
    for d in list(deleted):
        x = ea[d]
        for n in added:
            y = eb[n]
            if (stable and (x["dev"], x["ino"]) == (y["dev"], y["ino"])) or (x["type"] == "file" and x.get("sha256") and _content(x) == _content(y)):
                renamed.append([d, n]); break
    if (a.get("root_sig") is not None and b.get("root_sig") is not None
            and ident(a["root_sig"], stable) != ident(b["root_sig"], stable)):
        modified.append("<source root metadata changed>")
    if stable and (a.get("root_ino") != b.get("root_ino") or a.get("root_dev") != b.get("root_dev")):
        type_changed.append("<source root replaced>")
    changed = bool(added or deleted or modified or type_changed)
    return {"changed": changed, "added": added, "deleted": deleted, "modified": modified,
            "renamed": renamed, "type_changed": type_changed, "inode_identity_used": stable}
