"""The wildcard in a descriptor's ``paths.protected`` must actually be one.

Round 107. ``registry/games/cyberpunk.json`` has declared this since the first
commit:

    "protected": ["archive/pc/content", "archive/pc/ep1", "engine",
                  "bin/x64/Cyberpunk2077.exe", "bin/x64/*.dll",
                  "r6/cache", "tools"]

``_is_protected`` understood a ``*`` only when it was the LAST character, and
matched it with ``startswith``. ``bin/x64/*.dll`` fails both halves of that:
the star is not last, so the code fell through to the equality/prefix branch
and compared against the literal string ``bin/x64/*.dll`` -- a path that never
exists. Measured before the fix:

    bin/x64/*.dll              protected True    (the glob string itself)
    bin/x64/version.dll        protected False   (the dll it was written for)
    bin/x64/some.dll           protected False

It was harmless in practice -- every dll that would land in ``bin/x64`` is
outside every declared write root and is refused as ``unrouted`` first -- which
is exactly why nobody noticed. That is the Round 106 shape again: a value that
is wrong, has no consequence today, and would have one the day somebody widened
a write root.

The obvious repair is wrong, and that is the interesting part: ``fnmatch``
would match ``bin/x64/plugins/winhttp.dll`` too, because fnmatch's ``*``
crosses ``/`` -- and ``bin/x64/plugins`` IS a declared write root. A "fix" that
used fnmatch would start refusing legitimate mod installs. The wildcard has to
mean one path segment, no more.
"""
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from deckymod import root_merge  # noqa: E402


def _descriptors():
    base = os.path.join(REPO, "registry", "games")
    out = []
    for name in sorted(os.listdir(base)):
        if not name.endswith(".json"):
            continue
        with io.open(os.path.join(base, name), encoding="utf-8") as f:
            out.append((name, json.load(f)))
    return out


class TestTheMatcherItself(unittest.TestCase):
    """Pure-function behaviour, no filesystem."""

    def test_a_star_matches_one_segment(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertTrue(m("bin/x64/*.dll", "bin/x64/version.dll"))
        self.assertTrue(m("bin/x64/*.dll", "bin/x64/some.dll"))
        self.assertTrue(m("bin/x64/*.exe", "bin/x64/Cyberpunk2077.exe"))

    def test_a_star_does_not_cross_a_slash(self):
        """This is the whole reason not to use fnmatch."""
        m = root_merge.RootMergeEngine._protected_matches
        self.assertFalse(m("bin/x64/*.dll", "bin/x64/plugins/winhttp.dll"),
                         "bin/x64/plugins is a WRITE ROOT; swallowing it would "
                         "refuse legitimate installs")
        self.assertFalse(m("bin/x64/*.dll", "bin/x64/plugins/x/y.dll"))
        self.assertFalse(m("bin/x64/*.dll", "bin/x64/sub/a/b.dll"))

    def test_the_extension_still_has_to_match(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertFalse(m("bin/x64/*.dll", "bin/x64/version.exe"))
        self.assertFalse(m("bin/x64/*.dll", "bin/x64/dll"))

    def test_a_trailing_star_matches_an_extensionless_prefix(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertTrue(m("bin/x64/winhttp*", "bin/x64/winhttp.dll"))
        self.assertTrue(m("bin/x64/*", "bin/x64/anything.dll"))
        self.assertFalse(m("bin/x64/*", "bin/x64/sub/anything.dll"))

    def test_a_star_in_the_middle_is_honoured(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertTrue(m("bin/x64/win*.dll", "bin/x64/winhttp.dll"))
        self.assertFalse(m("bin/x64/win*.dll", "bin/x64/version.dll"))

    def test_a_bare_star_segment_matches_exactly_one_segment(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertTrue(m("mods/*/info.json", "mods/CoolMod/info.json"))
        self.assertFalse(m("mods/*/info.json", "mods/a/b/info.json"))

    def test_the_pattern_cannot_be_longer_than_the_target(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertFalse(m("bin/x64/*.dll", "bin/x64"))

    def test_wildcards_are_case_insensitive_like_the_rest_of_the_guard(self):
        m = root_merge.RootMergeEngine._protected_matches
        self.assertTrue(m("BIN/X64/*.DLL", "bin/x64/Version.DLL"))


class TestPlainEntriesAreUnchanged(unittest.TestCase):
    """A directory entry with no star must behave exactly as it always did."""

    def test_a_directory_covers_its_contents(self):
        eng = root_merge.RootMergeEngine.__new__(root_merge.RootMergeEngine)
        eng._paths_cfg = lambda: {"protected": ["archive/pc/content", "engine"]}
        self.assertTrue(eng._is_protected("archive/pc/content/a.archive"))
        self.assertTrue(eng._is_protected("archive/pc/content"))
        self.assertTrue(eng._is_protected("engine/foo.dll"))

    def test_a_prefix_that_is_not_a_segment_does_not_match(self):
        eng = root_merge.RootMergeEngine.__new__(root_merge.RootMergeEngine)
        eng._paths_cfg = lambda: {"protected": ["archive/pc/content"]}
        self.assertFalse(eng._is_protected("archive/pc/contentious/a"),
                         "a path prefix is not a segment prefix")

    def test_an_exact_file_entry_still_works(self):
        eng = root_merge.RootMergeEngine.__new__(root_merge.RootMergeEngine)
        eng._paths_cfg = lambda: {"protected": ["bin/x64/Cyberpunk2077.exe"]}
        self.assertTrue(eng._is_protected("bin/x64/Cyberpunk2077.exe"))
        self.assertFalse(eng._is_protected("bin/x64/other.exe"))


class TestTheGuardIsWiredThroughIsProtected(unittest.TestCase):
    """The pure matcher is worthless if ``_is_protected`` does not call it."""

    def test_a_glob_entry_reaches_the_public_predicate(self):
        eng = root_merge.RootMergeEngine.__new__(root_merge.RootMergeEngine)
        eng._paths_cfg = lambda: {"protected": ["bin/x64/*.dll"]}
        self.assertTrue(eng._is_protected("bin/x64/version.dll"),
                        "_is_protected must route globs through the matcher")
        self.assertFalse(eng._is_protected("bin/x64/plugins/version.dll"))

    def test_the_shipped_cyberpunk_entry_now_protects_a_dll(self):
        """Against the real descriptor, not a synthetic one."""
        entries = dict(_descriptors())["cyberpunk.json"]
        prot = (entries.get("paths") or {}).get("protected") or []
        self.assertIn("bin/x64/*.dll", prot, "the entry this round is about")
        eng = root_merge.RootMergeEngine.__new__(root_merge.RootMergeEngine)
        eng._paths_cfg = lambda: {"protected": prot}
        self.assertTrue(eng._is_protected("bin/x64/version.dll"))
        self.assertTrue(eng._is_protected("bin/x64/winmm.dll"))
        self.assertFalse(eng._is_protected("bin/x64/plugins/winhttp.dll"),
                         "a declared write root must stay installable")


class TestEveryGlobInEveryDescriptorIsOne(unittest.TestCase):
    """No descriptor may declare a star that the guard cannot understand."""

    def test_no_protected_entry_is_a_silent_literal(self):
        offenders = []
        for name, doc in _descriptors():
            for entry in (doc.get("paths") or {}).get("protected") or []:
                e = str(entry)
                if "*" not in e:
                    continue
                # An entry containing a star must match a CONCRETE instance of
                # itself. Substituting the stars is the difference between a
                # pattern and a literal: the old code matched the string
                # `bin/x64/*.dll` and nothing else, so this substitution is
                # exactly what it failed.
                m = root_merge.RootMergeEngine._protected_matches
                concrete = e.replace("*", "PROBE")
                if not m(e, concrete):
                    offenders.append((name, e,
                                      "does not match %r -- treated as a literal"
                                      % (concrete,)))
        self.assertEqual(offenders, [])

    def test_the_scan_finds_the_star_entries_it_is_checking(self):
        stars = [(n, str(e))
                 for n, doc in _descriptors()
                 for e in ((doc.get("paths") or {}).get("protected") or [])
                 if "*" in str(e)]
        self.assertTrue(stars, "no wildcard entries found -- this suite is vacuous")
        self.assertTrue(any("bin/x64/*.dll" in e for _, e in stars),
                        "the entry that was broken: %r" % (stars,))


if __name__ == "__main__":
    unittest.main()
