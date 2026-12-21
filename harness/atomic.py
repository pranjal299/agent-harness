"""Crash-safe writes for files the harness owns (lead round 22).

PromptCrash (arXiv 2612.18011) crashed Claude Code and Codex mid-run and found 185 bugs that cut success
by 71% on average; files written in place by scripts and saves were behind most of them, while the
built-in atomic edit tools caused none. A file written in place and cut off by a crash is left empty or
half written, and the next run reads it as if it were whole.

`write_text` writes to a hidden temporary file in the same folder, flushes it to disk and renames it over
the target, so a reader sees either the old file or the new one, never a part. A crash can leave the
temporary file behind; `is_temp` lets a folder listing skip it.
"""
from __future__ import annotations

import glob
import os
import stat
import tempfile
import time
from pathlib import Path

TMP_SUFFIX = ".hx-tmp"
STALE_S = 60

_UMASK = os.umask(0)
os.umask(_UMASK)


def is_temp(path: str | os.PathLike) -> bool:
    """True for a temporary file left by an interrupted write_text."""
    name = Path(path).name
    return name.startswith(".") and name.endswith(TMP_SUFFIX)


def _fsync_dir(d: Path) -> None:
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_text(path: str | os.PathLike, text: str, encoding: str | None = None, *, durable: bool = True,
               clean_stale: bool = False) -> None:
    """Replace the file at `path` with `text` in one step.

    A symlink is followed, so the link stays and its target is replaced. A file with more than one hard
    link is written in place instead, since a rename would split it from its other names. The file keeps
    its permission bits; a new file gets the usual ones (0666 less the umask). With `durable`, the data
    and the rename are flushed to disk before returning.
    """
    p = Path(path)
    if p.is_symlink():
        p = p.resolve()
    try:
        st = os.stat(p)
    except FileNotFoundError:
        st = None
    if clean_stale:  # temp files of this target left by a save that was killed, over a minute old
        for old in p.parent.glob("." + glob.escape(p.name) + ".*" + TMP_SUFFIX):
            try:
                if time.time() - old.stat().st_mtime > STALE_S:
                    old.unlink()
            except OSError:
                pass
    if st is not None and st.st_nlink > 1:
        with open(p, "w", encoding=encoding) as f:
            f.write(text)
            if durable:
                f.flush()
                os.fsync(f.fileno())
        return
    fd, tmp = tempfile.mkstemp(prefix="." + p.name + ".", suffix=TMP_SUFFIX, dir=p.parent)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as f:
            f.write(text)
            if durable:
                f.flush()
                os.fsync(f.fileno())
        os.chmod(tmp, stat.S_IMODE(st.st_mode) if st is not None else 0o666 & ~_UMASK)
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    if durable:
        _fsync_dir(p.parent)
