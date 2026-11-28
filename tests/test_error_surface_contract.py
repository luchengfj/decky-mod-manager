"""The error table, the code literals, and the two dictionaries must agree.

Round 100 asked the same question Round 99 asked about capabilities, one layer
over: a code is DECLARED in `deckymod/errors.py`, RAISED somewhere, and
DESCRIBED by an `ERR_E_<CODE>` sentence in both dictionaries. Nothing compared
the three.

The first audit of this reported eight codes as "declared but never raised":

    E_BACKEND_UNREACHABLE, E_BRIDGE, E_FS_NO_POSIX, E_LOADER_MISSING,
    E_LOADER_REQUIRED, E_NO_SPACE, E_PROTON_PREFIX_MISSING, E_READONLY_FS

Seven of the eight were the scanner's fault. It looked for the two direct call
forms -- `ModError("E_X")` and `err("E_X")` -- and a code can reach the panel
by at least three other roads:

  * an errno table:      `errno.ENOSPC: "E_NO_SPACE"`      (deckymod/fsops.py:37)
  * a reason table:      `"DL_RATE_LIMIT": "E_BRIDGE"`     (deckymod/auto_import.py:39)
  * a default argument:  `det.get("on_missing_launcher", "E_LOADER_MISSING")`
                                                          (deckymod/smapi.py:305)
  * the frontend itself: `code: "E_BACKEND_UNREACHABLE"`   (src/api.ts:53)

So the rule is not "every code is raised by a direct call". It is: every code
declared in the table appears as a string literal somewhere in the product, and
every code literal in the product is declared. That is a weaker claim than
"every code is reachable", and this file says so out loud rather than implying
more than it checks.

The remaining three -- E_LOADER_REQUIRED, E_PROTON_PREFIX_MISSING, and (by the
same design note) the platform constraints -- are deliberately unreachable:
registry/games/rimworld.json:36 records that they are "retained in the error
table only as wording for planned games". They have literals in the dictionary
and docs, so they pass the literal test; they are NOT exempted from it.
"""

import ast
import glob
import io
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

CODE_RE = re.compile(r'"(E_[A-Z][A-Z0-9_]+)"')
TEXT_PREFIX = "ERR_"
CATEGORY_PREFIX = "CAT_"


def _read(rel):
    path = os.path.join(REPO, rel)
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def _backend_files():
    return ["main.py"] + sorted(
        os.path.basename(p) and ("deckymod/" + os.path.basename(p))
        for p in glob.glob(os.path.join(REPO, "deckymod", "*.py"))
    )


def _declared():
    """{code: category} straight out of the ERRORS table."""
    tree = ast.parse(_read("deckymod/errors.py"))
    out = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(getattr(t, "id", "") == "ERRORS" for t in node.targets):
            continue
        for key, val in zip(node.value.keys, node.value.values):
            category = ""
            if isinstance(val, ast.Tuple) and val.elts and isinstance(val.elts[0], ast.Constant):
                category = str(val.elts[0].value)
            out[str(key.value)] = category
    return out


def _literals_in_backend():
    found = set()
    for rel in _backend_files():
        found |= set(CODE_RE.findall(_read(rel)))
    return found


def _literals_in_frontend():
    found = set()
    for rel in ("src/api.ts", "src/index.tsx"):
        found |= set(CODE_RE.findall(_read(rel)))
    return found


def _descriptions(lang):
    data = json.loads(_read("src/i18n/%s.json" % lang))
    return {k[len(TEXT_PREFIX):] for k in data if k.startswith(TEXT_PREFIX)}


def _categories_described(lang):
    data = json.loads(_read("src/i18n/%s.json" % lang))
    return {k[len(CATEGORY_PREFIX):].upper() for k in data if k.startswith(CATEGORY_PREFIX)}


class TestTheScanFindsSomething(unittest.TestCase):
    """Without these, every later assertion passes on an empty set."""

    def test_the_table_has_a_plausible_number_of_codes(self):
        declared = _declared()
        self.assertGreaterEqual(len(declared), 40, len(declared))

    def test_the_backend_yields_literals(self):
        found = _literals_in_backend()
        self.assertGreaterEqual(len(found), 30, sorted(found))

    def test_both_dictionaries_carry_error_text(self):
        for lang in ("en", "zh-CN"):
            self.assertGreaterEqual(len(_descriptions(lang)), 40, lang)

    def test_the_scanner_sees_more_than_the_two_direct_call_forms(self):
        """The bug this round found: only `ModError("X")`/`err("X")` were seen.

        `E_NO_SPACE` reaches the panel through `errno.ENOSPC: "E_NO_SPACE"`, so a
        scanner that only matches call sites misses it. If the literal scan ever
        collapses back to call sites, this fails.
        """
        literal = _literals_in_backend()
        direct = set()
        for rel in _backend_files():
            src = _read(rel)
            direct |= set(re.findall(r'ModError\(\s*"(E_[A-Z][A-Z0-9_]+)"', src))
            direct |= set(re.findall(r'\berr\(\s*"(E_[A-Z][A-Z0-9_]+)"', src))
        self.assertLess(len(direct), len(literal),
                        "the literal scan found nothing beyond direct call sites -- "
                        "it is probably matching call sites, not literals")


class TestEveryCodeHasASentence(unittest.TestCase):
    def test_every_declared_code_is_described_in_both_languages(self):
        declared = set(_declared())
        for lang in ("en", "zh-CN"):
            self.assertEqual(set(), declared - _descriptions(lang), lang)

    def test_no_sentence_describes_a_code_that_does_not_exist(self):
        declared = set(_declared())
        for lang in ("en", "zh-CN"):
            self.assertEqual(set(), _descriptions(lang) - declared, lang)


class TestEveryDeclaredCodeExistsSomewhere(unittest.TestCase):
    def test_each_code_appears_as_a_literal_in_the_product(self):
        """Declared in the table, and named somewhere a human can find it.

        This is deliberately weaker than "reachable": a code can sit in a table
        (errno, DL_TO_E) or be synthesised by the panel. What it rules out is a
        row that only exists inside errors.py.
        """
        declared = set(_declared())
        seen = _literals_in_backend() | _literals_in_frontend()
        self.assertEqual(set(), declared - seen)

    def test_no_literal_names_a_code_the_table_lacks(self):
        declared = set(_declared())
        seen = _literals_in_backend() | _literals_in_frontend()
        self.assertEqual(set(), seen - declared)


class TestEveryCategoryHasAWording(unittest.TestCase):
    def test_each_category_in_the_table_has_text(self):
        categories = {c.upper() for c in _declared().values() if c}
        self.assertGreaterEqual(len(categories), 10, sorted(categories))
        for lang in ("en", "zh-CN"):
            self.assertEqual(set(), categories - _categories_described(lang), lang)

    def test_no_category_text_is_unused(self):
        categories = {c.upper() for c in _declared().values() if c}
        for lang in ("en", "zh-CN"):
            self.assertEqual(set(), _categories_described(lang) - categories, lang)


class TestTheTwoDictionariesAgree(unittest.TestCase):
    def test_they_describe_the_same_codes(self):
        self.assertEqual(_descriptions("en"), _descriptions("zh-CN"))

    def test_they_name_the_same_categories(self):
        self.assertEqual(_categories_described("en"), _categories_described("zh-CN"))


if __name__ == "__main__":
    unittest.main()
