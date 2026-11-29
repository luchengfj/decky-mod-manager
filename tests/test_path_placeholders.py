"""Every key a descriptor puts in ``paths`` must reach something that reads it.

Round 43 taught ``paths.resolve`` to read four folder names out of the
descriptor's ``paths`` block, and Round 105 found it had stopped there: the
block carries fourteen keys, ``state_file`` and ``state_staging`` among them,
and those two were computed from a hard-coded RimWorld path while the declared
value was discarded without a word.

    $ .decky-probe/_r105_probe.py     (before the fix)
    BOGUS descriptor says /nowhere/BOGUS.xml
    resolve() answers  .../xdg/unity3d/Ludeon Studios/.../Config/ModsConfig.xml
    DESCRIPTOR WINS?   False

Nothing was broken by that, because the two spellings happened to agree. That is
precisely why it survived six rounds of audits: a descriptor that reads like a
fact and is silently ignored looks exactly like one that works.

The rule this file enforces
---------------------------
For every key declared in any descriptor's ``paths`` block, one of:

  * something in ``main.py``/``deckymod/*.py`` reads it, or
  * it is named in ``EXEMPT`` below, together with a ``why`` line that says who
    produces the value instead -- and that line has to name a real symbol that
    the named file really defines.

The second half matters. Round 99 had a mutation survive because a prose ``why``
was never parsed by anything: a name appearing somewhere near a claim is not
evidence for the claim. ``TestTheExemptionsAreLoadBearing`` parses each reason
the same way that round ended up doing.

What this file does NOT check
-----------------------------
That the value is the RIGHT one. ``state_file`` could point at a real file with
the wrong name and everything here would still pass. The runtime behaviour is
covered by ``TestTheDescriptorValueIsTheOneThatWins`` below, which feeds a
deliberately wrong path through and demands it come back.
"""

import ast
import io
import json
import os
import re
import unittest

import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_mvp import _TreeMixin  # noqa: E402  (needs the path above)
REPO = os.path.dirname(HERE)
GAMES = os.path.join(REPO, "registry", "games")
BACKEND = ("main.py", os.path.join("deckymod", "paths.py"),
           os.path.join("deckymod", "root_merge.py"),
           os.path.join("deckymod", "engine.py"),
           os.path.join("deckymod", "smapi.py"))

#: ``paths`` keys with no reader, and who owns the value instead.
#: The ``why`` must have the shape ``<file>.py:<symbol>() -- reason``, because
#: ``TestTheExemptionsAreLoadBearing`` opens the file and looks for the symbol.
EXEMPT = {
    "game_root": "deckymod/paths.py:resolve() -- computed from the Steam "
                 "libraryfolders.vdf and the appmanifest; a descriptor that "
                 "declared a different one could point outside its own install.",
    "journal": "deckymod/engine.py:_default_journal() -- lives under "
               "DECKY_PLUGIN_RUNTIME_DIR so it survives the game being "
               "reinstalled, and so one game's journal cannot sit inside "
               "another game's folder.",
    "snapshots": "deckymod/journal.py:snapshot_dir() -- same reasoning as "
                 "journal: inside the plugin's data dir, not the game's, and "
                 "keyed by transaction id.",
    "proton_prefix": "deckymod/paths.py:resolve() -- hard-coded None on purpose "
                     "(step 9), because proton_prefix_write is false in every "
                     "descriptor and no code path enters a prefix in this "
                     "version.",
    "notes": "deckymod/paths.py:_layout_value() -- prose for a human reading "
             "the descriptor; see the Round 43 docstring.",
    "protected_note": "deckymod/root_merge.py:_protected() -- prose beside the "
                      "list it explains.",
    "write_roots_note": "deckymod/root_merge.py:_write_roots() -- prose beside "
                        "the list it explains.",
}

#: Keys a reader is known to exist for. Kept explicit so that a new key arriving
#: in a descriptor fails the suite instead of quietly joining the exempt list.
READ = (
    "mod_root", "staging", "quarantine",                 # paths.resolve (_layout_value)
    "write_roots", "protected",                          # root_merge
    "state_file", "state_staging",                       # paths.resolve, Round 105
)
#: ``_layout_value`` also accepts a ``disabled`` key, but no descriptor declares
#: one -- it falls back to ``_LAYOUT_DEFAULTS``. Listed here so the next person
#: does not read its absence from READ as an oversight.
READ_BUT_UNDECLARED = ("disabled",)


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


def _descriptor_paths_keys():
    """{key: [(file, block)]} for every key declared under a ``paths`` block."""
    out = {}
    for name in sorted(os.listdir(GAMES)):
        if not name.endswith(".json"):
            continue
        with io.open(os.path.join(GAMES, name), encoding="utf-8") as f:
            doc = json.load(f)
        block = doc.get("paths") or {}
        if not isinstance(block, dict):
            continue
        for key in block:
            out.setdefault(key, []).append(name)
    return out


def _reader_hits():
    """{key: count} for string literals in the backend that name the key."""
    text = "\n".join(_read(rel) for rel in BACKEND)
    keys = _descriptor_paths_keys()
    return {k: len(re.findall(r'["\']%s["\']' % re.escape(k), text)) for k in keys}


class TestTheScanFindsBothSides(unittest.TestCase):
    def test_the_descriptors_declare_a_real_number_of_keys(self):
        keys = _descriptor_paths_keys()
        self.assertGreaterEqual(len(keys), 12, sorted(keys))
        # and each one is declared somewhere concrete, not conjured
        for key, files in keys.items():
            self.assertTrue(files, key)

    def test_the_reader_scan_is_not_vacuous(self):
        hits = _reader_hits()
        self.assertGreater(sum(1 for n in hits.values() if n), 4, hits)

    def test_the_two_sides_overlap_on_the_keys_this_file_is_about(self):
        keys = set(_descriptor_paths_keys())
        self.assertLessEqual(set(READ), keys,
                             "READ names a key no descriptor declares")
        self.assertEqual(set(), set(READ) & set(EXEMPT),
                         "a key cannot be both read and exempt")


class TestEveryDeclaredKeyIsAccountedFor(unittest.TestCase):
    def test_no_key_is_both_unread_and_unexplained(self):
        keys = set(_descriptor_paths_keys())
        accounted = set(READ) | set(EXEMPT)
        missing = sorted(keys - accounted)
        self.assertEqual(
            [], missing,
            "these `paths` keys are declared by a descriptor, read by nothing, "
            "and not explained: %s. Either wire them up or add them to EXEMPT "
            "with a reason." % missing)

    def test_the_scan_sees_every_descriptor_file(self):
        names = sorted(n for n in os.listdir(GAMES) if n.endswith(".json"))
        self.assertGreaterEqual(len(names), 5, names)


class TestTheExemptionsAreLoadBearing(unittest.TestCase):
    """A prose ``why`` nothing parses is decoration (Round 99's lesson)."""

    PATTERN = re.compile(r"^(?P<file>[A-Za-z0-9_/]+\.py):(?P<symbol>[A-Za-z_][A-Za-z0-9_]*)\(\)\s*--\s*(?P<why>\S.*)$")

    def test_every_reason_has_the_expected_shape(self):
        for key, why in EXEMPT.items():
            self.assertRegex(why.replace("\n", " ").strip(),
                             r"^[A-Za-z0-9_/]+\.py:[A-Za-z_][A-Za-z0-9_]*\(\)\s*--\s*\S",
                             "%s: %r" % (key, why))

    def test_every_reason_names_a_symbol_that_exists(self):
        for key, why in EXEMPT.items():
            flat = " ".join(why.split())
            m = self.PATTERN.match(flat)
            self.assertIsNotNone(m, "%s: %r" % (key, flat))
            path = os.path.join(REPO, m.group("file"))
            self.assertTrue(os.path.isfile(path), "%s: no such file %s" % (key, path))
            with io.open(path, encoding="utf-8") as f:
                src = f.read()
            self.assertIn("def %s(" % m.group("symbol"), src,
                          "%s: %s does not define %s()"
                          % (key, m.group("file"), m.group("symbol")))

    def test_every_exempt_key_is_really_declared(self):
        declared = set(_descriptor_paths_keys())
        for key in EXEMPT:
            self.assertIn(key, declared,
                          "%s is exempt but no descriptor declares it -- "
                          "delete the exemption" % key)


class TestTheDescriptorValueIsTheOneThatWins(_TreeMixin, unittest.TestCase):
    """Behaviour, not scanning: does resolve() actually use what was declared?"""

    def setUp(self):
        # _TreeMixin.build_tree calls self.addCleanup, so it has to be a real
        # base class -- calling it on a borrowed instance fails on the first
        # synthetic-tree test and passes nowhere else.
        self.build_tree()

    def _resolve(self, layout):
        from deckymod import paths
        return paths.resolve(294100, preflight=False, descriptor_paths=layout)

    def _declared(self):
        with io.open(os.path.join(GAMES, "rimworld.json"), encoding="utf-8") as f:
            return json.load(f)["paths"]

    def test_the_shipped_descriptor_still_resolves_to_modsconfig(self):
        r = self._resolve(self._declared())
        self.assertTrue(r.state_file.endswith(os.path.join("Config", "ModsConfig.xml")),
                        r.state_file)

    def test_a_declared_state_file_is_used_not_ignored(self):
        layout = dict(self._declared())
        layout["state_file"] = "${HOME}/elsewhere/Other.xml"
        r = self._resolve(layout)
        self.assertTrue(r.state_file.endswith(os.path.join("elsewhere", "Other.xml")),
                        "the descriptor declared a state file and resolve() ignored "
                        "it: %s" % r.state_file)

    def test_a_declared_state_staging_is_used_too(self):
        layout = dict(self._declared())
        layout["state_staging"] = "${HOME}/elsewhere/Other.xml.staging"
        r = self._resolve(layout)
        self.assertTrue(r.state_staging.endswith("Other.xml.staging"), r.state_staging)

    def test_staging_follows_the_file_when_only_the_file_is_declared(self):
        layout = dict(self._declared())
        layout.pop("state_staging", None)
        layout["state_file"] = "${HOME}/elsewhere/Other.xml"
        r = self._resolve(layout)
        self.assertEqual(os.path.dirname(r.state_staging), os.path.dirname(r.state_file),
                         "staging must stay on the same filesystem as the file it "
                         "replaces; got %s vs %s"
                         % (r.state_staging, r.state_file))

    def test_a_descriptor_without_the_keys_falls_back_to_the_old_paths(self):
        layout = dict(self._declared())
        layout.pop("state_file", None)
        layout.pop("state_staging", None)
        r = self._resolve(layout)
        self.assertTrue(r.state_file.endswith(os.path.join("Config", "ModsConfig.xml")),
                        r.state_file)
        self.assertTrue(r.state_staging.endswith(os.path.join("Config", ".decky-staging")),
                        r.state_staging)

    def test_a_stray_txn_id_in_the_state_file_is_refused(self):
        """Refused -- and refused in words that name the actual problem.

        ``_expand_layout`` would also reject ${TXN_ID} (no substitution matches
        it), so a bare "was it refused" assertion passes with the explicit
        guard deleted: that was a surviving mutation. What the guard buys is the
        message. "misplaced ${TXN_ID} in descriptor state_file" tells a
        descriptor author which line to fix; "unknown placeholder" sends them
        looking for a typo that is not there.
        """
        from deckymod.errors import ModError
        layout = dict(self._declared())
        layout["state_file"] = "${GAME_ROOT}/ModsConfig-${TXN_ID}.xml"
        with self.assertRaises(ModError) as ctx:
            self._resolve(layout)
        self.assertEqual("E_PATH_INVALID", ctx.exception.code)
        # "minor" no: the distinguishing words are "misplaced" and the key name.
        # _expand_layout's fallback says "unknown placeholder", which sends a
        # descriptor author hunting for a typo instead of the stray variable.
        self.assertIn("misplaced", ctx.exception.detail,
                      "expected the explicit guard's wording, got: %r"
                      % ctx.exception.detail)
        self.assertIn("state_file", ctx.exception.detail,
                      "the message must name which key is wrong: %r"
                      % ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()
