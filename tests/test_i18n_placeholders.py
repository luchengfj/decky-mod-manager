"""The two dictionaries and the 420 call sites must agree about placeholders.

Round 95 found this by accident, while auditing something else: `INBOX_SUB` said
`{path}` in both dictionaries while the caller supplied `{roots}`, so the modal
told the user "Inbox: " and then a blank line where every import directory
should have been listed. Nothing failed. `t()` does not care that a placeholder
was never filled -- `format()` simply leaves the template's braces alone when
the variable is missing... except it does not: it substitutes the empty string,
so the user saw a gap and no way to know something was supposed to be there.

The second defect was the reverse: `t("STATUS_FAILED", "Failed")` at one call
site passed no variables at all, so `format()` replaced `{msg}` with "" and the
line read "Failed: ". Same silence, opposite direction.

Neither has a type. `t()`'s signature is `(key: string, fallback?: string,
vars?: Record<string, ...>)`, so TypeScript cannot connect a dictionary entry's
braces to the object a caller passes two arguments later, and it certainly
cannot see that the caller used `roots` where the text expects `path`.

So this module checks the three things that have to line up:

  1. every key's English and Chinese text carry the SAME placeholder set;
  2. every call site supplies every placeholder its key's text asks for;
  3. and the scan itself finds something -- a scanner that silently matches
     nothing passes all of the above.

A fourth check rides along: a key that no call site mentions is either dead or
reached through a variable (`t(data.confirm_key)`, `t(known_limitation_keys[i])`).
Those families are named explicitly rather than guessed at, because Round 85
already learned that "count the literal t(\"KEY\") occurrences" undercounts by
more than half.
"""
import io
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SRC = os.path.join(REPO, "src")

PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
CALL_START = re.compile(r'\bt\(\s*"([A-Z0-9_]+)"')

# Keys whose text is built at runtime rather than written at a call site.
# Round 85's census already documented these families; they are listed so the
# "is this key used" check does not have to rediscover them.
DYNAMIC_KEY_PREFIXES = ("ERR_", "CAT_", "ERRR_")


def _read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def _dicts():
    en = json.loads(_read(os.path.join(SRC, "i18n", "en.json")))
    zh = json.loads(_read(os.path.join(SRC, "i18n", "zh-CN.json")))
    return en, zh


def _source_files():
    out = []
    for root, _dirs, files in os.walk(SRC):
        for name in sorted(files):
            if name.endswith((".ts", ".tsx")):
                out.append(os.path.join(root, name))
    return out


def _calls(src):
    """Yield (key, argument_text) for every `t("KEY", ...)` in `src`.

    The argument text is everything after the key up to the call's closing
    paren, found by depth counting with string literals skipped. A regex cannot
    do this: several call sites contain nested parens, `+` concatenation across
    lines, and braces inside string literals.
    """
    for m in CALL_START.finditer(src):
        i = m.end()
        depth = 1
        while i < len(src) and depth:
            ch = src[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch in "\"'`":
                quote = ch
                i += 1
                while i < len(src) and src[i] != quote:
                    i += 2 if src[i] == "\\" else 1
            i += 1
        yield m.group(1), src[m.end():i - 1]


def _strip_literals(arg_text):
    """Blank out string-literal contents, keeping their quotes.

    Without this the check is fooled by the text itself: every `t()` call in
    this codebase passes its English fallback as the second argument, and that
    fallback contains the same `{roots}` the dictionary does. Searching the raw
    argument text therefore finds `{roots}` even when the caller passes
    `{ path: ... }` in the object -- which is exactly the mutation that survived
    the first version of this test.
    """
    out = []
    i = 0
    while i < len(arg_text):
        ch = arg_text[i]
        if ch in "\"'`":
            quote = ch
            out.append(quote)
            i += 1
            while i < len(arg_text) and arg_text[i] != quote:
                if arg_text[i] == "\\":
                    i += 2
                else:
                    i += 1
            out.append(quote)
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _supplies(arg_text, name):
    """Does this call site bind `name` in its vars object?

    Two legal spellings: an explicit property (`name: value`) and ES2015
    shorthand (`{ name, other }`). String literals are removed first -- see
    `_strip_literals` for why that is not optional here.
    """
    code = _strip_literals(arg_text)
    if re.search(r"\b%s\s*:" % re.escape(name), code):
        return True
    return bool(re.search(r"[\{,]\s*%s\s*(?:,|\})" % re.escape(name), code))


class TestTheScanFindsWhatItClaims(unittest.TestCase):
    """A scanner that matches nothing satisfies every assertion below."""

    def test_the_call_scan_finds_the_call_sites(self):
        total = 0
        for path in _source_files():
            total += len(list(_calls(_read(path))))
        # 420 when this was written. The number is asserted rather than merely
        # printed: if a refactor renames t() or moves calls behind a helper,
        # every placeholder check below becomes vacuous and must say so.
        self.assertGreaterEqual(total, 400, total)

    def test_the_dictionaries_are_both_substantial(self):
        en, zh = _dicts()
        self.assertGreaterEqual(len(en), 440, len(en))
        self.assertEqual(set(en), set(zh))

    def test_placeholders_are_actually_found_in_the_text(self):
        """Guard against the regex silently matching nothing."""
        en, _zh = _dicts()
        with_braces = [k for k, v in en.items()
                       if isinstance(v, str) and PLACEHOLDER.search(v)]
        self.assertGreaterEqual(len(with_braces), 60, len(with_braces))


class TestBothLanguagesAskForTheSameThings(unittest.TestCase):
    def test_every_key_has_matching_placeholders(self):
        en, zh = _dicts()
        mismatched = {}
        for key, text in en.items():
            if not isinstance(text, str):
                continue
            a = set(PLACEHOLDER.findall(text))
            b = set(PLACEHOLDER.findall(zh.get(key, "")))
            if a != b:
                mismatched[key] = {"en": sorted(a), "zh": sorted(b)}
        self.assertEqual({}, mismatched)


class TestEveryCallSiteFillsWhatTheTextAsksFor(unittest.TestCase):
    def test_no_placeholder_is_left_unfilled(self):
        en, _zh = _dicts()
        offenders = []
        for path in _source_files():
            rel = os.path.relpath(path, REPO).replace("\\", "/")
            for key, arg_text in _calls(_read(path)):
                text = en.get(key)
                if not isinstance(text, str):
                    continue
                for name in PLACEHOLDER.findall(text):
                    if not _supplies(arg_text, name):
                        offenders.append((rel, key, name))
        self.assertEqual([], offenders)

    def test_the_two_defects_this_round_fixed_stay_fixed(self):
        """Named explicitly, because a generic rule can be satisfied by
        weakening it while these two would silently come back."""
        en, zh = _dicts()
        # The inbox subtitle lists directories; the variable is `roots`.
        self.assertIn("{roots}", en["INBOX_SUB"])
        self.assertIn("{roots}", zh["INBOX_SUB"])
        self.assertNotIn("{path}", en["INBOX_SUB"])
        # And the call site must pass it.
        src = _read(os.path.join(SRC, "index.tsx"))
        for key, arg_text in _calls(src):
            if key == "INBOX_SUB":
                self.assertTrue(_supplies(arg_text, "roots"), arg_text[:200])

    def test_a_failure_line_never_renders_a_template(self):
        """`t("STATUS_FAILED", "Failed")` with no vars printed "Failed: "."""
        src = _read(os.path.join(SRC, "index.tsx"))
        for key, arg_text in _calls(src):
            if key != "STATUS_FAILED":
                continue
            self.assertTrue(_supplies(arg_text, "msg"),
                            "STATUS_FAILED rendered without its numerator: "
                            + " ".join(arg_text.split())[:120])


class TestTheUnusedKeyCheckUsesTheDocumentedFamilies(unittest.TestCase):
    """Round 85 already learned how to count this, and how not to.

    Counting literal `t("KEY")` occurrences undercounts by more than half: the
    backend hands keys over in data (`confirm_key`, `known_limitation_keys`,
    the `HIST_*` map's second column), and three families are built by string
    concatenation at lookup time. The rule that survives all four shapes is
    negative -- a key is dead only when the name appears nowhere at all outside
    the dictionaries, in neither the front end, the back end, nor the registry.
    """

    def _all_source_text(self):
        """Every file a key name could legitimately be mentioned in."""
        chunks = []
        for rel_root in ("src", "deckymod", "registry"):
            base = os.path.join(REPO, rel_root)
            for root, _dirs, files in os.walk(base):
                if "__pycache__" in root:
                    continue
                for name in sorted(files):
                    if not name.endswith((".py", ".ts", ".tsx", ".json")):
                        continue
                    if rel_root == "src" and os.sep + "i18n" + os.sep in root + os.sep:
                        continue  # the dictionaries themselves are not evidence
                    chunks.append(_read(os.path.join(root, name)))
        chunks.append(_read(os.path.join(REPO, "main.py")))
        return "\n".join(chunks)

    def test_no_orphan_key_outside_the_runtime_built_families(self):
        en, _zh = _dicts()
        haystack = self._all_source_text()
        orphans = sorted(k for k in en
                         if k not in haystack
                         and not k.startswith(DYNAMIC_KEY_PREFIXES))
        self.assertEqual([], orphans)

    def test_the_haystack_is_not_empty(self):
        """Without this, a failed walk would make the check above vacuous."""
        self.assertGreater(len(self._all_source_text()), 100_000)


if __name__ == "__main__":
    unittest.main()
