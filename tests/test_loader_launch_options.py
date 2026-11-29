"""Round 104: a launch-option line the descriptors declare must reach the panel.

Four of the six loader descriptors declare `launch_requirements.launch_options_template`,
and three user-facing strings promise the panel shows it:

  * registry/loaders/bepinex5.json `notes` -- "the panel shows the text and the
    user pastes it in Steam themselves"
  * deckymod/root_merge.py `_loader_confirm_text` -- "the panel shows the text
    to paste yourself"
  * src/i18n/en.json `USER_LIMIT_LAUNCHOPTS` -- same promise, shown on every
    user-configured game

Nothing read the field. `grep -rn launch_options_template --include=*.py` was
empty, and so was the same grep over src/. The panel showed the loader's name
and hint, never the one line the user actually needs.

This is the same shape as Round 103's `on_detect` and Round 90's `rollback`:
a descriptor (or a capability) declaring a promise that no code honours. What
differs is the direction -- here the field is real data the user needs, not a
code name.

The plugin still never WRITES a launch option; `launch_option_edit` is false in
every descriptor and `USER_LIMIT_LAUNCHOPTS` says so. This only carries the
text through to where the user can read it.
"""
import ast
import io
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LOADERS = os.path.join(REPO, "registry", "loaders")
MAIN = os.path.join(REPO, "main.py")
INDEX = os.path.join(REPO, "src", "index.tsx")
API = os.path.join(REPO, "src", "api.ts")
TYPES = os.path.join(REPO, "src", "types.ts")


def _read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def _loader_docs():
    out = {}
    for name in sorted(os.listdir(LOADERS)):
        if name.endswith(".json"):
            out[name] = json.loads(_read(os.path.join(LOADERS, name)))
    return out


def _declaring():
    """Loader ids whose descriptor declares a launch-options template."""
    out = {}
    for name, doc in _loader_docs().items():
        reqs = doc.get("launch_requirements") or {}
        text = str(reqs.get("launch_options_template") or "").strip()
        if text:
            out[str(doc.get("id") or name)] = text
    return out


def _loader_offers_source():
    """The dict literal `_loader_offers` appends to `out`."""
    tree = ast.parse(_read(MAIN))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_loader_offers":
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute) \
                        and inner.func.attr == "append" and inner.args:
                    arg = inner.args[0]
                    if isinstance(arg, ast.Dict):
                        keys = [k.value for k in arg.keys
                                if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                        if "browse_url" in keys:
                            return keys
    return []


class TestTheDescriptorsStillDeclareIt(unittest.TestCase):
    def test_at_least_three_loaders_declare_a_template(self):
        got = _declaring()
        self.assertGreaterEqual(len(got), 3, got)

    def test_every_template_is_a_real_launch_option_line(self):
        for lid, text in _declaring().items():
            self.assertIn("%command%", text, lid)
            self.assertEqual(text, text.strip(), lid)

    def test_the_bepinex_line_names_the_dll_override(self):
        got = _declaring()
        self.assertIn("bepinex5", got)
        self.assertIn("winhttp.dll", got["bepinex5"])

    def test_smapi_declares_a_line_that_is_not_a_dll_override(self):
        got = _declaring()
        self.assertIn("smapi", got)
        self.assertIn("StardewModdingAPI", got["smapi"])
        self.assertNotIn("WINEDLLOVERRIDES", got["smapi"])


class TestTheBackendPassesItThrough(unittest.TestCase):
    def test_loader_offers_carries_the_template(self):
        keys = _loader_offers_source()
        self.assertIn("launch_options_template", keys, keys)
        self.assertIn("needs_proton", keys, keys)

    def test_it_reads_the_field_from_the_descriptor(self):
        src = _read(MAIN)
        self.assertIn('doc.get("launch_requirements")', src)

    def test_the_rpc_does_not_edit_any_launch_option(self):
        """It only carries the text. No writer may exist for launch options."""
        for rel in ("main.py",):
            text = _read(os.path.join(REPO, rel))
            self.assertNotIn("steam_launch_options", text)
        for name in sorted(os.listdir(os.path.join(REPO, "deckymod"))):
            if not name.endswith(".py") or name == "file_drop.py":
                continue
            text = _read(os.path.join(REPO, "deckymod", name))
            self.assertNotIn("launch_options_template", text, name)


def _loader_row_block():
    """The `rows.push({...})` inside `for (const ld of loaders)`, as text."""
    src = _read(INDEX)
    start = src.find("for (const ld of loaders) {")
    if start < 0:
        return ""
    end = src.find("showListModal(", start)
    if end < 0:
        end = start + 4000
    return src[start:end]


class TestThePanelShowsIt(unittest.TestCase):
    def test_the_row_renders_the_template(self):
        src = _read(INDEX)
        self.assertIn("launch_options_template", src)
        self.assertIn('t("GS_LOADER_LAUNCH_OPT"', src)

    def test_the_line_is_concatenated_into_the_rows_subtitle(self):
        """Referencing the template is not showing it.

        The first version of this file only asserted the field name and the
        i18n key appear somewhere in src/index.tsx -- so deleting the `+ optLine`
        that actually puts the text on the row survived the mutation run. What
        matters is the concatenation, inside the loop that builds the rows.
        """
        block = _loader_row_block()
        self.assertTrue(block, "the loader rows loop was not found")
        self.assertIn("+ optLine", block,
                      "the computed launch-options line never reaches `sub`")
        sub_start = block.find("sub:")
        self.assertGreater(sub_start, 0, "no sub: on the loader row")
        sub_text = block[sub_start:]
        self.assertIn("optLine", sub_text.split("onActivate")[0],
                      "optLine is computed but not part of the row subtitle")

    def test_the_type_declares_the_field(self):
        block = re.search(r"export interface LoaderOffer \{(.*?)\n\}", _read(TYPES), re.S)
        self.assertIsNotNone(block, "LoaderOffer interface not found")
        body = block.group(1)
        self.assertIn("launch_options_template?", body)
        self.assertIn("needs_proton?", body)

    def test_the_string_exists_in_both_languages(self):
        for lang in ("en", "zh-CN"):
            data = json.loads(_read(os.path.join(REPO, "src", "i18n", lang + ".json")))
            self.assertIn("GS_LOADER_LAUNCH_OPT", data, lang)
            self.assertIn("{line}", data["GS_LOADER_LAUNCH_OPT"], lang)

    def test_an_empty_template_renders_nothing(self):
        """A loader with no declared line must not produce a dangling label."""
        src = _read(INDEX)
        self.assertIn('const opt = (ld.launch_options_template || "").trim();', src)
        self.assertIn("const optLine = opt", src)


if __name__ == "__main__":
    unittest.main()
