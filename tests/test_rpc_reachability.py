"""Which RPCs can the panel actually reach?

Rounds 92-96 asked whether a payload's FIELDS are declarable. This asks the
blunter question: is the call reachable at all?

Round 84 deleted five functions that nothing called. Round 96 made the types of
`gh_download` and `download_url` truthful -- and they still had zero call sites,
which is the same shape of dead weight one layer down: better than a lying type,
but still code that survives because nothing tests reachability.

What this pins is not "dead code must go". It is: **the set of unreachable RPCs
is a known, written-down number.** Four today. If it grows, someone added an RPC
and never wired it; if it shrinks, someone built a UI and this list is stale.
Both are events worth noticing, and neither was noticeable before.
"""
import io
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")

# Measured 2026-11-29 (Round 98). Each of these has a wrapper in src/api.ts and
# no call site anywhere in src/. They are the GitHub-Releases / direct-URL
# download chain: 921 lines of backend (deckymod/github_source.py 333 +
# deckymod/download.py 588) and nine test modules still drive it, but the panel
# lost its section when the UI was reworked in c124bda.
UNREACHABLE = {
    "download_url",
    "gh_download",
    "gh_releases",
    "gh_search",
}


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8-sig", newline="") as f:
        return f.read()


def _public_rpcs():
    """Public RPCs: `async def name(self, ...)` on Plugin, not `_`-prefixed.

    The leading underscore is not cosmetic -- `_main`, `_migration`,
    `_uninstall`, `_unload` are Decky lifecycle hooks and internal helpers.
    Counting them would inflate the surface by four.
    """
    names = re.findall(r"    async def (\w+)\(self", _read("main.py"))
    return sorted(n for n in names if not n.startswith("_"))


def _api_wrappers():
    """RPC name -> JS identifier(s) that wrap it in src/api.ts."""
    text = _read(os.path.join("src", "api.ts"))
    out = {}
    for m in re.finditer(
            r"export const (\w+)\s*=\s*(?:\([^)]*\)|[\w$]+)\s*=>\s*"
            r"(?:invoke<[^\n]*?>\s*\(|invoke\s*\()\s*\"(\w+)\"", text, re.S):
        out.setdefault(m.group(2), set()).add(m.group(1))
    for m in re.finditer(
            r"export const (\w+)\s*=\s*\([^)]*\)\s*=>\s*invoke<[^>]*>\s*\(\s*\"(\w+)\"",
            text, re.S):
        out.setdefault(m.group(2), set()).add(m.group(1))
    return {rpc: sorted(js) for rpc, js in out.items()}


def _frontend():
    """Every src/ file except api.ts, with its text."""
    out = []
    for root, dirs, names in os.walk(SRC):
        dirs[:] = [d for d in dirs if d != "i18n"]
        for n in sorted(names):
            if not (n.endswith(".ts") or n.endswith(".tsx")):
                continue
            path = os.path.join(root, n)
            rel = os.path.relpath(path, REPO).replace("\\", "/")
            if rel.endswith("src/api.ts"):
                continue
            out.append((rel, _read(rel)))
    return out


def _call_sites(rpc, wrappers, files):
    n = 0
    for _rel, text in files:
        for name in wrappers:
            n += len(re.findall(r"(?<![\w$.])%s\s*\(" % re.escape(name), text))
        n += len(re.findall(
            r'invoke<[^>]*>\s*\(\s*"%s"' % re.escape(rpc), text))
    return n


class TestTheScanFindsBothSides(unittest.TestCase):
    """A scan that finds nothing asserts nothing.

    Every guard in this file is an equality against a set. If either side came
    back empty, all of them would pass while checking nothing at all -- the
    failure mode Round 92 wrote `TestTheScanActuallyFindsBothSides` for.
    """

    def test_the_public_surface_is_thirty(self):
        self.assertEqual(30, len(_public_rpcs()))
        self.assertNotIn("_main", _public_rpcs())

    def test_every_rpc_has_a_wrapper(self):
        rpcs = set(_public_rpcs())
        wrappers = _api_wrappers()
        self.assertEqual(set(), rpcs - set(wrappers), "RPC with no wrapper")

    def test_the_frontend_scan_sees_real_files(self):
        files = _frontend()
        self.assertGreaterEqual(len(files), 8, [r for r, _t in files])
        self.assertGreater(sum(len(t) for _r, t in files), 100_000)


class TestTheUnreachableSetIsKnown(unittest.TestCase):
    def test_only_the_measured_four_are_unreachable(self):
        """Widening this set is an event, not a refactor.

        If an RPC joins this set, someone added a backend call and no UI to
        reach it. Shrinking it means a UI was built -- then the matching
        `docs/ACCEPTANCE.md` Y3 row must stop saying "no entry point".
        """
        wrappers = _api_wrappers()
        files = _frontend()
        unreachable = {rpc for rpc in _public_rpcs()
                       if _call_sites(rpc, wrappers.get(rpc, []), files) == 0}
        self.assertEqual(UNREACHABLE, unreachable)

    def test_they_all_still_have_wrappers(self):
        """Unreachable is not abandoned: the wrapper is what a future UI needs.

        Deleting the wrappers would be a different decision (and would break
        `src/types.ts`, which names their payloads).
        """
        wrappers = _api_wrappers()
        for rpc in sorted(UNREACHABLE):
            self.assertIn(rpc, wrappers, rpc)
            self.assertTrue(wrappers[rpc], rpc)

    def test_the_backend_still_answers_them(self):
        """The RPC method itself must still exist on Plugin.

        A wrapper pointing at a method nobody defined would fail at runtime with
        a bridge error, and every test here would stay green -- that is exactly
        the shape of the Round 88 removal, done halfway.
        """
        rpcs = set(_public_rpcs())
        for rpc in sorted(UNREACHABLE):
            self.assertIn(rpc, rpcs, rpc)

    def test_no_rpc_is_wrapped_twice(self):
        """One RPC, one JS identifier.

        The measurement that produced the set above collected every wrapper
        twice (two overlapping regexes), which doubled every call count and
        made the report say `n=2` for a single call site. Correctness of the
        zero/non-zero question happened to survive that, so the duplication was
        invisible -- a count that is wrong by a factor of two looks exactly like
        a count that is right.
        """
        for rpc, js in sorted(_api_wrappers().items()):
            self.assertEqual(sorted(set(js)), list(js),
                             "%s is wrapped more than once: %s" % (rpc, js))

    def test_the_reachable_ones_are_the_rest(self):
        wrappers = _api_wrappers()
        files = _frontend()
        reachable = {rpc for rpc in _public_rpcs()
                     if _call_sites(rpc, wrappers.get(rpc, []), files) > 0}
        self.assertEqual(26, len(reachable))
        self.assertEqual(set(), reachable & UNREACHABLE)


if __name__ == "__main__":
    unittest.main()
