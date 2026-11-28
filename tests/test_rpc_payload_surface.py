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
        return None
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


def _declared(iface_expr):
    """Field names of one interface, or the union of several separated by `|`."""
    src = _read(TYPES)
    names = set()
    for iface in [x.strip() for x in _resolve_aliases(iface_expr, src).split("|")]:
        m = re.search(r"export interface %s \{(.*?)\n\}" % re.escape(iface), src, re.S)
        if m is None:
            continue
        names |= set(re.findall(r"^\s{2}(\w+)\??:", m.group(1), re.M))
    return names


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


if __name__ == "__main__":
    unittest.main()
