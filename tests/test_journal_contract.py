"""An engine that undoes its own journal records must be able to find in them
every field its undo path looks for.

Six defects in Rounds 86-90 all had this shape: one side wrote a record, the
other side read a field that was never written.  Round 86 fixed the *signature*
half of that (``_install_inner`` arguments); this file covers the *data* half.

The comparison is per event, not per class.  That distinction matters and was
found the hard way: a first version compared "every key this class writes"
against "every key this class reads", and a mutation that deleted
``quarantine`` from ``MOD_UNINSTALLED`` survived, because ``MODS_HANDOVER`` in
the same class still wrote a key with that name.  A union of keys cannot tell
which record carries which field, and "the key is on the wrong event" is exactly
the bug that produced a user-visible ``E_UNKNOWN``.

Which event a read belongs to comes from the variable name: the undo code names
the record it is undoing ``uninst``, ``inst`` or ``hand``.  If a future helper
picks a different name the scan sees fewer reads, so
``test_the_scan_actually_finds_both_sides`` fails rather than passing quietly.

What this cannot catch is a reader that branches on a key's *value* being
correct.  That needs behaviour, and lives in test_rollback_ownership.py.
"""

import ast
import io
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ENGINES = (
    ("deckymod/engine.py", "Engine"),
    ("deckymod/smapi.py", "FileDropEngine"),
    ("deckymod/root_merge.py", "RootMergeEngine"),
)

# The paths that read a journal record. Kept explicit: a new undo helper has to
# be added here, which is the moment someone should think about its keys.
UNDO_PATHS = ("_rollback_inner", "_undo_uninstall", "_undo_install")

# The variable name the undo code gives the record it is undoing. This is the
# convention the three engines already follow, and it is what ties a read to one
# event instead of to all of them.
VAR_EVENT = {
    "uninst": "MOD_UNINSTALLED",
    "inst": "MOD_INSTALLED",
    "hand": "MODS_HANDOVER",
    "hands": "MODS_HANDOVER",
}

# Every row carries these no matter which engine wrote it -- Journal.record lays
# down ``event`` and ``txn``, Journal.begin adds ``op`` and ``plan``, and
# Journal.committed adds ``detail``. They are the journal's contract, not the
# engine's, so the engine does not have to declare them.
JOURNAL_ALWAYS = frozenset({"event", "txn", "op", "plan", "detail"})

# Journal calls that write fields onto a row. ``begin``/``committed`` write
# ``plan``/``detail``, which are already in JOURNAL_ALWAYS.
WRITE_CALLS = ("record", "begin", "committed", "rolled_back", "rollback_failed")


def _read(rel):
    """Read a repository file, closing the handle (the suite surfaces warnings)."""
    with io.open(os.path.join(REPO, rel), encoding="utf-8") as fh:
        return fh.read()


def _module(rel):
    return ast.parse(_read(rel))


def _class(rel, name):
    for node in ast.walk(_module(rel)):
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    raise AssertionError("no class %s in %s" % (name, rel))


def _methods(rel, cls_name):
    return [n for n in _class(rel, cls_name).body if isinstance(n, ast.FunctionDef)]


def keys_written_per_event(rel, cls_name):
    """{"MOD_UNINSTALLED": {"packageId", ...}, ...} for one class."""
    out = {}
    for fn in _methods(rel, cls_name):
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            if not (isinstance(f, ast.Attribute) and f.attr in WRITE_CALLS):
                continue
            if not (isinstance(f.value, ast.Attribute) and f.value.attr == "journal"):
                continue
            if f.attr != "record":
                continue  # begin/committed/rolled_back write only journal-owned keys
            if not (node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                continue
            event = node.args[0].value
            out.setdefault(event, set()).update(
                kw.arg for kw in node.keywords if kw.arg)
    return out


def keys_read_per_event(rel, cls_name):
    """{"MOD_UNINSTALLED": {"quarantine", ...}, ...} the undo paths look for."""
    out = {}
    for fn in _methods(rel, cls_name):
        if fn.name not in UNDO_PATHS:
            continue
        for node in ast.walk(fn):
            var = key = None
            if isinstance(node, ast.Subscript):
                base, sl = node.value, node.slice
                if (isinstance(base, ast.Name) and base.id in VAR_EVENT
                        and isinstance(sl, ast.Constant) and isinstance(sl.value, str)):
                    var, key = base.id, sl.value
            elif isinstance(node, ast.Call):
                f = node.func
                if (isinstance(f, ast.Attribute) and f.attr == "get"
                        and isinstance(f.value, ast.Name) and f.value.id in VAR_EVENT
                        and node.args and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)):
                    var, key = f.value.id, node.args[0].value
            if var and key:
                out.setdefault(VAR_EVENT[var], set()).add(key)
    return out


class TestAnEngineCanUndoWhatItWrote(unittest.TestCase):
    def test_the_scan_actually_finds_both_sides(self):
        """A silent zero here would make every other test in this file vacuous."""
        for rel, cls in ENGINES:
            with self.subTest(engine=cls):
                written = keys_written_per_event(rel, cls)
                read = keys_read_per_event(rel, cls)
                self.assertTrue(written, "%s writes no journal events" % cls)
                self.assertTrue(read,
                                "%s has no undo path the scan can see -- was a "
                                "reader renamed?" % cls)

    def test_every_field_an_undo_path_reads_is_written_on_that_same_event(self):
        for rel, cls in ENGINES:
            with self.subTest(engine=cls):
                written = keys_written_per_event(rel, cls)
                read = keys_read_per_event(rel, cls)
                problems = []
                for event, wanted in sorted(read.items()):
                    have = written.get(event, set())
                    missing = sorted(wanted - have - JOURNAL_ALWAYS)
                    if missing:
                        problems.append("%s: undo reads %s but that event only "
                                        "carries %s"
                                        % (event, missing, sorted(have) or "nothing"))
                self.assertEqual(
                    problems, [],
                    "%s undoes records it cannot fully read -- this is the shape "
                    "of defects G: %s" % (cls, "; ".join(problems)))

    def test_an_event_an_undo_path_handles_is_an_event_the_class_writes(self):
        """The undo path must not branch on an event this engine never emits."""
        for rel, cls in ENGINES:
            with self.subTest(engine=cls):
                written = keys_written_per_event(rel, cls)
                read = keys_read_per_event(rel, cls)
                orphans = sorted(set(read) - set(written))
                self.assertEqual(
                    orphans, [],
                    "%s has undo code for %s, which it never writes"
                    % (cls, orphans))

    def test_no_engine_inherits_another_engines_undo_path(self):
        """The inverse guard: an inherited undo path was written for other records.

        ``handover`` is the documented exception -- it is delegated on purpose
        through ``super()._rollback_inner(txn)`` and its records are written by
        ``_handover_inner``, which all three engines do implement.
        """
        defines = {}
        for rel, _ in ENGINES:
            for node in ast.walk(_module(rel)):
                if isinstance(node, ast.ClassDef):
                    for fn in node.body:
                        if isinstance(fn, ast.FunctionDef) and fn.name == "_rollback_inner":
                            defines[node.name] = rel
        for _, cls in ENGINES:
            with self.subTest(engine=cls):
                self.assertIn(cls, defines,
                              "%s has no _rollback_inner of its own, so it is "
                              "undoing records another engine wrote" % cls)

    def test_the_delegation_to_the_parent_is_still_there(self):
        """RootMergeEngine must hand handover back, not pretend to undo it."""
        src = _read("deckymod/root_merge.py")
        fn = None
        for node in ast.walk(_module("deckymod/root_merge.py")):
            if isinstance(node, ast.ClassDef) and node.name == "RootMergeEngine":
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name == "_rollback_inner":
                        fn = item
        self.assertIsNotNone(fn, "RootMergeEngine._rollback_inner is gone")
        body = ast.get_source_segment(src, fn) or ""
        self.assertIn("MODS_HANDOVER", body)
        self.assertIn("super()._rollback_inner(txn)", body)


if __name__ == "__main__":
    unittest.main()
