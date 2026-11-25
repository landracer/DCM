# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Guarded filesystem destruction helpers.

Every destructive operation in this codebase must go through these helpers.
The original ``restore_backup`` implementations could be talked into deleting
an entire server install by passing a crafted ``backup_name`` (path traversal
like ``../../DayZServer`` or a file instead of a directory). ``safe_rmtree``
and ``safe_restore`` make the two invariants structural:

* a deletion target must resolve *strictly inside* an explicitly allowed root;
* a restore source must be an existing *directory* strictly inside a backup
  root, and must not be an ancestor/descendant of its destination.
"""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

PathLike = Union[str, Path]

# Timestamp embedded in generated backup names, e.g.
# backup_20261124_210431 / storage_1_enoch_20261124_210431.
BACKUP_NAME_TS_RE = re.compile(r"(20\d{2})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})")


class UnsafePathError(ValueError):
    """Raised when a destructive operation's guards reject its inputs."""


def _resolve(path: PathLike, *, label: str) -> Path:
    resolved = Path(path)
    if not str(resolved).strip():
        raise UnsafePathError(f"{label}: empty path refused")
    try:
        return resolved.resolve(strict=False)
    except OSError as exc:  # pragma: no cover - exotic filesystems
        raise UnsafePathError(f"{label}: cannot resolve {path!r}: {exc}") from exc


def assert_within(path: PathLike, root: PathLike, *, label: str = "path") -> Path:
    """Resolve *path* and require it to be strictly inside *root*.

    Returns the resolved path. Raises :class:`UnsafePathError` when *path*
    equals *root* or escapes it (``..`` traversal, symlink escapes, absolute
    redirects). The check operates on fully resolved paths so symlink tricks
    cannot bypass it.
    """
    target = _resolve(path, label=label)
    allowed = _resolve(root, label=f"{label} root")
    if target == allowed:
        raise UnsafePathError(
            f"{label}: refusing to operate on the root itself ({allowed})"
        )
    try:
        target.relative_to(allowed)
    except ValueError as exc:
        raise UnsafePathError(
            f"{label}: {target} is not inside the allowed root {allowed}"
        ) from exc
    return target


def safe_rmtree(path: PathLike, must_be_under: PathLike, *, label: str = "target") -> None:
    """Delete *path* only when it sits strictly inside *must_be_under*.

    Raises :class:`UnsafePathError` instead of deleting when the guard fails.
    A missing path is a no-op (idempotent).

    Containment rules:
      * Regular files/dirs: the fully resolved path must be strictly inside
        the allowed root (traversal and symlink escapes are refused).
      * Symlinks: the *link's own location* (parent, resolved) must sit
        inside the allowed root; the link is then unlinked without ever
        following or deleting its target. This keeps the common DayZ pattern
        (instance-root symlinks pointing at the base install) deletable while
        making traversal tricks like ``root/../../etc`` impossible, because
        any path containing ``..`` resolves outside the root.
    """
    raw = Path(path)
    if not str(raw).strip():
        raise UnsafePathError(f"{label}: empty path refused")
    allowed = _resolve(must_be_under, label=f"{label} root")

    if raw.is_symlink():
        link_parent = _resolve(raw.parent, label=label)
        try:
            link_parent.relative_to(allowed)
        except ValueError as exc:
            raise UnsafePathError(
                f"{label}: symlink {raw} is not inside the allowed root {allowed}"
            ) from exc
        raw.unlink()
        return

    target = assert_within(raw, allowed, label=label)
    if not target.exists():
        return
    if not target.is_dir():
        raise UnsafePathError(f"{label}: {target} exists but is not a directory")
    shutil.rmtree(target)


def safe_restore(
    source: PathLike,
    destination: PathLike,
    backup_root: PathLike,
) -> None:
    """Restore backup directory *source* onto *destination*, guarded.

    Guards (all raise :class:`UnsafePathError`):
      * *source* must be an existing directory;
      * *source* must resolve strictly inside *backup_root* (blocks traversal
        and "backup" files/folders anywhere else on disk);
      * *destination* must not be inside *source* (would delete itself);
      * *destination* must not be an ancestor of *source* (same reason).
    """
    src = _resolve(source, label="backup source")
    backups = _resolve(backup_root, label="backup root")
    dst = _resolve(destination, label="restore destination")

    if not src.exists():
        raise UnsafePathError(f"backup source does not exist: {src}")
    if not src.is_dir():
        raise UnsafePathError(f"backup source is not a directory: {src}")
    if src == backups:
        raise UnsafePathError("backup source is the backup root itself")
    try:
        src.relative_to(backups)
    except ValueError as exc:
        raise UnsafePathError(
            f"backup source {src} is not inside the backup directory {backups}"
        ) from exc
    try:
        dst.relative_to(src)
        raise UnsafePathError(
            f"restore destination {dst} is inside the backup source {src}"
        )
    except ValueError:
        pass
    try:
        src.relative_to(dst)
        raise UnsafePathError(
            f"backup source {src} is inside the restore destination {dst}"
        )
    except ValueError:
        pass

    if dst.exists() or dst.is_symlink():
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        else:
            shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(str(src), str(dst))


def backup_name_timestamp(name: PathLike) -> Optional[datetime]:
    """Parse the ``YYYYMMDD_HHMMSS`` timestamp embedded in a backup name.

    Returns None when the name carries no parsable timestamp; callers should
    fall back to mtime only in that case.
    """
    match = BACKUP_NAME_TS_RE.search(Path(name).name)
    if not match:
        return None
    year, month, day, hour, minute, second = (int(g) for g in match.groups())
    try:
        return datetime(year, month, day, hour, minute, second)
    except ValueError:
        return None


def backup_age_reference(path: PathLike) -> datetime:
    """Return the age reference for a backup: name timestamp when present.

    Retention must key off *when the backup was taken*. File mtimes lie: a
    restore, a rsync, or copying a backup archive onto disk refreshes mtimes
    and would keep ancient backups (or, in the opposite direction, mtime-only
    sorting can delete the newest real backup).
    """
    p = Path(path)
    stamp = backup_name_timestamp(p)
    if stamp is not None:
        return stamp
    try:
        return datetime.fromtimestamp(p.stat().st_mtime)
    except OSError:
        return datetime.min

