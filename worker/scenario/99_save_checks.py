"""A42, T79, T205: atomic save failure, render refresh, and bounded undo caches."""

from contextlib import closing
import io
import os
from pathlib import Path
from unittest.mock import patch

import zipfile
from session import CHECKPOINT_MEMBER, Session, read_journal, saving_path
from test_link import board_ops, freecad_save, fresh_model, read_only


def save_without_path(ctx):
    folder = Path(fresh_model(ctx.TESTDIR, "save-without-path")).parent
    with closing(Session(None)) as s:
        ctx.check("saving a model without a path leaves its revision and output alone",
                  s.save(folder) is None and s.rev == 0 and not list(folder.iterdir()))


def retry_failed_save(ctx):
    path = fresh_model(ctx.TESTDIR, "save-retry")
    with closing(Session(path)) as s:
        base = board_ops(300)
        s.sync(base)
        s.save()
        old_bytes = Path(path).read_bytes()
        old_meta, old_rev = dict(s.doc.Meta), s.rev
        extra = board_ops(200, rid="r2", bid="b2", origin=(400, 0, 0))
        s.sync(base + extra)
        failed = False
        with read_only(os.path.dirname(path)):
            try:
                s.save()
            except (OSError, RuntimeError):
                failed = True
        ctx.check("a failed save leaves the old revision, journal and file intact for retry",
                  failed and s.rev == old_rev and s.doc.Meta == old_meta and s.dirty
                  and Path(path).read_bytes() == old_bytes and not os.path.exists(saving_path(path)))
        s.save()
        journal = read_journal(path)
        ctx.check("retrying a failed save writes the edit at the next revision",
                  s.rev == old_rev + 1 and journal["rev"] == s.rev and journal["ops"] == base + extra
                  and not s.dirty)


def render_saves(ctx):
    path = fresh_model(ctx.TESTDIR, "save-render")
    with closing(Session(path)) as s:
        s.sync(board_ops(300))
        s.save(Path(path).parent)
        glb = Path(path).with_name("model.glb")
        first = glb.read_bytes()
        os.utime(glb, ns=(1_000_000_000, 1_000_000_000))
        old_mtime = glb.stat().st_mtime_ns
        s.save(glb.parent)
        ctx.check("saving an unchanged model reuses its render file", glb.stat().st_mtime_ns == old_mtime)
        with ctx.affects("b1"):
            s.sync(board_ops(400))
        s.save(glb.parent)
        ctx.check("saving changed geometry refreshes its render file", first != glb.read_bytes())


def autosave_limits(ctx):
    path = fresh_model(ctx.TESTDIR, "save-copy-count")
    with closing(Session(path)) as s, ctx.affects("b1"):
        for width in (200, 210, 220, 230):
            s.sync(board_ops(width))
            s.save()
        cache = s._autosaves
        with zipfile.ZipFile(path) as z:
            kept = z.read(CHECKPOINT_MEMBER) if CHECKPOINT_MEMBER in z.namelist() else None
        with zipfile.ZipFile(io.BytesIO(cache[-1][1])) as z:
            inner = z.namelist()
        # The cache holds FreeCAD's own save, before Napkin's additions, so a save's checkpoint (H468) holds none of
        # its own. Each width replaces the same op, so no earlier save is a prefix of this one and none is kept.
        ctx.check("autosave keeps exactly the three newest rebuild points in order",
                  [entries[0]["op"]["size"][0] for entries, _ in cache] == [210, 220, 230]
                  and "Document.xml" in inner and CHECKPOINT_MEMBER not in inner and kept is None)

    path = fresh_model(ctx.TESTDIR, "save-copy-bytes")
    with closing(Session(path)) as s:
        # Exercise the retention policy at the atomic writer's byte-return seam.
        older = b"a" * (8 * 1024 * 1024)
        newer = b"b" * (8 * 1024 * 1024)
        with patch.object(s, "_write", side_effect=(older, newer, b"x")):
            s.save()
            s.save()
            at_limit = [data for _, data in s._autosaves]
            s.save()
        ctx.check("autosave evicts the oldest copy only when totals exceed 16 MiB",
                  at_limit == [older, newer] and [data for _, data in s._autosaves] == [newer, b"x"])


def revision_window(ctx):
    path = fresh_model(ctx.TESTDIR, "save-recent-revisions")
    with closing(Session(path)) as s:
        ops = board_ops(300)
        s.sync(ops)
        with patch("session.time.perf_counter", side_effect=(32.12528, 33.36285)):
            elapsed = s.save()
        ctx.check("save reports its elapsed time in milliseconds to the worker log", elapsed == 1237.6, elapsed)
        for _ in range(51):
            s.save()
        ctx.check("save keeps the last 50 revisions for FreeCAD's open copy",
                  sorted(s.rev_ops) == list(range(3, 53)) and all(
                      [entry["op"] for entry in entries] == ops for entries in s.rev_ops.values()))


def save_after_outside_open(ctx):
    path = fresh_model(ctx.TESTDIR, "save-after-freecad")
    with closing(Session(path)) as s:
        s.sync(board_ops(300))
        s.save()
    freecad_save(path)
    with closing(Session(path)) as s:
        was_external = s.external
        s.save()
        ctx.check("saving FreeCAD's edit marks the revision as Napkin's and keeps its undo floor",
                  was_external and not s.external and s.undo_floor == 2 and read_journal(path)["floor"] == 2)


def run(ctx):
    save_without_path(ctx)
    retry_failed_save(ctx)
    render_saves(ctx)
    autosave_limits(ctx)
    revision_window(ctx)
    save_after_outside_open(ctx)
