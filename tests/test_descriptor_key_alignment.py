"""The limitation list a descriptor ships in two parallel columns.

A descriptor carries the same limitation twice: `known_limitations` holds the
English prose that goes into the log, and `known_limitation_keys` holds the key
the panel resolves through the dictionaries. The panel uses the keys by index:

    const limitationKeys = status?.known_limitation_keys || [];
    const limitations = limitationKeys.length
      ? limitationKeys.map((k) => t(k))
      : (status?.known_limitations || []);

so "the same limitation twice" is only true if the two lists line up. Nothing
checked that. Round 95's orphan-key check had to exempt every key that comes
from data rather than from a literal `t("...")` call, and `known_limitation_keys`
is exactly such a set -- so the exemption that let the check pass is also what
left this unverified.

What was wrong in Round 101: `registry/games/stardew.json` shipped six prose
entries and six keys, and the last three were rotated:

    prose[3] GITHUB COVERAGE   keys[3] LIMIT_NO_UNIVERSAL
    prose[4] DIRECT URL        keys[4] LIMIT_GH_COVERAGE
    prose[5] no universal ...  keys[5] LIMIT_DIRECT_URL

The dictionaries were correct -- LIMIT_GH_COVERAGE really does say "GITHUB
COVERAGE", LIMIT_DIRECT_URL really does say "DIRECT URL". Only the descriptor
listed them in the wrong order, which is why the panel showed an English
sentence about one limitation beside a heading about another.

Two tests, because there are two ways to be wrong:

  * the two columns must agree on their length, and each pair must be about the
    same subject;
  * every key the data names must exist in both dictionaries, so a typo in a
    descriptor cannot silently render as a bare key name.

The subject check is a token-overlap heuristic, not an oracle. It compares the
words of the key (minus the family prefix and the stop words) against the words
of the prose, allowing a substring match so GH can stand for GITHUB. It is
deliberately loose: its job is to notice that two unrelated subjects ended up on
the same row, not to grade the wording. The loosest possible failure -- zero
shared tokens -- is what caught the rotation above, and the guard test below
proves the heuristic can still produce that failure.
"""

import io
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
GAMES = os.path.join(REPO, "registry", "games")

# Words that carry no subject: the key family prefix and ordinary glue.
STOP = {
    "LIMIT", "CP", "USER", "NO", "AND", "THE", "OF", "A", "TO", "IS", "IT",
    "IN", "FOR", "NOT", "ON", "BY", "WITH",
}

KEY_WORD = re.compile(r"[_]+")
PROSE_WORD = re.compile(r"[A-Za-z][A-Za-z0-9_.-]+")


def _read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def _descriptors():
    """Every game descriptor that ships a limitation list."""
    out = {}
    for name in sorted(os.listdir(GAMES)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(GAMES, name)
        data = json.loads(_read(path))
        keys = data.get("known_limitation_keys") or []
        if keys:
            out[name] = data
    return out


def _key_words(key):
    return {w for w in KEY_WORD.split(key.upper()) if w and w not in STOP}


def _prose_words(prose):
    return {
        w.upper().strip(".")
        for w in PROSE_WORD.findall(prose)
        if w.upper() not in STOP and len(w) > 2
    }


def _shared(key, prose):
    """Tokens the key and the prose have in common, or an empty set."""
    kt, pt = _key_words(key), _prose_words(prose)
    return {t for t in kt if any(t in w or w in t for w in pt)}


def _dictionaries():
    out = {}
    for lang in ("en", "zh-CN"):
        out[lang] = json.loads(_read(
            os.path.join(REPO, "src", "i18n", "%s.json" % lang)))
    return out


class TestTheScanFindsBothSides(unittest.TestCase):
    """Without this, a broken scanner would make everything below pass."""

    def test_it_finds_the_descriptors_that_ship_keys(self):
        found = _descriptors()
        self.assertGreaterEqual(len(found), 3, found)
        self.assertIn("stardew.json", found)

    def test_it_reads_a_column_of_keys_from_each(self):
        for name, data in _descriptors().items():
            keys = data.get("known_limitation_keys") or []
            self.assertGreaterEqual(len(keys), 2, name)
            for key in keys:
                self.assertTrue(_key_words(key), "%s: %r has no subject words"
                                % (name, key))

    def test_it_loads_both_dictionaries(self):
        dicts = _dictionaries()
        for lang, table in dicts.items():
            self.assertGreaterEqual(len(table), 400, lang)

    def test_the_heuristic_can_still_fail(self):
        """A rotation is what this detector exists to catch.

        Feeding it the pair that used to ship proves the empty overlap is
        reachable -- otherwise `_shared` could be returning tokens for
        everything and no assertion below would ever fire.
        """
        prose = ("GITHUB COVERAGE: downloads come from GitHub Releases.")
        self.assertEqual(_shared("LIMIT_NO_UNIVERSAL", prose), set())
        self.assertTrue(_shared("LIMIT_GH_COVERAGE", prose))


class TestTheTwoColumnsDescribeTheSameThing(unittest.TestCase):
    def test_the_columns_are_the_same_length(self):
        for name, data in _descriptors().items():
            prose = data.get("known_limitations") or []
            keys = data.get("known_limitation_keys") or []
            self.assertEqual(len(prose), len(keys),
                             "%s: %d sentences, %d keys"
                             % (name, len(prose), len(keys)))

    def test_each_row_is_about_the_same_subject(self):
        offenders = []
        for name, data in _descriptors().items():
            prose = data.get("known_limitations") or []
            keys = data.get("known_limitation_keys") or []
            for i, (text, key) in enumerate(zip(prose, keys)):
                if not _shared(key, text):
                    offenders.append((name, i, key, text[:48]))
        self.assertEqual([], offenders, offenders)


class TestEveryKeyTheDataNamesExists(unittest.TestCase):
    def test_every_declared_key_is_in_both_dictionaries(self):
        dicts = _dictionaries()
        missing = []
        for name, data in _descriptors().items():
            for key in data.get("known_limitation_keys") or []:
                for lang, table in dicts.items():
                    if key not in table:
                        missing.append((name, lang, key))
        self.assertEqual([], missing, missing)

    def test_the_user_game_keys_are_covered_too(self):
        """`deckymod/user_games.py` ships another family of these keys."""
        source = _read(os.path.join(REPO, "deckymod", "user_games.py"))
        found = sorted(set(re.findall(r'"(USER_LIMIT_[A-Z_]+)"', source)))
        self.assertGreaterEqual(len(found), 2, found)
        dicts = _dictionaries()
        for key in found:
            for lang, table in dicts.items():
                self.assertIn(key, table, "%s missing from %s" % (key, lang))


class TestEachKeyNameDescribesItsOwnSentence(unittest.TestCase):
    """The third column: a key name against the English text behind it.

    The first two classes check that a descriptor's prose and its key list sit
    on the same subject. That still leaves the key against its own dictionary
    value -- and it is a separate failure mode: a descriptor can be perfectly
    aligned while the sentence the key resolves to is about something else.

    The mutation harness found this gap. Swapping the subject of
    `LIMIT_GH_COVERAGE`'s English value ("GITHUB COVERAGE" -> "DIRECT URL")
    left every other test green, because nothing compared the name of a key
    with the words it stands for.
    """

    FAMILIES = ("LIMIT_", "CP_LIMIT_", "USER_LIMIT_")

    def test_the_families_are_all_present(self):
        en = _dictionaries()["en"]
        for prefix in self.FAMILIES:
            hits = [k for k in en if k.startswith(prefix)]
            self.assertGreaterEqual(len(hits), 2, prefix)

    def test_every_key_name_matches_its_english_value(self):
        en = _dictionaries()["en"]
        keys = sorted(k for k in en if k.startswith(self.FAMILIES))
        self.assertGreaterEqual(len(keys), 10, keys)
        offenders = [(k, en[k][:48]) for k in keys if not _shared(k, en[k])]
        self.assertEqual([], offenders, offenders)

    def test_the_two_languages_say_the_same_number_of_things(self):
        """A missing translation shows as a key absent from one dictionary."""
        dicts = _dictionaries()
        for prefix in self.FAMILIES:
            en = {k for k in dicts["en"] if k.startswith(prefix)}
            zh = {k for k in dicts["zh-CN"] if k.startswith(prefix)}
            self.assertEqual(en, zh, "%s: %r" % (prefix, en ^ zh))


if __name__ == "__main__":
    unittest.main()
