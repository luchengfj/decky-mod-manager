"""Round 93: the status payload's nested shapes and its one wrong field.

Round 92 compared the mod row against ModListEntry. This round widened the
audit to the three shapes every panel screen reads on bootstrap -- the status
payload, its `state` dict, and its nested `paths` / `game` / `loader_log`
blocks -- and found one real defect plus one undeclared field.

The defect: `LoaderLogData` declared `counts`, `detail` and `path`, none of
which the success branch ever emits, while `summarize()` emits `unknown`
(the count of mods the log never mentioned) and the type did not declare it.
So the backend computed a number that means "installed but the game never
loaded it" -- the most important number in the block -- and nothing could read
it.

These tests read the literal dicts with `ast`, because the question is about
the declared shape rather than any one install.
"""
import ast
import io
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

ENGINES = (("deckymod/smapi.py", "FileDropEngine"),
           ("deckymod/root_merge.py", "RootMergeEngine"),
           ("deckymod/engine.py", "Engine"))


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


def _declared(iface):
    ts = _read("src/types.ts")
    i = ts.find("export interface %s {" % iface)
    if i < 0:
        return set()
    return set(re.findall(r"^\s{2}(\w+)\??:", ts[i:ts.find("\n}", i)], re.M))


def _status_fn(rel, cls):
    for node in ast.walk(ast.parse(_read(rel))):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef) and sub.name == "status":
                    return sub
    return None


def _keys(node):
    return {k.value for k in node.keys
            if isinstance(k, ast.Constant) and isinstance(k.value, str)}


def _top_and_state(rel, cls):
    """(payload keys, state keys) from one status().

    The state dict is the value stored under the literal key `state`. Picking
    "the biggest sibling dict" instead grabs `paths` for the xml_list engine,
    where `state` is small and carries no mods -- a false report of six
    undeclared fields that kept me busy for a while.
    """
    fn = _status_fn(rel, cls)
    if fn is None:
        return None, None
    top, state = set(), set()
    for d in (n for n in ast.walk(fn) if isinstance(n, ast.Dict)):
        ks = _keys(d)
        if "state" not in ks:
            continue
        if len(ks) > len(top):
            top = ks
        for k, v in zip(d.keys, d.values):
            if (isinstance(k, ast.Constant) and k.value == "state"
                    and isinstance(v, ast.Dict)):
                state = _keys(v)
    return top, state


def _nested(rel, cls, parent):
    fn = _status_fn(rel, cls)
    if fn is None:
        return set()
    out = set()
    for d in (n for n in ast.walk(fn) if isinstance(n, ast.Dict)):
        for k, v in zip(d.keys, d.values):
            if (isinstance(k, ast.Constant) and k.value == parent
                    and isinstance(v, ast.Dict)):
                out |= _keys(v)
    return out


class TestTheScanFindsRealShapes(unittest.TestCase):
    """A contract test comparing two empty sets always passes."""

    def test_every_engine_yields_a_payload(self):
        for rel, cls in ENGINES:
            top, _state = _top_and_state(rel, cls)
            self.assertTrue(top and len(top) >= 8, "%s produced %r" % (cls, top))

    def test_the_declarations_are_not_empty(self):
        for iface in ("StatusData", "StateInfo", "StatusPaths", "LoaderLogData"):
            self.assertTrue(len(_declared(iface)) >= 4, iface)


class TestTheStatusPayloadMatchesItsType(unittest.TestCase):
    def test_no_engine_ships_an_undeclared_field(self):
        decl = _declared("StatusData")
        for rel, cls in ENGINES:
            top, _state = _top_and_state(rel, cls)
            self.assertEqual(set(), top - decl,
                             "%s ships fields StatusData does not declare: %r"
                             % (cls, sorted(top - decl)))

    def test_no_engine_ships_an_undeclared_state_field(self):
        decl = _declared("StateInfo")
        for rel, cls in ENGINES:
            _top, state = _top_and_state(rel, cls)
            self.assertEqual(set(), state - decl,
                             "%s ships state fields StateInfo does not declare: %r"
                             % (cls, sorted(state - decl)))

    def test_paths_and_game_are_fully_declared(self):
        for parent, iface in (("paths", "StatusPaths"), ("game", "GameInfo")):
            decl = _declared(iface)
            for rel, cls in ENGINES:
                got = _nested(rel, cls, parent)
                self.assertEqual(set(), got - decl,
                                 "%s ships %s fields %s does not declare: %r"
                                 % (cls, parent, iface, sorted(got - decl)))


class TestTheLoaderLogTheBackendActuallySends(unittest.TestCase):
    """The defect this round found: a computed number nobody could name."""

    def _summary_keys(self):
        src = _read("deckymod/loaderlog.py")
        i = src.find("def summarize")
        j = src.find("\ndef ", i + 1)
        body = src[i:j if j > 0 else len(src)]
        # Every key the success branch returns, plus the failure branch's.
        return set(re.findall(r'"(\w+)":', body))

    def test_the_summary_writes_unknown(self):
        self.assertIn("unknown", self._summary_keys())

    def test_the_type_declares_unknown(self):
        self.assertIn("unknown", _declared("LoaderLogData"))

    def test_the_panel_can_therefore_name_it(self):
        # The badge exists so the number is not silently dropped; it must be
        # read, not merely declared (Round 92's other lesson).
        self.assertIn("ll.unknown", _read("src/index.tsx"))

    def test_the_type_does_not_promise_fields_nothing_sends(self):
        # `counts`, `detail` and `path` were declared for a shape that never
        # shipped: the success branch sends the summary, the failure branch
        # sends reason+detail only. A declared-but-never-sent field is the
        # mirror of Round 92 and just as misleading.
        decl = _declared("LoaderLogData")
        summary = self._summary_keys()
        fail = {"available", "reason", "detail"}
        stale = decl - summary - fail
        self.assertEqual(set(), stale,
                         "LoaderLogData declares fields no branch sends: %r"
                         % (sorted(stale),))


if __name__ == "__main__":
    unittest.main()
