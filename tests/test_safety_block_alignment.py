"""Round 108: two lists that describe the same promise, and nothing compared them.

`registry/games/cyberpunk.json` says "never touch these" twice:

    paths.protected      <- the ONLY one any code reads
                            (deckymod/root_merge.py:_protected -> _is_protected)
    safety.never_touch   <- the one a human reads

They had drifted apart in BOTH directions:

    only in safety.never_touch : bin/x64/*.exe
        promised by name, never enforced. `bin/x64/red4ext.exe` was neither
        protected nor refused -- it was only unreachable because bin/x64 is not
        a write root, which is a different fact and could change.

    only in paths.protected    : bin/x64/Cyberpunk2077.exe, r6/cache, tools
        enforced, undocumented in the human list.

That is the Round 101 shape again (two columns of the same fact, and a third
one nobody compared), except here the second column is prose-adjacent data
rather than a dictionary.

There is a second, separate finding this file pins down: `safety` is a bag of
four different kinds of thing -- two human sentences, one list that duplicates
`paths.protected`, one flag with a real reader, and four booleans that describe
behaviour the engine does or does not have. Nothing in the JSON says which is
which, so "declared true" cannot be checked mechanically and a reader has to
know the code. tests/test_safety_block_alignment.py records that split in a
table with a comment per key, so at least the classification is written down
somewhere a test can find it.
"""
import glob
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from deckymod.root_merge import RootMergeEngine  # noqa: E402

REPO = os.path.dirname(HERE)

GAMES = os.path.join(REPO, "registry", "games")

# Every safety key any descriptor declares, and what kind of thing it is.
# The comment is the load-bearing part: this classification is a judgement
# about the code, so it lives next to the code that checks it.
SAFETY_KINDS = {
    # Read by deckymod/smapi.py:185. A `false` there really switches the gate off.
    "refuse_if_game_running": "switch",
    # Read by nobody; the refusal is unconditional (smapi.py:288). Round 53 made
    # this deliberate, so the flag can only ever be a no-op.
    "refuse_if_external_manager": "prose-only",
    # Behaviour exists (fsops.atomic_replace_with_check) and is unconditional --
    # every commit path calls it. Not a switch, a description of what happens.
    "recheck_before_commit": "description",
    # xml_list re-reads the state file and compares membership. file_drop re-stats
    # the install dir and requires the manifest. root_merge records a sha256 per
    # placed file but never reads it back.
    "post_commit_verify": "description",
    # xml_list-only by construction: the other two engines have no state file.
    "verify_on_open": "description",
    # Duplicates paths.protected, which is the list the guard reads.
    "never_touch": "mirror",
    # A sentence. Nothing reads it; _in_write_roots is unconditional.
    "never_write_outside": "prose-only",
    # Implemented at root_merge.py:491 for every replacement, unconditionally.
    "overwrite_requires_backup": "description",
    # Free-form explanation.
    "note": "prose-only",
}


def _read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def _descriptors():
    out = {}
    for path in sorted(glob.glob(os.path.join(GAMES, "*.json"))):
        name = os.path.basename(path)[:-5]
        out[name] = json.loads(_read(path))
    return out


def _backend_source():
    parts = [_read(os.path.join(REPO, "main.py"))]
    for path in sorted(glob.glob(os.path.join(REPO, "deckymod", "*.py"))):
        parts.append(_read(path))
    return "\n".join(parts)


class TestTheScanFindsBothSides(unittest.TestCase):
    def test_there_are_descriptors_with_a_safety_block(self):
        docs = _descriptors()
        with_safety = [n for n, d in docs.items() if d.get("safety")]
        self.assertGreaterEqual(len(with_safety), 5, sorted(with_safety))

    def test_every_key_is_classified(self):
        seen = set()
        for doc in _descriptors().values():
            seen |= set((doc.get("safety") or {}).keys())
        unknown = seen - set(SAFETY_KINDS)
        self.assertEqual(set(), unknown,
                         "a new safety key must be classified here: it is the only "
                         "thing that says whether anything reads it")
        self.assertGreaterEqual(len(seen), 8, sorted(seen))

    def test_the_classification_names_all_four_kinds(self):
        kinds = set(SAFETY_KINDS.values())
        self.assertEqual({"switch", "prose-only", "description", "mirror"}, set(kinds))

    def test_only_one_key_is_an_actual_switch(self):
        # If a second "switch" appears, the test below that asserts unread-ness
        # becomes wrong, so make the change loud here first.
        switches = [k for k, v in SAFETY_KINDS.items() if v == "switch"]
        self.assertEqual(["refuse_if_game_running"], switches)


class TestTheTwoListsNameTheSameThing(unittest.TestCase):
    """paths.protected is enforced; safety.never_touch is documentation."""

    def _pairs(self):
        out = []
        for name, doc in _descriptors().items():
            safety = doc.get("safety") or {}
            if "never_touch" not in safety:
                continue
            paths = doc.get("paths") or {}
            out.append((name, list(paths.get("protected") or []),
                        list(safety["never_touch"] or [])))
        return out

    def test_there_is_at_least_one_descriptor_to_check(self):
        pairs = self._pairs()
        self.assertGreaterEqual(len(pairs), 1)
        self.assertIn("cyberpunk", [p[0] for p in pairs])

    def test_the_two_lists_are_the_same_set(self):
        for name, protected, never_touch in self._pairs():
            self.assertEqual(
                set(protected), set(never_touch),
                "%s: paths.protected is what the guard reads and safety.never_touch "
                "is what a human reads; if they disagree one of them is lying. "
                "only protected: %s / only never_touch: %s" % (
                    name,
                    sorted(set(protected) - set(never_touch)),
                    sorted(set(never_touch) - set(protected))))

    def test_the_order_does_not_matter_but_duplicates_do(self):
        for name, protected, never_touch in self._pairs():
            self.assertEqual(len(protected), len(set(protected)),
                             "%s: paths.protected has a duplicate" % name)
            self.assertEqual(len(never_touch), len(set(never_touch)),
                             "%s: safety.never_touch has a duplicate" % name)

    def test_every_glob_in_the_promise_is_one_the_guard_understands(self):
        eng = RootMergeEngine.__new__(RootMergeEngine)
        for name, protected, never_touch in self._pairs():
            eng._paths_cfg = lambda p=protected: {"protected": p}
            for entry in protected:
                # A top-level entry ('engine', 'tools') has no parent to check --
                # os.path.dirname returns '' and the first version of this line
                # fed the entry back to itself, which of course IS protected.
                parent = os.path.dirname(entry)
                if parent:
                    self.assertFalse(
                        eng._is_protected(parent),
                        "%s: the directory holding %r must not itself be protected"
                        % (name, entry))
                if "*" in entry:
                    probe = entry.replace("*", "PROBE")
                    self.assertTrue(
                        eng._is_protected(probe),
                        "%s: %r names a glob the guard cannot match (%r is not "
                        "protected)" % (name, entry, probe))


class TestTheGapThisRoundClosed(unittest.TestCase):
    """The specific entries that were promised-not-enforced and enforced-not-promised."""

    def setUp(self):
        doc = _descriptors()["cyberpunk"]
        self.protected = doc["paths"]["protected"]
        self.eng = RootMergeEngine.__new__(RootMergeEngine)
        self.eng._paths_cfg = lambda: {
            "protected": self.protected,
            "write_roots": doc["paths"]["write_roots"]}

    def test_the_exe_glob_is_now_enforced(self):
        # Round 108: safety.never_touch promised bin/x64/*.exe and the guard did
        # not have it. A shipped .exe under bin/x64 was therefore neither
        # protected nor refused -- only unreachable, because bin/x64 happens not
        # to be a write root.
        self.assertIn("bin/x64/*.exe", self.protected)
        self.assertTrue(self.eng._is_protected("bin/x64/red4ext.exe"))
        self.assertTrue(self.eng._is_protected("bin/x64/d3d11.exe"))

    def test_the_exe_glob_still_does_not_swallow_a_write_root(self):
        # bin/x64/plugins IS a write root and holds legitimate mods.
        self.assertFalse(self.eng._is_protected("bin/x64/plugins/winhttp.dll"))
        self.assertFalse(self.eng._is_protected("bin/x64/plugins/x.exe"))

    def test_the_three_previously_undocumented_entries_are_now_named(self):
        doc = _descriptors()["cyberpunk"]
        nt = doc["safety"]["never_touch"]
        for entry in ("bin/x64/Cyberpunk2077.exe", "r6/cache", "tools"):
            self.assertIn(entry, nt)

    def test_the_game_executable_is_still_refused(self):
        self.assertTrue(self.eng._is_protected("bin/x64/Cyberpunk2077.exe"))

    def test_a_normal_mod_target_is_still_allowed(self):
        # The point of the whole guard: do not break the thing it protects by
        # protecting everything.
        self.assertFalse(self.eng._is_protected("archive/pc/mod/x.archive"))
        self.assertFalse(self.eng._is_protected("bin/x64/plugins/winhttp.dll"))


class TestEveryDeclaredKeyIsEitherReadOrDescribed(unittest.TestCase):
    """A `description` key must name behaviour that exists in the engine that
    declares it -- otherwise it is an overclaim."""

    def test_no_enabled_descriptor_claims_behaviour_its_engine_lacks(self):
        # Established by reading the code, not by scanning for the name:
        #   verify_on_open        -> deckymod/engine.py:144-150 (xml_list only)
        #   post_commit_verify    -> engine.py:440 + smapi.py:925
        #   recheck_before_commit -> fsops.py:232-244, called from engine.py
        #   never_touch           -> root_merge.py:_is_protected
        #   never_write_outside   -> root_merge.py:_in_write_roots
        #   overwrite_requires..  -> root_merge.py:491
        #   refuse_if_external..  -> smapi.py:288, unconditional
        #   refuse_if_game_running-> smapi.py:185, read from the descriptor
        implemented = {
            "verify_on_open": {"xml_list"},
            "post_commit_verify": {"xml_list", "file_drop"},
            "recheck_before_commit": {"xml_list", "file_drop", "root_merge"},
            "never_touch": {"root_merge"},
            "never_write_outside": {"root_merge"},
            "overwrite_requires_backup": {"root_merge"},
            "refuse_if_external_manager": {"file_drop", "root_merge"},
            "refuse_if_game_running": {"file_drop", "root_merge", "xml_list"},
        }
        bad = []
        for name, doc in _descriptors().items():
            if doc.get("status") != "enabled":
                continue           # a planned descriptor describes intent
            engine = doc.get("engine")
            for key, value in (doc.get("safety") or {}).items():
                if value is not True:
                    continue
                engines = implemented.get(key)
                if engines is None:
                    continue       # prose-only / mirror keys handled elsewhere
                if engine not in engines:
                    bad.append((name, engine, key))
        self.assertEqual([], bad,
                         "an enabled descriptor claims behaviour its engine does not have")

    def test_the_planned_ones_are_allowed_to_describe_intent(self):
        # The complement: this rule is narrowed to enabled games on purpose, and
        # that narrowing should be visible rather than implied.
        planned_claims = []
        for name, doc in _descriptors().items():
            if doc.get("status") == "enabled":
                continue
            if (doc.get("safety") or {}).get("verify_on_open"):
                planned_claims.append(name)
        self.assertGreaterEqual(len(planned_claims), 1,
                                "if no planned descriptor makes claims, this "
                                "test's premise is gone")


if __name__ == "__main__":
    unittest.main()
