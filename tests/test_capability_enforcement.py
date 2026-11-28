"""Every capability a descriptor declares must be enforced by something.

Round 90 found `capabilities.rollback` declared true on cyberpunk and broken for
six weeks. That defect existed because nothing ever compared the declaration
against the code. This file is the comparison, at the granularity where it is
actually meaningful: per capability, "is there code that refuses when it is
false?"

The audit that produced this file is `.decky-probe/r99_capability_audit.py`. Its
first version had a blind spot worth recording: it looked only for
`self._gate("<cap>")`, so `network_download` -- which is enforced by
`_network_download_gate()` in main.py -- looked unenforced. Enforcing code does
not have to be called `_gate`.
"""
import ast
import io
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES = os.path.join(REPO, "registry", "games")

#: Capabilities with no enforcement, and why that is acceptable.
#:
#: These are DESCRIPTIVE: they tell the panel or a human what the game is like,
#: and no operation reads them to decide anything. Each one is listed with the
#: reason, and `test_the_exempt_list_is_honest` re-derives the reason so the list
#: cannot rot into a comment nobody dares delete.
DESCRIPTIVE_ONLY = {
    "gamepad_only": "states that the game is playable with a controller only; "
                    "no operation is refused on its account",
    "history_refresh": "states that the history view may be refreshed; the "
                       "history RPC is unconditional",
    "atomic_state_write": "states that the game has no atomic state file to "
                          "write (rimworld writes ModsConfig.xml through a "
                          "staging file, so the flag is about the game, not "
                          "about a gate)",
}

#: Capabilities enforced somewhere other than `self._gate(...)`.
GATED_ELSEWHERE = {
    "network_download": "main.py:_network_download_gate() refuses each of the "
                        "five download entry points",
    "detection_only": "deckymod/smapi.py:_check_write_allowed() refuses every "
                      "mutating op (Round 99: it used to read force_read_only "
                      "only, so the capability enforced nothing)",
}


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8-sig", newline="") as f:
        return f.read()


def _python_files():
    out = ["main.py"]
    d = os.path.join(REPO, "deckymod")
    for n in sorted(os.listdir(d)):
        if n.endswith(".py"):
            out.append(os.path.join("deckymod", n))
    return out


def _declared():
    """capability -> {game: bool}. Every capability any descriptor mentions."""
    out = {}
    for n in sorted(os.listdir(GAMES)):
        if not n.endswith(".json"):
            continue
        d = json.loads(_read(os.path.join("registry", "games", n)))
        for k, v in (d.get("capabilities") or {}).items():
            out.setdefault(k, {})[n[:-5]] = bool(v)
    return out


def _gate_calls():
    """capability -> number of `_gate("cap")` call sites."""
    out = {}
    for rel in _python_files():
        for m in re.finditer(r'_gate\(\s*"([a-z_]+)"\s*\)', _read(rel)):
            out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


def _enforced_capability_names():
    """Every capability name that appears as a lookup inside a refusing function.

    Broader than `_gate(...)` on purpose: `_network_download_gate()` does
    `caps.get("network_download", False)`, and a scanner that only looks for
    `_gate` calls would call that unenforced. That was this audit's first bug.
    """
    seen = set()
    for rel in _python_files():
        src = _read(rel)
        # `caps.get("x"` / `caps["x"]` / `capabilities["x"]`
        seen |= set(re.findall(r'cap(?:s|abilities)(?:\.get\(|\[)\s*"([a-z_]+)"', src))
        seen |= set(re.findall(r'_gate\(\s*"([a-z_]+)"\s*\)', src))
    return seen


class TestTheAuditFindsSomething(unittest.TestCase):
    def test_descriptors_declare_capabilities(self):
        dec = _declared()
        self.assertGreaterEqual(len(dec), 20, sorted(dec))
        # A handful must be true somewhere, or "declared" is vacuous.
        truths = {k for k, games in dec.items() if any(games.values())}
        # Measured 2026-11-29: exactly 9 capabilities are true somewhere. A
        # threshold, not an equality -- adding a game with a new capability is
        # an ordinary event, and this test is only guarding the scan.
        self.assertGreaterEqual(len(truths), 9, sorted(truths))

    def test_the_gate_scan_sees_real_calls(self):
        self.assertGreaterEqual(sum(_gate_calls().values()), 20, _gate_calls())

    def test_the_broader_scan_sees_more_than_the_gate_scan(self):
        """If these were equal, the broader scan would be redundant and the
        `network_download` blind spot would be untested."""
        self.assertTrue(set(_gate_calls()) <= _enforced_capability_names())
        self.assertGreater(len(_enforced_capability_names()), len(_gate_calls()))


class TestEveryTrueCapabilityIsEnforced(unittest.TestCase):
    def test_no_capability_is_true_and_unread(self):
        """A capability true somewhere with nothing reading it is a promise."""
        dec = _declared()
        enforced = _enforced_capability_names()
        offenders = sorted(
            k for k, games in dec.items()
            if any(games.values())
            and k not in enforced
            and k not in DESCRIPTIVE_ONLY)
        self.assertEqual([], offenders,
                         "declared true, never read: %s" % offenders)

    def test_the_exempt_list_is_honest(self):
        """Every exemption must still be (a) declared and (b) still unread.

        Without this, the list becomes a place to park anything inconvenient.
        """
        dec = _declared()
        enforced = _enforced_capability_names()
        for k in sorted(DESCRIPTIVE_ONLY):
            self.assertIn(k, dec, "%s is exempt but not declared" % k)
            self.assertTrue(any(dec[k].values()),
                            "%s is exempt but never true" % k)
            self.assertNotIn(k, enforced,
                             "%s is exempt but IS enforced -- drop the exemption" % k)

    def test_the_gated_elsewhere_list_is_honest(self):
        """Each entry must be read by the very file its own note names.

        Two earlier versions of this assertion were too weak and a mutation
        proved it both times:

        1. searching main.py only failed on `detection_only`, which is enforced
           in deckymod/smapi.py -- a true statement judged false;
        2. searching the whole backend then accepted the note "main.py does it"
           for `detection_only`, because the NAME appears somewhere and the
           prose was never read at all. Free text that no test parses is not
           documentation, it is decoration.

        So the note is now load-bearing: it must begin with `<path>:<symbol>`,
        both halves must be real, and the file must be the one that reads the
        capability.
        """
        import re as _re
        for cap, why in sorted(GATED_ELSEWHERE.items()):
            m = _re.match(r"([A-Za-z0-9_./]+\.py):(\w+)\(\)", why)
            self.assertIsNotNone(m, "%s note must start with '<file>:<fn>()'" % cap)
            rel, symbol = m.group(1), m.group(2)
            self.assertTrue(os.path.isfile(os.path.join(REPO, rel)),
                            "%s note names a file that does not exist: %s" % (cap, rel))
            src = _read(rel)
            self.assertIn("def %s" % symbol, src,
                          "%s note names %s(), which %s does not define"
                          % (cap, symbol, rel))
            self.assertIn('"%s"' % cap, src,
                          "%s note says %s enforces it, but that file never "
                          "names the capability" % (cap, rel))


class TestDetectionOnlyActuallyRefusesAWrites(unittest.TestCase):
    """The behaviour, not just the token.

    Round 99's probe showed a descriptor with `detection_only: true` and no
    `force_read_only` installing two files. The guard now reads both keys; this
    asserts the guard is what stops it, by driving it.
    """

    def _install(self, caps, force_read_only):
        import zipfile
        sys.path.insert(0, os.path.join(REPO, "tests"))
        sys.path.insert(0, REPO)
        from test_second_game import SecondTree

        # Save and restore the WHOLE environment, not just the one key.
        # The first version of this helper did `os.environ.pop("DECKYMOD_GAME_ID")`
        # and nothing else -- which deleted the `rimworld` pin that
        # tests/test_mvp.py sets at IMPORT time, and left every DECKYMOD_* path
        # from SecondTree.env() pointing at a deleted temp tree. The suite passed
        # alone and failed 9 tests when run with everything else, because the
        # damage only shows in whatever runs next.
        saved = dict(os.environ)
        # `DECKYMOD_GAME_ID` must be ABSENT while this runs, exactly as
        # test_second_game.py's own setUpModule arranges: it pins the registry to
        # one game, and SecondTree's registry contains only `secondgame`. Leaving
        # `rimworld` pinned here made `single_enabled_game()` report stone-cold
        # nothing, so the engine refused to construct at all.
        os.environ.pop("DECKYMOD_GAME_ID", None)
        t = SecondTree()
        t.env()
        try:
            d = t.descriptor()
            d["capabilities"] = dict(d.get("capabilities") or {})
            d["capabilities"].update(caps)
            if force_read_only:
                d["force_read_only"] = True
            else:
                d.pop("force_read_only", None)
            t.rewrite_descriptor(d)

            eng = t.engine()
            p = os.path.join(t.inbox, "detector.zip")
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("detector/mod.json",
                           json.dumps({"modId": "probe.detector",
                                       "title": "Detector", "semver": "1.0.0"}))
                z.writestr("detector/Detector.dll", b"MZ")
            r = eng.install(p, after_confirm=True)
            wrote = sum(len(files) for _r, _d, files in os.walk(t.mods))
            return r, wrote
        finally:
            t.cleanup()
            os.environ.clear()
            os.environ.update(saved)

    def test_detection_only_alone_refuses_the_write(self):
        r, wrote = self._install({"detection_only": True}, force_read_only=False)
        self.assertFalse(r.get("ok"), r)
        self.assertEqual("E_CAPABILITY_DISABLED", r.get("code"))
        self.assertEqual(0, wrote, "the refused install still wrote files")

    def test_force_read_only_alone_refuses_the_write(self):
        r, wrote = self._install({"detection_only": False}, force_read_only=True)
        self.assertFalse(r.get("ok"), r)
        self.assertEqual("E_CAPABILITY_DISABLED", r.get("code"))
        self.assertEqual(0, wrote)

    def test_neither_key_still_allows_the_write(self):
        """The control. If this ever fails, the two tests above prove nothing."""
        r, wrote = self._install({"detection_only": False}, force_read_only=False)
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(2, wrote)


if __name__ == "__main__":
    unittest.main()
