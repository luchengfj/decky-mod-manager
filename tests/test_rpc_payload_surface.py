"""Every engine payload's fields must be readable from the type its RPC declares.

Round 92 fixed this for one shape (`ModListEntry`) and Round 93 for one payload
(`status()`). This module generalises both: it walks every public RPC in
`main.py`, follows the call into the engine (including the thin-wrapper hop from
`install` to `_install_inner`), collects every key the engine puts in `ok({...})`,
and compares that set with the TypeScript type `src/api.ts` gives the same RPC.

The three defects it was written for, all found by `.decky-probe/r94_surface_audit.py`:

  * `install_loader` answers with `files`/`installed`/`replaced`, and the panel's
    loader toast reads `dd.files` -- `OpResultData` never declared it.
  * `handover_mods` and `reclaim_quarantine` had `callableHandles` entries typed
    `Envelope<HandoverData>`/`Envelope<ReclaimData>`, i.e. the success shape
    only, while the wrappers the panel calls return `OpEnvelope` (confirm union).
    `HandoverData` was missing all six confirm-phase fields.
  * `rollback` reports `restored_from`/`removed_new` that nothing declared.

This one is a little different from Rounds 92/93 in a way worth naming: a union
type hides the problem. When an RPC declares `ConfirmData | OpResultData`, a
field missing from *both* is invisible to the scanner only if the scan is right;
a field present in *either* is legitimately "declared". So the check is on the
union, and the companion check is the reverse one -- a type that promises fields
no engine sends (`counts`/`path` in Round 93, `rollback`'s success paths here).
"""

import ast
import io
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

MAIN = os.path.join(REPO, "main.py")
API = os.path.join(REPO, "src", "api.ts")
TYPES = os.path.join(REPO, "src", "types.ts")

ENGINE_FILES = (
    ("deckymod/smapi.py", "FileDropEngine"),
    ("deckymod/root_merge.py", "RootMergeEngine"),
    ("deckymod/engine.py", "Engine"),
)

# RPCs whose payload is not produced by an engine `ok({...})` at all, with the
# reason. Naming them here is the point: "not audited" must be a decision, not
# an accident, and a new RPC that fits none of these must fail the count check
# in TestTheScanActuallyFindsSomething.
NOT_FROM_AN_ENGINE = {
    "archive_mods": "built by deckymod/file_drop.list_mod_roots",
    "download_url": "main.py adds the download kwargs around the engine op",
    "fetch_dependencies": "main.py aggregates one result per mod",
    "gh_download": "main.py adds the download kwargs around the engine op",
    "gh_releases": "built by deckymod/github_source",
    "gh_search": "built by deckymod/github_source",
    "open_browse_page": "opens a URL, no engine call",
    "open_loader_page": "opens a URL, no engine call",
    "open_mod_page": "opens a URL, no engine call",
    "open_search_page": "opens a URL, no engine call",
    "reclaim_quarantine": "main.py builds the confirm payload around quarantine.reclaim",
    "refresh": "returns status() unchanged",
}


# Fields that real code sends, from modules this scan deliberately does not
# follow. Each name below was verified by grepping its `"field":` literal to a
# producing module rather than assumed; the test that reads this set also
# asserts every entry is still declared somewhere, so an entry here cannot
# quietly become dead weight.
#
#   accepted / refused / removed / bytes  <- deckymod/quarantine.py answers reclaim
#   explain / blocking / movable          <- deckymod/handover.py explains a refusal
#   ignored / replaces / total_bytes      <- root_merge's plan, via ConfirmData
#   catalog                               <- main.py:135 `data["catalog"] = ...`,
#                                            bolted on by subscript rather than
#                                            inside the engine's ok({...}) -- the
#                                            same blind spot that made Round 93's
#                                            read-audit call it "read but never
#                                            written".
FROM_MAIN_OR_MODULES = {
    "accepted", "refused", "removed", "bytes",
    "explain", "blocking", "movable",
    "ignored", "replaces", "total_bytes",
    "catalog",
}


def _read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def _public_rpcs():
    """Every `async def name(self, ...)` directly on `class Plugin`."""
    tree = ast.parse(_read(MAIN))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "Plugin":
            for sub in node.body:
                if (isinstance(sub, ast.FunctionDef) and sub.name.startswith("_") is False
                        and not isinstance(sub, ast.AsyncFunctionDef) is False):
                    out.append(sub.name)
                elif isinstance(sub, ast.AsyncFunctionDef) and not sub.name.startswith("_"):
                    out.append(sub.name)
    return sorted(set(out))


def _class_methods(rel, cls):
    tree = ast.parse(_read(os.path.join(REPO, rel)))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            return {s.name: s for s in node.body if isinstance(s, ast.FunctionDef)}
    return {}


def _engine_call(fn):
    """The method name an RPC hands its work to, from `engine.X(...)` or
    `self._engine().X(...)`. Returns None when the body calls no engine."""
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute):
            continue
        target = func.value
        if isinstance(target, ast.Name) and target.id == "engine":
            return func.attr
        if (isinstance(target, ast.Call)
                and isinstance(target.func, ast.Attribute)
                and target.func.attr == "_engine"):
            return func.attr
    return None


def _forward_target(fn):
    """`return self._install_inner(...)` -> `_install_inner`.

    Every public op on FileDropEngine is a thin shell: it catches exceptions and
    returns `self._X(...)`, and the payload is built inside `_X`. Without this
    hop eleven RPCs look like they send nothing.
    """
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Call):
            f = node.value.func
            if (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                    and f.value.id == "self"):
                return f.attr
    return None


def _ok_keys(fn):
    """Every literal key in `ok({...})` anywhere inside `fn`.

    Includes dicts assigned to a name first and passed by name, because
    `_handover_inner` builds the confirm payload that way.

    Also includes keys bolted on afterwards (`result["fomod_warnings"] = ...`
    just before `return ok(result)`). Those were invisible to the first version
    of this scan -- the same blind spot that made Round 93's read-audit report a
    live field as never written, so it is checked for here rather than trusted
    not to exist.
    """
    named = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    named[tgt.id] = node.value
    keys = set()
    handed_to_ok = set()
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "ok"):
            continue
        for arg in node.args:
            if isinstance(arg, ast.Dict):
                for k in arg.keys:
                    if isinstance(k, ast.Constant) and isinstance(k.value, str):
                        keys.add(k.value)
            elif isinstance(arg, ast.Name):
                handed_to_ok.add(arg.id)
                payload = named.get(arg.id)
                if payload is not None:
                    for k in payload.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            keys.add(k.value)
    for node in ast.walk(fn):
        if not isinstance(node, ast.Assign):
            continue
        for tgt in node.targets:
            if (isinstance(tgt, ast.Subscript) and isinstance(tgt.value, ast.Name)
                    and tgt.value.id in handed_to_ok
                    and isinstance(tgt.slice, ast.Constant)
                    and isinstance(tgt.slice.value, str)):
                keys.add(tgt.slice.value)
    return keys


def _engine_payload(rel, cls, method):
    """Keys sent by `method`, following one `self._X(...)` hop if needed."""
    methods = _class_methods(rel, cls)
    fn = methods.get(method)
    if fn is None:
        return set(), None
    keys = _ok_keys(fn)
    used = "%s.%s" % (cls, method)
    hop = _forward_target(fn)
    if not keys and hop and hop in methods:
        keys = _ok_keys(methods[hop])
        used += " / %s.%s" % (cls, hop)
    return keys, used


def _payload_type(rpc):
    """The type `src/api.ts` declares for this RPC, from `callable<Args, Ret>`.

    `callable<[string[], boolean], ...>` carries a `]` inside the args tuple, so
    a non-greedy `\\[(.*?)\\]` stops at the wrong bracket and the return type
    comes back empty. Scan by bracket depth instead.
    """
    src = _read(API)
    m = re.search(r'^\s{2}%s:\s*callable<' % re.escape(rpc), src, re.M)
    if m is None:
        # Round 96: not every RPC has a `callableHandles` entry. The wrappers the
        # panel actually calls are `invoke<T>("name", ...)`, and three of the
        # eleven main-assembled ones exist ONLY in that form -- reading just the
        # callable table silently reported them as having no payload type, which
        # is how "declared ConfirmData | OpResultData" went unchecked.
        # `[^\n]+?` matters: `invoke` itself is declared as
        # `export async function invoke<T>(method: string, ...)`, and a lazy
        # `(.+?)` with DOTALL would happily start there and swallow the whole
        # file up to the first wrapper that mentions this rpc name.
        mm = re.search(r'invoke<([^\n]+?)>\(\s*"%s"' % re.escape(rpc), src)
        if mm is None:
            return None
        return mm.group(1).strip()
    i = m.end() - 1
    depth = 0
    while i < len(src):
        if src[i] == "<":
            depth += 1
        elif src[i] == ">":
            depth -= 1
            if depth == 0:
                break
        i += 1
    inner = src[m.end():i]
    # `[args], Ret` -- split on the first top-level comma after the arg tuple.
    depth = 0
    for idx, ch in enumerate(inner):
        if ch in "[(":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "," and depth == 0:
            ret = inner[idx + 1:].strip()
            break
    else:
        return None
    mm = re.search(r"Envelope<(.+)>$", ret)
    return (mm.group(1).strip() if mm else ret)


def _resolve_aliases(expr, src=None, depth=0):
    """`OpEnvelope` is `Envelope<ConfirmData | OpResultData>`, not an interface.

    Without expanding it, `_declared("OpEnvelope")` finds nothing and every
    field of every op RPC reports as missing -- which is exactly the wrong
    failure mode for a check whose job is to be trusted.
    """
    if depth > 4:
        return expr
    src = src if src is not None else _read(TYPES)
    out = []
    for part in [x.strip() for x in expr.split("|")]:
        m = re.search(r"export type %s = Envelope<(.+?)>;" % re.escape(part), src)
        if m is None:
            out.append(part)
        else:
            out.append(_resolve_aliases(m.group(1), src, depth + 1))
    return " | ".join(out)


def _interface_body(text, name):
    r"""The `{...}` body of `export interface name`, brace-matched.

    A regex like `\{(.*?)\n\}` only finds bodies written across several lines.
    `BrowsePageData`, `SearchPageData` and `OpenModPageData` are one-liners, and
    for those the regex matched nothing -- so `_declared` returned an empty set
    and every field of that payload would have reported as missing. Nothing
    caught it because those RPCs have no engine call and the check skips them;
    Round 96's eleven are exactly the ones that do not. Same family as Round 93's
    "largest sibling dict" and Round 94's unexpanded union alias: a scanner with
    a shape assumption reports a confident wrong answer.
    """
    m = re.search(r"export interface %s\b[^{]*\{" % re.escape(name), text)
    if m is None:
        return None
    i = m.end()
    depth = 1
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return text[m.end():i - 1]


def _strip_comments(text):
    r"""Drop `/* ... */` and `// ...` so prose is never read as code.

    Without this, field extraction reads the prose. `OpResultData` explains
    itself with sentences like "Round 94: `install_loader` reports ..." and a
    naive `(\w+)\s*:` turns "94:" into a field named `94`.
    """
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _top_level_fields(body):
    """Field names declared at the OUTER level of an interface body.

    Depth-tracked rather than indentation-matched, because this codebase writes
    both shapes: `OpResultData` spreads over eighty lines, `BrowsePageData` fits
    on one. Indentation matching silently returns nothing for the one-liners --
    which is how `_declared` used to hand back an empty set for three payload
    types and nobody noticed, since those RPCs were skipped anyway.
    """
    body = _strip_comments(body)
    names = set()
    depth = 0
    chunk = []
    for ch in body:
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if depth == 0 and ch in ";,":
            m = re.match(r"\s*(\w+)\??\s*:", "".join(chunk))
            if m:
                names.add(m.group(1))
            chunk = []
        elif depth == 0:
            chunk.append(ch)
        else:
            chunk.append(" ")
    m = re.match(r"\s*(\w+)\??\s*:", "".join(chunk))
    if m:
        names.add(m.group(1))
    return names


def _declared(iface_expr, deep=False, _seen=None):
    """Field names of one interface, or the union of several separated by `|`.

    `deep=True` also follows nested interface references, which is what the
    "written but not declared" direction needs: `archive_mods` puts `manifest`
    and `version` inside `ArchiveModRoot`, and that is a real declaration for
    the same JSON.

    `deep=False` (the default) is what the REVERSE direction needs, and the two
    must not be confused. Following nesting there would credit `ConfirmData`
    with every field of `plan` and of `ModMeta` behind `mod`, so a type that
    stopped sending a field could hide behind a nested declaration of the same
    name. Shallow is the honest question there: what does THIS document say.
    """
    src = _read(TYPES)
    seen = _seen if _seen is not None else set()
    names = set()
    for iface in [x.strip() for x in _resolve_aliases(iface_expr, src).split("|")]:
        if not iface or iface in seen:
            continue
        seen.add(iface)
        if iface.startswith("{"):
            # Round 96: three wrappers declare their payload inline, e.g.
            # `invoke<{ removed: string }>("delete_zip_source", ...)`. There is no
            # interface to look up, but the declaration is every bit as real --
            # and `delete_zip_source` is one of the eleven main-assembled RPCs,
            # so this path is what lets that group be checked at all.
            names |= _top_level_fields(iface[1:-1] if iface.endswith("}") else iface[1:])
            continue
        body = _interface_body(src, iface)
        if body is None:
            continue
        names |= _top_level_fields(body)
        if not deep:
            continue
        for ref in set(re.findall(r":\s*(\w+)(?:\[\])?", body)):
            if re.search(r"export interface %s\b" % re.escape(ref), src):
                names |= _declared(ref, deep=True, _seen=seen)
    return names




def _unwrap(api, expr):
    """`Envelope<X>` / `Promise<Envelope<X>>` -> `X`.

    The two places disagree about spelling, not about meaning: wrappers return
    `invoke<T>` (invoke itself wraps in Envelope) while the callable table names
    the envelope explicitly. Comparing the raw text would report every RPC.
    """
    text = expr.strip()
    changed = True
    while changed:
        changed = False
        for prefix in ("Promise<", "Envelope<"):
            if text.startswith(prefix) and text.endswith(">"):
                text = text[len(prefix):-1].strip()
                changed = True
    return text


def _invoke_type(api, rpc):
    """The `invoke<T>` form of one wrapper, which may not exist."""
    m = re.search(r'invoke<([^\n]+?)>\(\s*"%s"' % re.escape(rpc), api)
    return m.group(1).strip() if m else None


def _handle_type(api, rpc):
    """The `callableHandles` form of one wrapper, which may not exist.

    `callable<[string, boolean, (Record<string, string[]> | null), (string | null)],
    OpEnvelope>` has `>` inside its own argument list, so the split has to be
    done by depth rather than by the first `>` or the first comma.
    """
    m = re.search(r'^\s{2}%s:\s*callable<' % re.escape(rpc), api, re.M)
    if m is None:
        return None
    depth = 0
    for i in range(m.end() - 1, len(api)):
        ch = api[i]
        if ch in "<([":
            depth += 1
        elif ch in ">)]":
            depth -= 1
            if depth == 0:
                inner = api[m.end():i]
                break
    else:
        return None
    depth = 0
    for j, ch in enumerate(inner):
        if ch in "<([":
            depth += 1
        elif ch in ">)]":
            depth -= 1
        elif ch == "," and depth == 0:
            return inner[j + 1:].strip()
    return None


# ---------------------------------------------------------------------------
# Round 96: the eleven envelopes main.py assembles itself.
#
# They were skipped by everything above because their payload does not come from
# `engine.X()` -- it comes from a module function, from an `ok({...})` written
# inline in `main.py`, or from both in different branches. Three of them declared
# `ConfirmData | OpResultData` and answered with neither.
# ---------------------------------------------------------------------------

# Each RPC, and the module function(s) whose `ok({...})` also reach its payload.
# An empty list means "main.py's own ok() calls are the whole story".
MAIN_ASSEMBLED = {
    "archive_mods": [("deckymod/file_drop.py", "list_mod_roots")],
    "download_url": [("deckymod/auto_import.py", "download_and_import")],
    "fetch_dependencies": [("deckymod/deps.py", "run")],
    "gh_download": [("deckymod/auto_import.py", "download_and_import")],
    "gh_releases": [("deckymod/github_source.py", "list_releases")],
    "gh_search": [("deckymod/github_source.py", "search_repos")],
    "open_browse_page": [],
    "open_mod_page": [],
    "open_search_page": [],
    "reclaim_quarantine": [("deckymod/quarantine.py", "reclaim")],
    "refresh": [],
}


def _fn_src(rel, name):
    """The source of one module-level function, or of a method on any class."""
    src = _read(os.path.join(REPO, rel))
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return src, node
    return src, None


def _payload_keys(fn):
    """Keys a function puts in an `ok(...)`/`_ok(...)` payload.

    Three shapes, all present in this codebase:
      * `ok({"a": 1, ...})`     -- a dict literal argument;
      * `ok(**base)` / `_ok(phase=..., deps=...)`  -- a named dict, or keywords;
      * `out["k"] = v` after the call -- a subscript append.

    Round 93 learned the third one the hard way: `main.py:135` bolts `catalog`
    onto the status payload with `data["catalog"] = ...`, and a scanner that only
    looked at dict literals called it "read but never written".
    """
    if fn is None:
        return set()
    named = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    named[t.id] = {k.value for k in node.value.keys
                                   if isinstance(k, ast.Constant)}
    out = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if (isinstance(t, ast.Subscript)
                        and isinstance(t.slice, ast.Constant)
                        and isinstance(t.slice.value, str)):
                    out.add(t.slice.value)
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        if name not in ("ok", "_ok"):
            continue
        if node.args:
            a = node.args[0]
            if isinstance(a, ast.Dict):
                out |= {k.value for k in a.keys if isinstance(k, ast.Constant)}
            elif isinstance(a, ast.Name) and a.id in named:
                out |= named[a.id]
        for kw in node.keywords:
            if kw.arg:
                out.add(kw.arg)
            elif isinstance(kw.value, ast.Name) and kw.value.id in named:
                out |= named[kw.value.id]
    return out


class TestTheScanActuallyFindsSomething(unittest.TestCase):
    """A scan that finds nothing passes every assertion below it."""

    def test_the_public_rpc_list_is_the_real_one(self):
        rpcs = _public_rpcs()
        self.assertEqual(30, len(rpcs), rpcs)

    def test_every_engine_still_yields_payloads(self):
        found = 0
        for rel, cls in ENGINE_FILES:
            for method in _class_methods(rel, cls):
                if _ok_keys(_class_methods(rel, cls)[method]):
                    found += 1
        self.assertGreaterEqual(found, 8, "engine payload scan found almost nothing")

    def test_the_union_split_reaches_both_halves(self):
        self.assertIn("confirm_text", _declared("ConfirmData | OpResultData"))
        self.assertIn("packageId", _declared("ConfirmData | OpResultData"))


class TestEveryFieldAnEngineSendsIsReadable(unittest.TestCase):
    def test_no_payload_field_is_missing_from_its_declared_type(self):
        problems = []
        audited = 0
        for rpc in _public_rpcs():
            if rpc in NOT_FROM_AN_ENGINE:
                continue
            fn = None
            for node in ast.walk(ast.parse(_read(MAIN))):
                if isinstance(node, ast.ClassDef) and node.name == "Plugin":
                    fn = {s.name: s for s in node.body
                          if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))}.get(rpc)
            if fn is None:
                continue
            callee = _engine_call(fn)
            if callee is None:
                continue
            declared_type = _payload_type(rpc)
            if declared_type is None:
                continue
            sent = set()
            for rel, cls in ENGINE_FILES:
                keys, _ = _engine_payload(rel, cls, callee)
                sent |= keys
            if not sent:
                continue
            audited += 1
            missing = sorted(sent - _declared(declared_type))
            if missing:
                problems.append((rpc, declared_type, missing))
        self.assertGreaterEqual(audited, 9, "too few RPCs were actually audited")
        self.assertEqual([], problems)


class TestTheSpecificFieldsThisRoundAdded(unittest.TestCase):
    """Pinned by name, because a generic set comparison would also pass if the
    field vanished from the engine side and the type side together."""

    def test_install_loader_reports_files(self):
        keys, used = _engine_payload("deckymod/root_merge.py", "RootMergeEngine",
                                     "install_loader")
        self.assertIn("files", keys, used)

    def test_the_panel_reads_the_loader_file_count(self):
        self.assertIn("dd.files", _read(os.path.join(REPO, "src", "index.tsx")))

    def test_op_result_declares_files(self):
        self.assertIn("files", _declared("OpResultData"))

    def test_op_result_declares_what_rollback_names(self):
        for field in ("restored_from", "removed_new"):
            self.assertIn(field, _declared("OpResultData"))

    def test_confirm_declares_what_the_plan_reports(self):
        for field in ("files", "total_bytes", "replaces"):
            self.assertIn(field, _declared("ConfirmData"))

    def test_the_handover_handle_matches_the_wrapper_it_documents(self):
        """`callableHandles` used to say `Envelope<HandoverData>` while the
        wrapper the panel calls returns the confirm union. Two statements about
        one RPC, only one of them true."""
        src = _read(API)
        self.assertIn(
            'handover_mods: callable<[boolean], OpEnvelope>("handover_mods")', src)
        self.assertIn(
            'reclaim_quarantine: callable<[string[], boolean], '
            'OpEnvelope>("reclaim_quarantine")', src)

    def test_the_success_only_interfaces_are_gone(self):
        """HandoverData/ReclaimData described half of what each RPC answers; the
        union already covers both halves, so keeping them would be a second
        source of truth that drifts."""
        src = _read(TYPES) + _read(API)
        for gone in ("HandoverData", "ReclaimData"):
            self.assertNotIn(gone, src)


class TestNoTypePromisesWhatNoEngineSends(unittest.TestCase):
    """The reverse direction, and the reason it has to be per-interface.

    `OpResultData` is both the success half of `OpEnvelope` and the whole
    declared type of `rollback`, so comparing it against `rollback`'s payload
    alone makes every field the other four op RPCs send look orphaned. The unit
    that has to be internally consistent is the *interface*, aggregated over
    every RPC that declares it in any branch.

    What is never legitimate is a field on an interface that NO RPC using it
    ever sends. That is the Round 93 shape (`counts`/`path` on `LoaderLogData`)
    and the shape this class exists to catch.
    """

    def _sent_per_interface(self):
        """interface name -> every key any RPC declaring it sends."""
        out = {}
        plugin = None
        for node in ast.walk(ast.parse(_read(MAIN))):
            if isinstance(node, ast.ClassDef) and node.name == "Plugin":
                plugin = {s.name: s for s in node.body
                          if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for rpc in _public_rpcs():
            if rpc in NOT_FROM_AN_ENGINE:
                continue
            declared_type = _payload_type(rpc)
            fn = (plugin or {}).get(rpc)
            if declared_type is None or fn is None:
                continue
            callee = _engine_call(fn)
            if callee is None:
                continue
            sent = set()
            for rel, cls in ENGINE_FILES:
                keys, _ = _engine_payload(rel, cls, callee)
                sent |= keys
            if not sent:
                continue
            for iface in [x.strip() for x in
                          _resolve_aliases(declared_type).split("|")]:
                out.setdefault(iface, set()).update(sent)
        return out

    def test_no_declared_field_is_orphaned(self):
        orphaned = {}
        for iface, sent in self._sent_per_interface().items():
            extra = _declared(iface) - sent - FROM_MAIN_OR_MODULES
            if extra:
                orphaned[iface] = sorted(extra)
        self.assertEqual({}, orphaned)

    def test_the_allow_list_names_real_fields(self):
        """An allow-list that has drifted into naming nothing is a comment."""
        declared_somewhere = set()
        for iface in self._sent_per_interface():
            declared_somewhere |= _declared(iface)
        for rpc in _public_rpcs():
            declared_type = _payload_type(rpc)
            if declared_type:
                declared_somewhere |= _declared(declared_type)
        stale = sorted(FROM_MAIN_OR_MODULES - declared_somewhere)
        self.assertEqual([], stale)


class TestTheElevenMainAssembledEnvelopes(unittest.TestCase):
    """The RPCs whose payload does not pass through `engine.X()`.

    Round 94 skipped them by design and named them in NOT_FROM_AN_ENGINE. That
    was honest, but "named" is not "checked": three of them declared
    `ConfirmData | OpResultData` and answered with neither shape, and two of the
    three had no call site at all, so no runtime path would ever have said so.
    """

    def test_every_one_of_them_resolves_to_a_payload_type(self):
        """A scan that cannot name the type asserts nothing below it."""
        unresolved = [rpc for rpc in sorted(MAIN_ASSEMBLED)
                      if not _payload_type(rpc)]
        self.assertEqual([], unresolved)

    def test_every_field_they_send_is_declared(self):
        gaps = {}
        for rpc in sorted(MAIN_ASSEMBLED):
            _, fn = _fn_src("main.py", rpc)
            keys = _payload_keys(fn)
            for rel, fname in MAIN_ASSEMBLED[rpc]:
                _, mf = _fn_src(rel, fname)
                keys |= _payload_keys(mf)
            if not keys:
                continue
            missing = keys - _declared(_payload_type(rpc), deep=True)
            if missing:
                gaps[rpc] = sorted(missing)
        self.assertEqual({}, gaps)

    def test_the_two_download_flows_and_the_dependency_flow_have_their_own_types(self):
        """The three that were wrong, named explicitly.

        A generic rule can be satisfied by widening it; these three are the
        reason the rule exists, so they get their own assertions.
        """
        for rpc in ("gh_download", "download_url"):
            self.assertIn("DownloadFlowData", _payload_type(rpc), rpc)
        self.assertIn("DepResultData", _payload_type("fetch_dependencies"))
        # And the importers must agree with the wrappers, or the cast at the
        # wrapper is the only thing holding the two statements together.
        api = _read(API)
        for rpc in ("gh_download", "download_url", "fetch_dependencies"):
            line = re.search(r'callable<\[[^\]]*\], ([^>]+)>\("%s"\)' % rpc, api)
            if line is not None:
                self.assertIn("Envelope<", line.group(1),
                              "callableHandles %s lost its Envelope wrapper" % rpc)

    def test_the_dependency_count_never_collides_with_the_install_id(self):
        """`installed` is a COUNT in deps and a package id in OpResultData.

        Two different facts under one name. Keeping them in separate interfaces
        is what makes both truthful; merging them would make one of the two a
        lie, and tsc cannot object once the wrapper casts.
        """
        types = _read(TYPES)
        dep = _interface_body(types, "DepResultData") or ""
        op = _interface_body(types, "OpResultData") or ""
        self.assertIn("installed?: number", _strip_comments(dep))
        self.assertIn("installed?: string", _strip_comments(op))


class TestTheRulerItself(unittest.TestCase):
    """Mutations that survived the first version of this round.

    Each one below was caught only after the assertion it now guards was added.
    A scanner that stops reading something is indistinguishable from a codebase
    that stopped sending it, and the only way to tell them apart is to ask the
    scanner a question whose answer is known.
    """

    def test_each_rpc_declares_the_same_type_in_both_places(self):
        """`invoke<T>("x")` and `callableHandles.x` are two statements of one fact.

        Round 96's survivors were pairs of edits that changed only the `invoke`
        side: the reader preferred the callable table, so the two could disagree
        forever. They are both read now, and they must match.
        """
        api = _read(API)
        disagreements = []
        for rpc in sorted(_public_rpcs()):
            invoke_type = _invoke_type(api, rpc)
            handle_type = _handle_type(api, rpc)
            if invoke_type is None or handle_type is None:
                continue
            a = _resolve_aliases(_unwrap(api, invoke_type), _read(TYPES))
            b = _resolve_aliases(_unwrap(api, handle_type), _read(TYPES))
            if set(x.strip() for x in a.split("|")) != set(x.strip() for x in b.split("|")):
                disagreements.append((rpc, a, b))
        self.assertEqual([], disagreements)

    def test_the_scan_reads_subscript_appends(self):
        """`data["catalog"] = ...` is how main.py bolts a field on.

        Round 93 learned this against `catalog`; the scanner learned it too, but
        nothing in THIS module asked, so deleting the capability left it green.
        """
        fn = ast.parse(
            "def f():\n"
            "    data = {'a': 1}\n"
            "    data['catalog'] = build()\n"
            "    return ok(data)\n"
        ).body[0]
        self.assertIn("catalog", _payload_keys(fn))

    def test_the_table_names_all_eleven(self):
        """Dropping a row would silently narrow the ruler by one RPC.

        The list is written down twice on purpose: here it is the count and the
        names, so a deletion has to be a deliberate edit in two places.
        """
        self.assertEqual(11, len(MAIN_ASSEMBLED), sorted(MAIN_ASSEMBLED))
        for rpc in ("archive_mods", "download_url", "fetch_dependencies",
                    "gh_download", "gh_releases", "gh_search",
                    "open_browse_page", "open_mod_page", "open_search_page",
                    "reclaim_quarantine", "refresh"):
            self.assertIn(rpc, MAIN_ASSEMBLED)


if __name__ == "__main__":
    unittest.main()
