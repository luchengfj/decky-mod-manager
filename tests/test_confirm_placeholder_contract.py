"""Every confirm dialog's shared template must fit the branch that sends it.

A confirm branch ships the same sentence twice:

    "confirm_text": "Move %d deployment entr(y/ies) out of Mods/ into the ...",
    "confirm_key":  "CONFIRM_HANDOVER",
    "confirm_vars": {"n": str(n), "what": ...},

and the panel prefers the second (`src/components/ConfirmModal.tsx:48`):

    const text = data.confirm_key
      ? t(data.confirm_key, data.confirm_text, data.confirm_vars)
      : data.confirm_text;

`format()` in `src/i18n.ts` replaces only the names the template mentions, and
renders a missing one as the empty string -- it does not throw and it does not
fall back. So if a branch names a key whose template wants `{target}` but sends
only `{name}`, the dialog reads

    "Install Some Mod (some.mod) to ? State file: "

and nothing anywhere reports it. That is the Round 95 defect (a caller passing
`path` to a template asking for `{roots}`) one level further out: same silent
substitution, but in a different file.

What this file pins, and what it cannot:

  CAN   every placeholder a confirm template wants is supplied by every branch
        that names that key, in both languages
  CAN   every CONFIRM_* key the backend names actually exists in both dictionaries
  CANNOT tell you that the template says the same thing as the branch's own
        `confirm_text`. That was measured in Round 102 by hand: the templates are
        deliberately more general, and `CONFIRM_HANDOVER`'s `what` (a list of the
        entry names that would move) is computed on both branches and rendered
        by neither. Reporting that as a failure here would be asserting a
        product decision nobody has made.
"""

import ast
import io
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

BACKEND = ("deckymod/engine.py", "deckymod/smapi.py", "deckymod/root_merge.py")
LANGS = ("en", "zh-CN")

PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
KEY_CONST = re.compile(r'^CONFIRM_[A-Z0-9_]+$')

_PREV_GAME_ID = object()


def setUpModule():
    """Nothing: these tests read files, they never build an engine."""
    return None


def _read(rel):
    with io.open(os.path.join(REPO, rel), encoding="utf-8") as fh:
        return fh.read()


def _dicts():
    return {lang: json.loads(_read("src/i18n/%s.json" % lang)) for lang in LANGS}


def _declared_fields(interface):
    """Field names of one TypeScript interface, single- or multi-line body."""
    text = _read("src/types.ts")
    start = text.index("export interface %s " % interface)
    start = text.index("{", start)
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                body = text[start + 1:i]
                return set(re.findall(r"^\s{2}(\w+)\??\s*:", body, re.M))
    return set()


def _dict_keys(node):
    """String keys of a dict literal, following `{**other}`."""
    out = set()
    if not isinstance(node, ast.Dict):
        return out
    for key, value in zip(node.keys, node.values):
        if key is None:
            out |= _dict_keys(value)
        elif isinstance(key, ast.Constant) and isinstance(key.value, str):
            out.add(key.value)
    return out


def _plan_keys(rel):
    """Every key this file ships inside a `plan` object, per function.

    Three shapes have to be seen, and each one was missed by an earlier draft:

      `"plan": {...}`              a literal at the shipping site
      `plan = {...}` then `"plan": plan`
                                   a local name resolved inside its own function
      `plan["k"] = v` after either a key bolted on afterwards
    """
    tree = ast.parse(_read(rel))
    keys = set()
    for func in ast.walk(tree):
        if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        assigned = {}
        for node in ast.walk(func):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assigned.setdefault(target.id, []).append(node.value)

        for node in ast.walk(func):
            if not isinstance(node, ast.Dict):
                continue
            for key, value in zip(node.keys, node.values):
                if not (isinstance(key, ast.Constant) and key.value == "plan"):
                    continue
                if isinstance(value, ast.Dict):
                    keys |= _dict_keys(value)
                elif isinstance(value, ast.Name):
                    for src in assigned.get(value.id, []):
                        keys |= _dict_keys(src)
                    keys |= _subscript_appends(func, value.id)
    return keys


def _subscript_appends(func, name):
    """`name["k"] = v` -- invisible to a scan that only reads dict literals."""
    out = set()
    for node in ast.walk(func):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Subscript):
                continue
            if not (isinstance(target.value, ast.Name) and target.value.id == name):
                continue
            key = target.slice
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out.add(key.value)
    return out


def _key_branches(node):
    """The leaves of a confirm_key expression.

    Two real branches pick their key with a conditional expression:
    `"CONFIRM_ENABLE" if enabled else "CONFIRM_DISABLE"` (engine.py) and
    `"CONFIRM_UNINSTALL_WITH_DEPENDENTS" if dependents else "CONFIRM_UNINSTALL"`
    (smapi.py). Both keys can reach the screen, so both have to fit.
    """
    if isinstance(node, ast.IfExp):
        return _key_branches(node.body) + _key_branches(node.orelse)
    return [node]


def _walk_confirm_blocks():
    """(file, line, key-or-None, {vars}) for every confirm envelope we ship.

    The key is sometimes a literal and sometimes a local variable assigned a few
    lines earlier (`key = "CONFIRM_ENABLE"` / `key = "CONFIRM_DISABLE" if ...`),
    so a branch with a variable key yields one row per candidate -- and the test
    requires ALL of them to fit, which is the stricter reading.
    """
    rows = []
    for rel in BACKEND:
        source = _read(rel)
        tree = ast.parse(source)
        for func in ast.walk(tree):
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Local names assigned a CONFIRM_* literal anywhere in this function.
            named = {}
            for node in ast.walk(func):
                if not isinstance(node, ast.Assign):
                    continue
                for value in (node.value, node.value.body if hasattr(node.value, "body") else None,
                              node.value.orelse if hasattr(node.value, "orelse") else None):
                    if isinstance(value, ast.Constant) and isinstance(value.value, str) \
                            and KEY_CONST.match(value.value):
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                named.setdefault(target.id, set()).add(value.value)

            for node in ast.walk(func):
                if not isinstance(node, ast.Dict):
                    continue
                keys = {}
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        keys[key.value] = value
                if "confirm_key" not in keys:
                    continue

                candidates = set()
                for branch in _key_branches(keys["confirm_key"]):
                    if isinstance(branch, ast.Constant) and isinstance(branch.value, str):
                        candidates.add(branch.value)
                    elif isinstance(branch, ast.Name):
                        candidates |= named.get(branch.id, set())

                supplied = set()
                vars_node = keys.get("confirm_vars")
                if isinstance(vars_node, ast.Dict):
                    for k in vars_node.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            supplied.add(k.value)

                rows.append((rel, node.lineno, candidates, supplied))
    return rows


class TestTheScanFindsTheBranches(unittest.TestCase):
    def test_there_are_confirm_branches_to_check(self):
        rows = _walk_confirm_blocks()
        self.assertGreaterEqual(len(rows), 8, rows)

    def test_every_branch_names_at_least_one_key(self):
        unresolved = [(rel, line) for rel, line, keys, _ in _walk_confirm_blocks()
                      if not keys]
        self.assertEqual([], unresolved)

    def test_the_dictionaries_are_big_enough_to_be_real(self):
        dicts = _dicts()
        for lang in LANGS:
            self.assertGreater(len(dicts[lang]), 400, lang)

    def test_the_keys_we_found_exist_in_the_dictionaries(self):
        dicts = _dicts()
        seen = set()
        for _rel, _line, keys, _vars in _walk_confirm_blocks():
            seen |= keys
        self.assertGreaterEqual(len(seen), 6, sorted(seen))
        for key in sorted(seen):
            for lang in LANGS:
                self.assertIn(key, dicts[lang], "%s missing from %s" % (key, lang))


class TestEveryTemplateFitsTheBranchThatSendsIt(unittest.TestCase):
    def test_no_branch_leaves_a_placeholder_empty(self):
        """The whole point of the file.

        `format()` renders a missing name as "" -- no throw, no fallback -- so
        the only way to notice is to compare the template's wants with the
        branch's supplies. Both dictionaries are checked: `zh-CN` is looked up
        first on a Chinese Deck, and a translator can add a placeholder the
        English text never had.
        """
        dicts = _dicts()
        missing = []
        for rel, line, keys, supplied in _walk_confirm_blocks():
            for key in sorted(keys):
                for lang in LANGS:
                    template = dicts[lang].get(key)
                    if template is None:
                        continue
                    for want in PLACEHOLDER.findall(template):
                        if want not in supplied:
                            missing.append((key, lang, want, "%s:%d" % (rel, line)))
        self.assertEqual([], missing)

    def test_the_two_languages_ask_for_the_same_names(self):
        """A placeholder added in one language only is invisible until release."""
        dicts = _dicts()
        skew = []
        for key in dicts["en"]:
            left = set(PLACEHOLDER.findall(dicts["en"][key]))
            right = set(PLACEHOLDER.findall(dicts["zh-CN"][key]))
            if left != right:
                skew.append((key, sorted(left), sorted(right)))
        self.assertEqual([], skew)


class TestThePlanObjectInsideTheConfirmEnvelope(unittest.TestCase):
    """`plan` is a dict nested inside the confirm envelope, and nobody had looked.

    Round 92 checked the mod row, 93 the status payload, 94 the engine
    envelopes, 96 the main.py-assembled ones, 101 the descriptor's parallel
    lists. All of those compare a top-level shape. `plan` sits one level down
    and was never compared to `ConfirmPlan` in either direction:

      * 14 keys were being sent that the interface never named, so no reader
        could have typed them. Two of them (`fomod_warnings`, `fomod_selected`)
        are bolted on with `plan["..."] = ...` after the literal -- the same
        blind spot that cost a mutation in Round 96.
      * 0 keys were declared that nothing sends (that direction had already
        drifted the other way in earlier rounds, so it is worth asserting).

    The scan is per function. Four local variables are named `plan` with four
    unrelated shapes; pooling them by name invents fields (the first version of
    the audit script did exactly that and reported ten false positives).
    """

    def test_every_key_the_engines_put_in_plan_is_declared(self):
        declared = _declared_fields("ConfirmPlan")
        self.assertTrue(declared, "ConfirmPlan not found in src/types.ts")
        sent = set()
        for rel in BACKEND:
            sent |= _plan_keys(rel)
        self.assertGreaterEqual(len(sent), 20, sorted(sent))
        self.assertEqual([], sorted(sent - declared))

    def test_the_interface_promises_nothing_the_engines_do_not_send(self):
        declared = _declared_fields("ConfirmPlan")
        sent = set()
        for rel in BACKEND:
            sent |= _plan_keys(rel)
        self.assertEqual([], sorted(declared - sent))

    def test_the_scan_sees_both_spellings_of_a_plan(self):
        """A literal `"plan": {...}` and a local `plan = {...}` shipped by name.

        Only checking the literal form calls every correctly-sent field UNSENT.
        """
        engine = _plan_keys("deckymod/engine.py")
        self.assertIn("packageId", engine)          # via `plan = {...}`
        self.assertIn("txns", engine)               # literal, reclaim
        self.assertIn("moved", engine)              # literal, handover

    def test_the_scan_sees_keys_bolted_on_after_the_literal(self):
        smapi = _plan_keys("deckymod/smapi.py")
        self.assertIn("fomod_warnings", smapi)
        self.assertIn("fomod_selected", smapi)


class TestThisCheckerCanStillFail(unittest.TestCase):
    """A test that cannot fail is worse than no test (Round 93 lost a round to it)."""

    def test_a_template_asking_for_a_name_nobody_sends(self):
        dicts = _dicts()
        # CONFIRM_INSTALL_XML wants target + state; pretend the branch stopped
        # sending `target`, which is exactly what the Round 95 defect looked like.
        supplied = {"name", "pid", "state"}
        wants = set(PLACEHOLDER.findall(dicts["en"]["CONFIRM_INSTALL_XML"]))
        self.assertIn("target", wants)
        self.assertNotIn("target", supplied)
        self.assertNotEqual(set(), wants - supplied)

    def test_a_substitution_really_does_render_empty(self):
        """Mirror of src/i18n.ts:format() -- missing names become ""."""
        template = "Install {name} ({pid}) to {target}?"

        def fmt(vars_):
            return PLACEHOLDER.sub(
                lambda m: "" if vars_.get(m.group(1)) is None else str(vars_[m.group(1)]),
                template)

        # The name is gone, the punctuation that framed it is not -- which is
        # exactly why the damage reads as a typo rather than as a bug.
        self.assertEqual("Install Some Mod (some.mod) to ?",
                         fmt({"name": "Some Mod", "pid": "some.mod"}))
        self.assertEqual("Install Some Mod (some.mod) to ?",
                         fmt({"name": "Some Mod", "pid": "some.mod", "target": ""}))
        self.assertEqual("Install Some Mod (some.mod) to /m?",
                         fmt({"name": "Some Mod", "pid": "some.mod", "target": "/m"}))
