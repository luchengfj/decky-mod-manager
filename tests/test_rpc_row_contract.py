"""Round 92: the RPC boundary between what an engine writes and what the panel
is allowed to read.

Round 91 made "what the engine writes" and "what the undo path reads" a checked
rule for the journal. This is the same question one layer out. `status()` builds
a per-mod row dict per engine, `src/types.ts` declares what a row may contain,
and nothing compared the two.

The cost of not comparing them, found the hard way: `root_merge` has computed
`present` ("are the files this install placed still on disk?") since Round 87.
Because `ModListEntry` never declared the field, no code could read it, so a mod
whose folder was deleted outside the plugin -- Steam's "verify integrity", a
manual cleanup -- rendered as installed and healthy. The engine answered a
question no one could ask.

These tests read the literal dicts rather than running the engines, because the
question is about the declared shape, not about any one install.
"""
import ast
import io
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


def _row_keys(rel, funcname, anchor):
    """Keys of the dict inside `funcname` that builds a per-mod row.

    `anchor` is a key that only the mod-row dict carries, so this cannot
    accidentally return an unrelated dict in the same function.
    """
    src = _read(rel)
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.FunctionDef) and node.name == funcname:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Dict):
                    keys = {k.value for k in sub.keys
                            if isinstance(k, ast.Constant)
                            and isinstance(k.value, str)}
                    if anchor in keys:
                        return keys
    return set()


def _file_drop_row_keys():
    keys = _row_keys("deckymod/manifest.py", "scan_installed_mods", "dir")
    # The base row is {"dir": name}; everything else arrives via entry.update().
    src = _read("deckymod/manifest.py")
    i = src.find("entry.update({")
    if i >= 0:
        keys |= set(re.findall(r'"(\w+)":', src[i:src.find("})", i)]))
    # loaderlog.annotate() copies the row and adds the load_* fields.
    keys |= {"load_status", "load_version", "load_author", "load_note",
             "load_reason", "load_missing_ids"}
    return keys


def _root_merge_row_keys():
    return _row_keys("deckymod/root_merge.py", "status", "packageId")


def _declared_keys():
    """Field names declared on ModListEntry."""
    ts = _read("src/types.ts")
    i = ts.find("export interface ModListEntry")
    if i < 0:
        return set()
    return set(re.findall(r"^\s{2}(\w+)\??:", ts[i:ts.find("\n}", i)], re.M))


class TestTheScanActuallyFindsBothSides(unittest.TestCase):
    """A contract test that silently compares two empty sets always passes."""

    def test_each_engine_row_has_fields(self):
        for name, keys in (("file_drop", _file_drop_row_keys()),
                           ("root_merge", _root_merge_row_keys())):
            self.assertTrue(len(keys) > 5, "%s row parse produced %r" % (name, keys))

    def test_the_type_declaration_has_fields(self):
        self.assertTrue(len(_declared_keys()) > 10, _declared_keys())


class TestEveryFieldARowCarriesIsReadable(unittest.TestCase):
    """The rule: an engine must not ship a field the panel cannot name."""

    def test_file_drop_writes_nothing_undeclared(self):
        missing = _file_drop_row_keys() - _declared_keys()
        self.assertEqual(set(), missing,
                         "file_drop writes fields ModListEntry does not declare: %r"
                         % (sorted(missing),))

    def test_root_merge_writes_nothing_undeclared(self):
        missing = _root_merge_row_keys() - _declared_keys()
        self.assertEqual(set(), missing,
                         "root_merge writes fields ModListEntry does not declare: %r"
                         % (sorted(missing),))


class TestTheFieldThatWasInvisible(unittest.TestCase):
    """Round 92's actual finding, pinned so it cannot come back."""

    def test_present_is_declared(self):
        self.assertIn("present", _declared_keys())

    def test_present_is_what_root_merge_actually_writes(self):
        self.assertIn("present", _root_merge_row_keys())

    def test_present_is_optional_so_an_engine_can_not_track_it(self):
        # Absent must not read as false: file_drop rows have no `present`, and
        # the panel must stay silent for them rather than claiming files are gone.
        ts = _read("src/types.ts")
        i = ts.find("export interface ModListEntry")
        block = ts[i:ts.find("\n}", i)]
        # assertRegex would need (?m); an exact substring states the rule better.
        self.assertIn("\n  present?: boolean;", block)

    def test_the_panel_reads_it_as_strictly_false(self):
        src = _read("src/index.tsx")
        self.assertIn("if (m.present === false)", src)
        # `if (!m.present)` would fire for file_drop, where the field is absent.
        self.assertNotIn("if (!m.present)", src)


class TestPackageIdIsTheRootMergeSpelling(unittest.TestCase):
    """The other half of the same gap: root_merge names a mod differently."""

    def test_root_merge_rows_carry_package_id(self):
        self.assertIn("packageId", _root_merge_row_keys())

    def test_package_id_is_declared(self):
        self.assertIn("packageId", _declared_keys())


if __name__ == "__main__":
    unittest.main()
