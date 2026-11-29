"""Every code the table declares can be seen by somebody -- or says why not.

Round 100 asked whether each code appears as a literal somewhere, and wrote in
its own docstring that this was weaker than reachability. This file is the
stronger claim, because "appears as a literal" is satisfied by a comment.

A code reaches the panel by one of five roads:

  1. direct    `err("E_X")` / `ModError("E_X")` / `make_error("E_X")`
  2. table     a dict VALUE some producer reads
               `errno.ENOSPC: "E_NO_SPACE"`      deckymod/fsops.py:37
               `"DL_RATE_LIMIT": "E_BRIDGE"`     deckymod/auto_import.py:39
  3. default   a default argument that flows into a raise
               `det.get("on_missing_launcher", "E_LOADER_MISSING")` then
               `raise ModError(on_missing, ...)`  deckymod/smapi.py:305-306
  4. data      a registry JSON supplies the name
  5. frontend  the panel synthesizes it itself    src/api.ts:53

What this measures and what it does not: it proves a NAME is present on some
road. It does not prove that road is travelled at runtime -- an errno table
entry for EROFS is reachable only if the filesystem actually says EROFS. The
runner is elsewhere (behaviour tests); this file is about the shape.

Two codes fail all five roads, and both are in the `planned` category:

    E_LOADER_REQUIRED, E_PROTON_PREFIX_MISSING

`registry/games/rimworld.json:36` says so in words: they are "retained in the
error table only as wording for planned games". That is a deliberate decision,
so the rule this file enforces is not "zero unreachable codes" -- it is:

    a code is unreachable IF AND ONLY IF its category is `planned`

which lets a future code be added as wording for a planned game (it just has to
be filed under `planned`), and makes an accidentally unreachable shipped code
fail loudly (it will not be in that category).
"""

import glob
import io
import json
import os
import re
import tokenize
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

# `_strip_python_comments` rebuilds the source by joining tokens with a space,
# so `err("E_X")` comes back as `err ( "E_X" )`. Every pattern below therefore
# tolerates whitespace on both sides of every separator. Getting this wrong is
# not hypothetical: the first run of this file found ZERO codes on the direct
# road because `err\(` did not match `err (`, and the guard in
# `test_every_road_produces_something` is what surfaced it.
DIRECT_RE = re.compile(r'\b(?:err|ModError|make_error)\s*\(\s*"(E_[A-Z0-9_]+)"')
VALUE_RE = re.compile(r'"(E_[A-Z0-9_]+)"\s*[,})]')
ERRNO_RE = re.compile(r'errno\s*\.\s*[A-Z0-9_]+\s*:\s*"(E_[A-Z0-9_]+)"')
CODE_ANY_RE = re.compile(r'"(E_[A-Z0-9_]+)"')
ROW_RE = re.compile(r'^\s{4}"(E_[A-Z0-9_]+)":\s*\("([a-z]+)"', re.M)
DEFAULT_ARG_RE = (
    r'det\s*\.\s*get\s*\(\s*"on_missing_launcher"\s*,\s*"E_LOADER_MISSING"\s*\)')

PLANNED = "planned"


def _read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def _backend_source():
    """All backend python, comments stripped, joined."""
    parts = []
    for path in _backend_files():
        if path.endswith("errors.py"):
            continue
        parts.append(_strip_python_comments(_read(path)))
    return "\n".join(parts)


def _backend_files():
    return [os.path.join(REPO, "main.py")] + sorted(
        glob.glob(os.path.join(REPO, "deckymod", "*.py")))


def _frontend_files():
    out = []
    for pat in ("src/*.ts", "src/*.tsx", "src/components/*.tsx"):
        out += sorted(glob.glob(os.path.join(REPO, pat.replace("/", os.sep))))
    return out


def _data_files():
    return sorted(glob.glob(os.path.join(REPO, "registry", "**", "*.json"),
                            recursive=True))


def _columns(node, key):
    """Codes named under `key` in a JSON object, at any depth.

    Yields (json_pointer_ish_path, key_name, code) so the caller can require a
    reader for the key rather than guessing from the code alone.
    """
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and CODE_ANY_RE.fullmatch('"%s"' % v):
                out.append((k, v))
            elif k == key and isinstance(v, str) and CODE_ANY_RE.fullmatch('"%s"' % v):
                out.append((k, v))
            else:
                out += _columns(v, key)
    elif isinstance(node, list):
        for item in node:
            out += _columns(item, key)
    return out


def data_roads():
    """Codes the registry DECLARES **and** some backend code actually reads.

    Round 103: this road used to count any `E_*`-shaped string anywhere in a
    registry file, which made it exactly the weakness this whole file exists to
    fix -- "appears as a literal" rather than "somebody can see it". It found
    one code by itself, `on_detect: E_EXTERNAL_MANAGER_READONLY` in
    registry/loaders/smapi.json, and nothing in the repo ever read `on_detect`.
    A registry entry nobody parses is a comment with syntax checking.

    So the key that carries the code must appear as a string in backend code.
    """
    backend = _backend_source()
    found = set()
    for path in _data_files():
        try:
            raw = json.loads(_read(path))
        except ValueError:
            continue
        for key, code in _columns(raw, ""):
            if '"%s"' % key in backend:
                found.add(code)
    return found


def _strip_python_comments(src):
    """Drop `#` comments so a mention in prose cannot count as a road.

    Round 99 learned this the hard way: GATED_ELSEWHERE's `why` text named a
    file, and a test that searched the raw text passed while nothing enforced
    anything. A code named only in a comment is a code named only in a comment.
    """
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT:
                continue
            out.append(tok.string)
    except (tokenize.TokenError, IndentationError):
        return src
    return " ".join(out)


def declared_codes():
    return re.findall(r'^\s{4}"(E_[A-Z0-9_]+)":',
                      _read(os.path.join(REPO, "deckymod", "errors.py")), re.M)


def code_categories():
    rows = ROW_RE.findall(_read(os.path.join(REPO, "deckymod", "errors.py")))
    return dict(rows)


def roads(strip_comments=True):
    """The five roads, as sets of code names."""
    direct, table, frontend, data = set(), set(), set(), set()

    for path in _backend_files():
        if path.endswith("errors.py"):
            continue
        text = _read(path)
        if strip_comments:
            text = _strip_python_comments(text)
        direct |= set(DIRECT_RE.findall(text))
        table |= set(VALUE_RE.findall(text))
        table |= set(ERRNO_RE.findall(text))

    for path in _frontend_files():
        frontend |= set(VALUE_RE.findall(_read(path)))

    data = data_roads()

    return {"direct": direct, "table": table,
            "frontend": frontend, "data": data}


def reachable():
    found = roads()
    return set().union(*found.values())


class TestTheScanFindsAllFiveRoads(unittest.TestCase):
    def test_the_table_declares_a_plausible_number_of_codes(self):
        self.assertGreaterEqual(len(declared_codes()), 45)

    def test_every_road_produces_something(self):
        """A road that finds nothing means the regex broke, not that it is clean."""
        found = roads()
        for name, got in found.items():
            self.assertTrue(got, "the %s road found nothing -- the regex is dead"
                            % name)

    def test_the_union_covers_most_of_the_table(self):
        covered = reachable() & set(declared_codes())
        self.assertGreaterEqual(len(covered), 45)

    def test_stripping_comments_does_not_invent_or_lose_a_road(self):
        """Nothing is reachable only because a comment names it."""
        with_comments = set().union(*roads(strip_comments=False).values())
        without = set().union(*roads(strip_comments=True).values())
        codes = set(declared_codes())
        self.assertEqual(with_comments & codes, without & codes)


class TestUnreachableMeansPlanned(unittest.TestCase):
    def test_no_shipped_code_is_unreachable(self):
        """The rule that earns this file its place."""
        cats = code_categories()
        worst = [(c, cats.get(c)) for c in declared_codes()
                 if c not in reachable() and cats.get(c) != PLANNED]
        self.assertEqual(worst, [],
                         "these codes can never be seen and are not filed as "
                         "planned: %r" % (worst,))

    def test_no_planned_code_is_secretly_reachable(self):
        """The converse: `planned` must mean something.

        If a planned code gained a real producer, the category would be
        misleading -- either promote it or remove the producer.
        """
        cats = code_categories()
        lies = [c for c in declared_codes()
                if cats.get(c) == PLANNED and c in reachable()]
        self.assertEqual(lies, [],
                         "filed as planned but reachable: %r" % (lies,))

    def test_the_planned_category_is_not_empty(self):
        """If it ever empties, this file's escape hatch has no users and the
        exemption should be deleted rather than left as an unused door."""
        cats = code_categories()
        self.assertTrue([c for c in declared_codes() if cats.get(c) == PLANNED])

    def test_the_grouping_is_not_a_coincidence(self):
        """Exactly the planned set is unreachable -- state it as one fact."""
        cats = code_categories()
        unreachable = {c for c in declared_codes() if c not in reachable()}
        planned = {c for c in declared_codes() if cats.get(c) == PLANNED}
        self.assertEqual(unreachable, planned)


class TestTheRoadsPickUpTheRealProducers(unittest.TestCase):
    """Named regressions: each road has one code that ONLY it finds."""

    def test_a_table_row_is_how_no_space_is_reached(self):
        found = roads()
        self.assertIn("E_NO_SPACE", found["table"])
        self.assertNotIn("E_NO_SPACE", found["direct"])

    def test_a_reason_table_is_how_bridge_is_reached(self):
        found = roads()
        self.assertIn("E_BRIDGE", found["table"])
        self.assertNotIn("E_BRIDGE", found["direct"])

    def test_a_default_argument_is_how_loader_missing_is_reached(self):
        found = roads()
        self.assertIn("E_LOADER_MISSING", found["table"])
        text = _strip_python_comments(
            _read(os.path.join(REPO, "deckymod", "smapi.py")))
        # Whitespace-tolerant on purpose: the comment stripper rebuilds the
        # source token by token, so this line comes back as
        # `det . get ( "on_missing_launcher" , "E_LOADER_MISSING" )`.
        ok = re.search(DEFAULT_ARG_RE, text) is not None
        self.assertTrue(ok, "the default-argument road to E_LOADER_MISSING is gone")

    def test_the_frontend_is_how_backend_unreachable_is_reached(self):
        found = roads()
        self.assertIn("E_BACKEND_UNREACHABLE", found["frontend"])
        self.assertNotIn("E_BACKEND_UNREACHABLE", found["table"])

    def test_the_errno_table_entries_all_name_declared_codes(self):
        """A typo in ERRNO_MAP would surface as E_UNKNOWN at runtime."""
        import sys
        sys.path.insert(0, REPO)
        from deckymod import fsops  # noqa: E402
        sys.path.remove(REPO)
        codes = set(declared_codes())
        stray = sorted(set(fsops.ERRNO_MAP.values()) - codes)
        self.assertEqual(stray, [], "ERRNO_MAP names codes the table lacks: %r" % (stray,))

    def test_the_errno_table_actually_maps_to_what_it_says(self):
        """Exercise the producer, not just the dict.

        `map_oserror` is the only caller, and nothing tested it before this
        round -- so a mapping that pointed at the wrong code would have been
        invisible.
        """
        import sys
        sys.path.insert(0, REPO)
        from deckymod import fsops  # noqa: E402
        sys.path.remove(REPO)
        for err, want in sorted(fsops.ERRNO_MAP.items()):
            got = fsops.map_oserror(OSError(err, "probe")).code
            self.assertEqual(got, want, "errno %d: expected %s, got %s"
                             % (err, want, got))


class TestNobodyInventsAVocabulary(unittest.TestCase):
    """Codes may be synthesized, but only out of the declared vocabulary.

    Round 103 found `src/uninstallFlow.tsx` minting `E_NO_CONFIRM` on a branch
    where the backend answered ok with no confirm payload. That code is in no
    table and has no `ERR_` sentence, so `errorText()` would have rendered the
    bare token "E_NO_CONFIRM" as the user-facing message. The fix was to use
    E_UNKNOWN -- "the backend did something the panel did not expect" is exactly
    what E_UNKNOWN means.
    """

    def test_every_code_the_frontend_names_is_declared(self):
        declared = set(declared_codes())
        stray = sorted(roads()["frontend"] - declared)
        self.assertEqual(stray, [],
                         "the panel names codes the backend does not declare, "
                         "and each one would render as an untranslated token: %r"
                         % (stray,))

    def test_every_declared_frontend_code_has_a_sentence(self):
        """Declared is not enough -- the message comes from ERR_<code>."""
        dicts = json.loads(_read(os.path.join(REPO, "src", "i18n", "en.json")))
        missing = sorted("ERR_%s" % c for c in roads()["frontend"]
                         if "ERR_%s" % c not in dicts)
        self.assertEqual(missing, [],
                         "these panel-synthesized codes have no English text: %r"
                         % (missing,))


_LEADING_CODE = re.compile(r"^\s*(E_[A-Z0-9_]+)")


def _code_shaped_values(raw, where):
    """Values that BEGIN with a code but are not exactly one.

    Extracted from the test body so `test_the_scan_can_still_fail` can feed it
    a synthetic offender: a check that has never been shown to produce a
    non-empty result is indistinguishable from one that returns [] always.
    """
    out = []
    for key_path, value in _strings(raw, ""):
        if not _LEADING_CODE.match(value):
            continue
        if CODE_ANY_RE.fullmatch('"%s"' % value):
            continue
        out.append((where, key_path, value))
    return out


def _strings(node, key):
    """Every string value in a JSON object, with a path to it.

    Separate from `_columns`, which only yields values that ARE codes. This
    walker has to see the near-misses too, or the check above can never fire.
    """
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            out += _strings(v, (key + "/" + str(k)).lstrip("/"))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out += _strings(v, (key + "/" + str(i)).lstrip("/"))
    elif isinstance(node, str):
        out.append((key, node))
    return out


class TestARegistryCodeMustHaveAReader(unittest.TestCase):
    """A code declared in JSON is reachable only if something parses its key.

    Round 103: `registry/loaders/smapi.json` carried
    `"on_detect": "E_EXTERNAL_MANAGER_READONLY"` -- a code that appears in no
    table, so `ModError` would have rewritten it to E_UNKNOWN ("Unknown error
    code.") if anything had ever raised it. Nothing did: `grep -rn on_detect`
    found the declaration and no reader. The same round's lesson as Round 53,
    where `external_manager_markers` was decoration until it was passed through.
    """

    def test_the_data_road_only_counts_keys_somebody_reads(self):
        """A key may be unread only if the JSON says so in a `<key>_note`.

        That rule is what keeps this from becoming the usual blind spot: the
        exemption lives in the data, next to the key, and the test parses it.
        A note that nobody checks is decoration (Round 99); a note the test
        requires is a documented decision.
        """
        backend = _backend_source()
        unread = []
        for path in _data_files():
            try:
                raw = json.loads(_read(path))
            except ValueError:
                continue
            for key, code in _columns(raw, ""):
                if '"%s"' % key in backend:
                    continue
                if "%s_note" % key in json.dumps(raw):
                    continue
                unread.append((os.path.relpath(path, REPO), key, code))
        self.assertEqual(unread, [],
                         "these registry keys name an error code, no backend "
                         "code reads the key, and nothing explains why: %r"
                         % (unread,))

    def test_the_loader_catalog_is_currently_unread_on_purpose(self):
        """Pin the finding so it cannot drift back silently.

        The whole `external_manager` block in the loader catalog is unread --
        the engine takes markers from the game descriptor. This asserts the
        situation as it is, so that wiring it up later is a decision rather
        than an accident, and so the comment explaining it stays true.
        """
        loader = json.loads(_read(os.path.join(
            REPO, "registry", "loaders", "smapi.json")))
        ext = loader.get("external_manager") or {}
        self.assertIn("on_detect_note", ext,
                      "the note explaining why this block is unread was removed")



class TestAValueThatLooksLikeACodeMustBeOne(unittest.TestCase):
    """A registry value may not start with a code and continue in prose.

    Round 106: `registry/games/stardew.json` carries

        "on_external_manager": "E_EXTERNAL_MANAGER (read-only mode)"

    Nothing reads that key, so it never raises anything and the string was
    harmless. But it is shaped like configuration and it is not: if a future
    reader passed it to `ModError`, the exact-match table lookup would miss,
    `ModError.__init__` would rewrite the code to E_UNKNOWN, and the user would
    be told "An unexpected error occurred" for a condition the table describes
    in a full sentence. That rewrite is silent -- it only leaves
    `detail="Unknown error code."` when no detail is supplied.

    The rule is narrow on purpose: a value may mention a code anywhere
    ("...-> E_FILE_COLLISION. If so ..." in a `*_note` is fine, and so is the
    whole first sentence of a limitation). What it may not do is *begin* with
    one, because that is the shape a reader would trust.
    """

    def test_no_registry_value_starts_with_a_code_and_keeps_talking(self):
        offenders = []
        for path in _data_files():
            try:
                raw = json.loads(_read(path))
            except ValueError:
                continue
            offenders += _code_shaped_values(raw, os.path.relpath(path, REPO))
        self.assertEqual(offenders, [],
                         "these registry values begin with an error code but "
                         "are not one; a reader passing them to ModError would "
                         "get E_UNKNOWN: %r" % (offenders,))

    def test_a_code_shaped_value_would_really_become_unknown(self):
        """Prove the consequence rather than asserting it in a comment."""
        from deckymod.errors import ModError
        err = ModError("E_EXTERNAL_MANAGER (read-only mode)")
        self.assertEqual(err.code, "E_UNKNOWN")
        self.assertEqual(err.detail, "Unknown error code.")
        # ...while the bare code is the real one.
        self.assertEqual(ModError("E_EXTERNAL_MANAGER").code, "E_EXTERNAL_MANAGER")

    def test_the_scan_can_still_fail(self):
        """Feed it the exact shape it exists to find.

        Two mutations survived here before this test existed: replacing the
        whole verdict with `if True: continue` (making the scan vacuous) and
        dropping the bare-code exemption. Neither could be caught by real data,
        because the shipped descriptors are (now) clean.
        """
        bad = {"a": {"k": "E_EXTERNAL_MANAGER (read-only mode)"}}
        self.assertEqual(_code_shaped_values(bad, "synthetic"),
                         [("synthetic", "a/k", "E_EXTERNAL_MANAGER (read-only mode)")])
        good = {"a": {"k": "E_EXTERNAL_MANAGER"}}
        self.assertEqual(_code_shaped_values(good, "synthetic"), [])

    def test_the_rule_ignores_surrounding_whitespace(self):
        r"""The `\s*` in the pattern is load-bearing, and no shipped value uses it.

        Without the test, dropping `\s*` is an equivalent mutation against
        today's data -- which is exactly the kind of tolerance that silently
        stops applying the day somebody pads a JSON value.
        """
        padded = {"a": {"k": "  E_EXTERNAL_MANAGER (read-only mode)"}}
        self.assertEqual(len(_code_shaped_values(padded, "synthetic")), 1)
        self.assertEqual(CODE_ANY_RE.fullmatch('"  E_EXTERNAL_MANAGER"'), None,
                         "a padded bare code must be caught, not exempted")

    def test_the_key_that_used_to_be_wrong_is_now_a_real_code(self):
        """Pin the specific repair, so a revert is a red test, not a re-read."""
        raw = json.loads(_read(os.path.join(
            REPO, "registry", "games", "stardew.json")))
        value = (raw.get("loader_detection") or {}).get("on_external_manager")
        self.assertEqual(value, "E_EXTERNAL_MANAGER")
        self.assertIn("on_external_manager_note",
                      raw.get("loader_detection") or {},
                      "an unread key must say so, in the data, next to itself")
        # The engine raises this code unconditionally, so the descriptor must
        # not be able to weaken it -- same reasoning as Round 53's
        # refuse_if_external_manager.
        # _backend_source() strips comments and rebuilds with " ".join, so a
        # literal `raise ModError("X"` never appears there -- the regexes in
        # this file tolerate the inserted spaces for exactly that reason.
        backend = _backend_source()
        self.assertRegex(
            backend,
            r'raise\s+ModError\s*\(\s*"E_EXTERNAL_MANAGER"',
            "the engine must still raise this code itself")
        # Assert the KEY IS ABSENT, not that one particular spelling of a
        # read is absent. The first version of this line matched only
        # `det.get("on_external_manager")`, which a mutation spelling the read
        # as `(d.get("loader_detection") or {}).get("on_external_manager")`
        # walked straight past. A key with no reader has no spelling.
        self.assertNotIn(
            "on_external_manager", backend,
            "the key is unread on purpose: a descriptor must not be able to "
            "switch off an unconditional refusal (Round 53)")

    def test_the_scan_sees_the_prose_it_is_looking_for(self):
        """Guard on the scanner: a value it cannot see is not a clean value."""
        self.assertTrue(_strings({"a": {"b": "E_X and more"}}, "") != [],
                        "the string walker found nothing in a nested value")
        self.assertTrue(_LEADING_CODE.match("E_STATE_EXTERNAL and more"))
        self.assertIsNone(_LEADING_CODE.match("COEXISTENCE: if ... E_X ..."))

if __name__ == "__main__":
    unittest.main()
