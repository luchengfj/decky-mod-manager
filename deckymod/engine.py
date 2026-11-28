"""Transaction engine — orchestrates import/install/enable/disable/uninstall/rollback.

Every mutating operation follows the same shape (§3.6 / §4 / §5.2):
  dry-run preflight (no writes) -> confirm (UI) -> PREPARED -> snapshot ->
  APPLYING -> staged writes -> recheck-before-commit -> atomic commit ->
  post-commit verify -> COMMITTED
  on any failure -> best-effort rollback -> ROLLED_BACK / ROLLBACK_FAILED

Hard rules:
  * refuse if game running (safety.refuse_if_game_running)
  * resolve paths on EVERY action, never cache (paths.resolve)
  * verify_on_open: compare stored state fingerprint to current -> E_STATE_EXTERNAL
  * staging/quarantine are SIBLINGS of Mods/, on the SAME filesystem (EXDEV)
  * capability gate checked on every op (registry.require)
  * no root / no read-only toggle / no network / no .exe execution
  * every failure is a stable E_* code via envelope, never a traceback
"""

from __future__ import annotations

import os
import shutil
import time
from typing import Optional

from . import archive, handover, paths, quarantine, state_mutator, upgrade
from .envelope import envelope, err, ok
from .errors import ModError
from .fsops import (
    atomic_replace_with_check,
    atomic_write_bytes,
    ensure_dir,
    map_oserror,
    preflight_root,
    same_filesystem,
    stat_v,
)
from .journal import Journal, new_txn_id
from .registry import Registry

GAME_ID = "rimworld"


def _log_path(jrn: Journal) -> str:
    return jrn.log_path


class Engine:
    """RimWorld's xml_list engine — the oldest of the three.

    Round 86: the three SUPPORTS_* flags below are the only honest way for
    ``main.py`` to ask "can this engine do X". It used to probe
    ``hasattr(engine, "_set_enabled_inner")``, which is true for EVERY engine,
    so the probe answered "yes" for engines that would answer with a TypeError.
    An engine that does not honour an argument must say so here, not raise three
    frames below the RPC boundary where the traceback is swallowed into
    E_UNKNOWN.
    """

    SUPPORTS_FOMOD = False
    SUPPORTS_MEMBER_ROOT = False
    SUPPORTS_ARCHIVE_MODS = False
    # Round 90: quarantine folders this engine keeps on purpose under a fixed
    # name. The audit classifies by "does the journal name this", so a folder
    # that is deliberately not a transaction used to be called an orphan -- and
    # orphans are exactly what reclaim() deletes. This engine has no such
    # folder; root_merge does (its backup tree).
    HELD_QUARANTINE_NAMES: tuple = ()

    def __init__(self, registry: Registry | None = None, journal: Journal | None = None, decky=None):
        self.registry = registry or Registry()
        self.decky = decky
        self.journal = journal or self._default_journal()
        self._last_state_fp: dict = {}  # verify_on_open cache (per session)

    def _default_journal(self) -> Journal:
        # Decky-managed dirs (review #4). Env vars are provided by the loader.
        data = os.environ.get("DECKYMOD_DATA") or os.environ.get("DECKY_PLUGIN_RUNTIME_DIR") or ""
        if data and not data.rstrip("/\\").endswith("data"):
            data = os.path.join(data, "data")
        log = os.environ.get("DECKY_PLUGIN_LOG_DIR") or (os.path.join(data, "logs") if data else "")
        if not data:
            # dev / self-test fallback: a writable local dir
            data = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".decky-data")
            log = os.path.join(data, "logs")
        return Journal(data, log, GAME_ID)

    # ------------------------------------------------------------------ helpers
    def _gate(self, capability: str):
        self.registry.assert_enabled_count()
        return self.registry.require(GAME_ID, capability)

    def _resolve(self) -> paths.ResolvedPaths:
        # ALWAYS re-resolve; preflight=True does statvfs/writable/symlink checks.
        # Round 43: the descriptor's ``paths`` block is honoured when present.
        # The RimWorld descriptor declares the same four names these lines used
        # to hard-code, so its resolution is byte-for-byte unchanged.
        p = self.registry.get_game(GAME_ID).get("paths")
        return paths.resolve(294100, preflight=True,
                              descriptor_paths=p if isinstance(p, dict) else None)

    def _check_not_running(self):
        """Best-effort: if a marker for a running RimWorld exists, refuse.

        ⚠️ V20: the real process-detection mechanism (e.g. checking the Steam
        app state / a PID file) must be confirmed on device. Here we use a
        conservative env/marker check and default to 'not running' so the
        self-tests work; the real implementation goes here.
        """
        marker = os.environ.get("DECKYMOD_GAME_RUNNING")
        if marker and marker.lower() in ("1", "true", "yes"):
            raise ModError("E_GAME_RUNNING", detail="DECKYMOD_GAME_RUNNING is set")

    def _check_no_pending(self):
        """Refuse a NEW transaction while an unfinished one is on the books.

        Round 51, same hole as the file_drop engine: ``journal.pending()`` was
        read by ``status()`` and ``recovery()`` but no write path acted on it, so
        a half-applied transaction (power loss, crash, or an exception between
        PREPARED and COMMITTED) could be walked over by the next install.

        ``E_RECOVERY_PENDING`` already existed with rollback=True and
        ``journal.py``'s docstring already promised it; nothing raised it. Using
        the existing code keeps ``error_codes()`` at 50.

        Deliberately NOT called from ``rollback()`` -- rollback IS the recovery.
        """
        try:
            pending = self.journal.pending()
        except Exception as exc:                     # noqa: BLE001 - never fail closed on a read
            self.journal.log("pending check could not read the journal: %s" % exc)
            return
        if not pending:
            return
        shown = ", ".join(pending[:3])
        if len(pending) > 3:
            shown += " (+%d more)" % (len(pending) - 3)
        raise ModError(
            "E_RECOVERY_PENDING",
            detail="%d unfinished transaction(s): %s -- use Recover / Rollback "
                   "before starting a new one" % (len(pending), shown))

    def _read_state(self, r: paths.ResolvedPaths):
        """Read + validate the state file; enforce verify_on_open drift check."""
        data, parsed, st = state_mutator.read_state_file(r.state_file)
        prev = self._last_state_fp.get(r.state_file)
        if prev and prev != parsed["fp"]:
            raise ModError("E_STATE_EXTERNAL", detail=f"state fp changed {prev} -> {parsed['fp']}")
        return data, parsed, st

    def _update_fp(self, r: paths.ResolvedPaths, data: bytes):
        self._last_state_fp[r.state_file] = state_mutator.fingerprint(data)

    def _existing_managed(self, package_id: str) -> Optional[dict]:
        return self.journal.installed().get(package_id)

    # ------------------------------------------------------------------ read ops
    def status(self) -> dict:
        """Non-mutating bootstrap: game resolution, enabled mods, pending recovery."""
        try:
            d = self._gate("local_import")
        except ModError as e:
            return err(e.code, detail=e.detail)
        try:
            r = self._resolve()
        except ModError as e:
            return err(e.code, detail=e.detail, data={"appid": 294100})
        state_info = {}
        if os.path.isfile(r.state_file):
            try:
                data, parsed, st = state_mutator.read_state_file(r.state_file)
                state_info = {"activeMods": parsed["activeMods"], "fp": parsed["fp"]}
                self._update_fp(r, data)
            except ModError as e:
                state_info = {"error": e.code, "detail": e.detail}
        else:
            # Surface a missing state file instead of an empty state object:
            # the UI must be able to show E_STATE_MISSING on bootstrap.
            state_info = {"error": "E_STATE_MISSING", "detail": r.state_file}
        pending = self.journal.pending()
        data = {
            "game": {"appid": 294100, "name": "RimWorld", "platform": "linux-native", "status": "enabled"},
            "paths": {
                "w1_state_file": r.state_file, "w2_mod_root": r.mod_root,
                "quarantine_root": r.quarantine_root, "staging": r.staging,
                "flatpak": r.flatpak, "fs_posix": r.fs_posix,
            },
            "state": state_info,
            "installed": list(self.journal.installed().values()),
            "pending_recovery": pending,
            "recovery_needed": bool(pending),
            "capabilities": d.get("capabilities", {}),
            "known_limitations": d.get("known_limitations", []),
            "known_limitation_keys": d.get("known_limitation_keys", []),
            "log_path": _log_path(self.journal),
        }
        return ok(data)

    def list_inbox(self) -> dict:
        """List local ZIPs in the fixed inbox (review #3: OSK path is optional UI)."""
        try:
            self._gate("local_import")
        except ModError as e:
            return err(e.code, detail=e.detail)
        inbox = os.environ.get("DECKYMOD_INBOX") or os.path.join(self.journal.decky_data, "inbox")
        if not os.path.isdir(inbox):
            return err("E_INBOX_MISSING", detail=inbox)
        try:
            names = sorted(n for n in os.listdir(inbox) if n.lower().endswith(".zip"))
        except OSError:
            return err("E_INBOX_UNREADABLE", detail=inbox)
        items = []
        for n in names:
            p = os.path.join(inbox, n)
            try:
                items.append({"name": n, "path": p, "size": os.path.getsize(p)})
            except OSError:
                items.append({"name": n, "path": p, "size": None})
        return ok({"inbox": inbox, "items": items, "log_path": _log_path(self.journal)})

    def inspect(self, zip_path: str) -> dict:
        """Dry-run inspection of ONE local ZIP (no writes)."""
        try:
            self._gate("local_import")
        except ModError as e:
            return err(e.code, detail=e.detail)
        # path safety: must be a local absolute path under the inbox or an
        # explicitly allowed OSK path (E_PATH_ESCAPE / E_PATH_INVALID)
        try:
            self._validate_import_path(zip_path)
        except ModError as e:
            return err(e.code, detail=e.detail)
        try:
            info = archive.inspect_mod(zip_path, self._limits())
        except ModError as e:
            return err(e.code, detail=e.detail)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        # conflict preflight (no writes)
        r = self._resolve()
        dup = self._existing_managed(info["packageId"])
        collision = os.path.exists(os.path.join(r.mod_root, info["packageId"]))
        info.pop("members", None)  # do not bloat the wire
        return ok({
            "mod": info,
            "conflict": {
                "duplicate": bool(dup), "file_collision": collision and not dup,
                "managed": dup,
            },
            "targets": {"w1_state_file": r.state_file, "w2_install_dir": os.path.join(r.mod_root, info["packageId"])},
            "confirm_text": f"Install to {os.path.join(r.mod_root, info['packageId'])}",
            "log_path": _log_path(self.journal),
        })

    def _limits(self) -> dict:
        d = self.registry.get_game(GAME_ID)
        return d.get("mod_package", {}).get("limits", {})

    def _quarantine_cfg(self) -> dict:
        """Descriptor quarantine settings plus the folders held on purpose."""
        cfg = dict(self.registry.get_game(self.game_id)
                   .get("mod_package", {}).get("quarantine") or {})
        cfg["held_names"] = list(self.HELD_QUARANTINE_NAMES)
        return cfg

    def _validate_import_path(self, p: str):
        if not isinstance(p, str) or not p:
            raise ModError("E_PATH_INVALID", detail="empty path")
        ap = os.path.abspath(p)
        inbox = os.path.abspath(os.environ.get("DECKYMOD_INBOX") or os.path.join(self.journal.decky_data, "inbox"))
        allowed = [inbox]
        extra = os.environ.get("DECKYMOD_EXTRA_IMPORT_ROOT")
        if extra:
            allowed.append(os.path.abspath(extra))
        # containment: p must be inside an allowed root
        if not any(ap == root or ap.startswith(root.rstrip(os.sep) + os.sep) for root in allowed):
            raise ModError("E_PATH_ESCAPE", detail=f"{ap} not inside {allowed}")
        if os.path.islink(ap):
            raise ModError("E_PATH_INVALID", detail="path is a symlink")
        if not os.path.isfile(ap):
            raise ModError("E_INBOX_UNREADABLE", detail=ap)

    # ------------------------------------------------------------------ install
    def install(self, zip_path: str, *, after_confirm: bool = False) -> dict:
        """Install a mod DIRECTORY into Mods/<packageId>/ (does NOT enable).

        Phase 1 (after_confirm=False) = dry-run + confirm payload (no writes).
        Phase 2 (after_confirm=True)  = execute the transaction.
        """
        try:
            return self._install_inner(zip_path, after_confirm)
        except ModError as e:
            return err(e.code, detail=e.detail, rollback_available=e.rollback_available)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror, rollback_available=True)
        except Exception as e:  # never leak a traceback
            self.journal.log(f"install unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _install_inner(self, zip_path: str, after_confirm: bool) -> dict:
        d = self._gate("local_import")
        self._check_not_running()
        self._check_no_pending()
        self._validate_import_path(zip_path)
        info = archive.inspect_mod(zip_path, self._limits())
        pid = info["packageId"]
        r = self._resolve()

        # conflict policy
        managed = self._existing_managed(pid)
        target = os.path.join(r.mod_root, pid)
        if managed and not after_confirm:
            raise ModError("E_DUPLICATE", detail=f"{pid} already managed", context={"packageId": pid})
        if os.path.exists(target) and not managed:
            raise ModError("E_FILE_COLLISION", detail=f"{target} exists and is not managed")

        # preflight BOTH write roots (§3.7 step 10)
        w1 = preflight_root(os.path.dirname(r.state_file), need_writable=True)
        w2 = preflight_root(r.game_root, need_writable=True)
        # cross-device guard: staging/quarantine must be on W2's FS
        if os.path.isdir(r.mod_root) and not same_filesystem(r.mod_root, r.staging):
            raise ModError("E_CROSS_DEVICE", detail="Mods/ and .decky-staging are on different filesystems")
        # Core invariant preflight (state file must exist & be valid)
        if os.path.isfile(r.state_file):
            data, parsed, st = state_mutator.read_state_file(r.state_file)
        else:
            raise ModError("E_STATE_MISSING", detail=r.state_file)

        plan = {
            "op": "install", "packageId": pid, "name": info["name"],
            "version": info["version"], "from": zip_path, "to": target,
            "w1": r.state_file, "free_w1": w1.get("free_bytes"), "free_w2": w2.get("free_bytes"),
            "fs_posix": r.fs_posix,
        }
        if not after_confirm:
            return ok({"phase": "confirm", "plan": plan,
                       "confirm_text": f"Install {info['name']} ({pid}) to {target}?\nState file: {r.state_file}",
                       "confirm_key": "CONFIRM_INSTALL_XML",
                       "confirm_vars": {"name": info["name"], "pid": pid,
                                        "target": target, "state": r.state_file},
                       "targets": {"w1_state_file": r.state_file, "w2_install_dir": target},
                       "log_path": _log_path(self.journal)})

        # ---- execute ----
        txn = new_txn_id()
        self.journal.begin(txn, "install", plan)
        self.journal.applying(txn)
        staged = os.path.join(r.staging, txn)
        try:
            # 1) stage directory on the SAME fs as W2, then rename into place
            ensure_dir(r.staging)
            stage_dest = os.path.join(staged, pid)
            archive.extract_to(info, zip_path, stage_dest)
            # 2) snapshot state file (for rollback bookkeeping)
            data, parsed, st = state_mutator.read_state_file(r.state_file)
            self.journal.write_snapshot(txn, "ModsConfig.xml.before", data)
            # 3) commit dir: same-fs rename. If a managed dir already exists
            # (replace path), move the OLD dir into quarantine first so the
            # operation stays reversible; never silently delete it.
            replaced_qdir = None
            if os.path.isdir(target):
                replaced_qdir = os.path.join(r.quarantine_root, txn, pid + ".replaced")
                ensure_dir(os.path.dirname(replaced_qdir))
                os.replace(target, replaced_qdir)
            # Round 52: os.replace() into a target whose PARENT does not exist
            # fails with ENOENT; a game that never had a mod installed has no
            # Mods/ folder. Same fix as the file_drop engine, same reason.
            ensure_dir(r.mod_root)
            os.replace(stage_dest, target)  # same filesystem -> no EXDEV
            # 4) record (no state-file change: install != enable)
            self.journal.record("MOD_INSTALLED", txn, packageId=pid, name=info["name"],
                                version=info["version"], dir=target, replaced_old=replaced_qdir, ts=time.time())
            # 5) post-commit verify
            if not os.path.isdir(target) or not os.path.isfile(os.path.join(target, "About", "About.xml")):
                raise ModError("E_VERIFY_FAILED", detail="installed dir missing About/About.xml")
            self.journal.committed(txn, {"packageId": pid, "dir": target})
            return ok({"packageId": pid, "dir": target, "enabled": False, "txn": txn,
                       "log_path": _log_path(self.journal)})
        except Exception as e:
            # best-effort rollback
            try:
                if os.path.isdir(target) and not managed:
                    shutil.rmtree(target, ignore_errors=True)
                self.journal.rolled_back(txn, {"reason": str(e)})
                return err(e.code if isinstance(e, ModError) else map_oserror(e).code if isinstance(e, OSError) else "E_OP_FAILED",
                           detail=str(e), rollback_available=False)
            except Exception as rb:
                self.journal.rollback_failed(txn, {"reason": str(rb)})
                return err("E_ROLLBACK_FAILED", detail=str(rb))
        finally:
            shutil.rmtree(staged, ignore_errors=True)

    # ------------------------------------------------------------------ enable/disable
    def set_enabled(self, package_id: str, enabled: bool, *, after_confirm: bool = False) -> dict:
        try:
            return self._set_enabled_inner(package_id, enabled, after_confirm)
        except ModError as e:
            return err(e.code, detail=e.detail, rollback_available=e.rollback_available)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        except Exception as e:
            self.journal.log(f"set_enabled unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _set_enabled_inner(self, package_id: str, enabled: bool, after_confirm: bool) -> dict:
        self._gate("enable_disable")
        self._check_not_running()
        self._check_no_pending()
        if not package_id or package_id == state_mutator.CORE_ID:
            raise ModError("E_ID_INVALID", detail="cannot toggle the Core entry")
        managed = self._existing_managed(package_id)
        if not managed:
            raise ModError("E_MOD_NOT_FOUND", detail=f"{package_id} is not installed/managed")
        r = self._resolve()
        data, parsed, st = self._read_state(r)  # verify_on_open drift check
        currently = package_id in parsed["activeMods"]
        if currently == enabled:
            return ok({"packageId": package_id, "enabled": enabled, "noop": True,
                       "log_path": _log_path(self.journal)})

        plan = {"op": "enable" if enabled else "disable", "packageId": package_id,
                "w1": r.state_file, "core_first": parsed["activeMods"][0]}
        if not after_confirm:
            return ok({"phase": "confirm", "plan": plan,
                       "confirm_text": f"{'Enable' if enabled else 'Disable'} {package_id} in ModsConfig.xml?",
                       "confirm_key": "CONFIRM_ENABLE" if enabled else "CONFIRM_DISABLE",
                       "confirm_vars": {"pid": package_id},
                       "targets": {"w1_state_file": r.state_file},
                       "log_path": _log_path(self.journal)})

        txn = new_txn_id()
        self.journal.begin(txn, plan["op"], plan)
        self.journal.applying(txn)
        try:
            # snapshot the WHOLE original file (rollback restores bytes verbatim)
            self.journal.write_snapshot(txn, "ModsConfig.xml.before", data)
            new_data = state_mutator.add_entry(data, package_id) if enabled else state_mutator.remove_entry(data, package_id)
            # recheck-before-commit: inode/mtime unchanged since dry-run read
            atomic_replace_with_check(r.state_file, new_data, expected_stat=st)
            # post-commit verify: re-read + confirm the intended membership
            verify_data, verify_parsed, _ = state_mutator.read_state_file(r.state_file)
            if (package_id in verify_parsed["activeMods"]) != enabled:
                raise ModError("E_VERIFY_FAILED", detail="post-commit state mismatch")
            self._update_fp(r, verify_data)
            self.journal.record("MOD_ENABLED" if enabled else "MOD_DISABLED", txn, packageId=package_id)
            self.journal.committed(txn, {"packageId": package_id, "enabled": enabled})
            return ok({"packageId": package_id, "enabled": enabled, "txn": txn,
                       "log_path": _log_path(self.journal)})
        except Exception as e:
            # restore from snapshot
            try:
                snap = self.journal.read_snapshot(txn, "ModsConfig.xml.before")
                atomic_write_bytes(r.state_file, snap)
                self._update_fp(r, snap)
                self.journal.rolled_back(txn, {"reason": str(e)})
                code = e.code if isinstance(e, ModError) else (map_oserror(e).code if isinstance(e, OSError) else "E_OP_FAILED")
                return err(code, detail=str(e))
            except Exception as rb:
                self.journal.rollback_failed(txn, {"reason": str(rb)})
                return err("E_ROLLBACK_FAILED", detail=str(rb))

    # ------------------------------------------------------------------ uninstall
    def uninstall(self, package_id: str, *, after_confirm: bool = False) -> dict:
        try:
            return self._uninstall_inner(package_id, after_confirm)
        except ModError as e:
            return err(e.code, detail=e.detail)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        except Exception as e:
            self.journal.log(f"uninstall unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _uninstall_inner(self, package_id: str, after_confirm: bool) -> dict:
        self._gate("uninstall_quarantine")
        self._check_not_running()
        self._check_no_pending()
        managed = self._existing_managed(package_id)
        if not managed:
            raise ModError("E_MOD_NOT_FOUND", detail=f"{package_id} is not installed/managed")
        r = self._resolve()
        # if enabled, disable first (part of this transaction)
        data, parsed, st = self._read_state(r)
        was_enabled = package_id in parsed["activeMods"]
        src = managed.get("dir") or os.path.join(r.mod_root, package_id)
        txn = new_txn_id()
        qdir = os.path.join(r.quarantine_root, txn, package_id)
        plan = {"op": "uninstall", "packageId": package_id, "from": src, "quarantine": qdir,
                "was_enabled": was_enabled, "w1": r.state_file}
        if not after_confirm:
            # quarantine space preflight (same fs as W2 required)
            if os.path.isdir(src) and not same_filesystem(src, r.quarantine_root):
                raise ModError("E_CROSS_DEVICE", detail="mod dir and quarantine are on different filesystems")
            return ok({"phase": "confirm", "plan": plan,
                       "confirm_text": f"Uninstall {package_id}? The folder is moved to quarantine (not deleted).",
                       "confirm_key": "CONFIRM_UNINSTALL",
                       "confirm_vars": {"pid": package_id},
                       "targets": {"w1_state_file": r.state_file, "w2_quarantine": qdir},
                       "log_path": _log_path(self.journal)})

        self.journal.begin(txn, "uninstall", plan)
        self.journal.applying(txn)
        try:
            try:
                sz = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(src) for f in fs)
                stv = os.statvfs(r.quarantine_root)
                if sz > stv.f_bavail * stv.f_frsize:
                    raise ModError("E_QUARANTINE_FULL", detail=f"need {sz} bytes")
            except (OSError, AttributeError):
                pass
            self.journal.write_snapshot(txn, "ModsConfig.xml.before", data)
            # 1) disable in state file if needed (atomic, with recheck)
            if was_enabled:
                new_data = state_mutator.remove_entry(data, package_id)
                atomic_replace_with_check(r.state_file, new_data, expected_stat=st)
                data = new_data
            # 2) move dir into quarantine (SAME fs) — never delete
            ensure_dir(os.path.dirname(qdir))
            if os.path.isdir(src):
                os.replace(src, qdir)
            # 3) record
            self.journal.record("MOD_UNINSTALLED", txn, packageId=package_id, from_path=src,
                                quarantine=qdir, txn_quarantine=txn, enabled=False)
            self.journal.committed(txn, {"packageId": package_id, "quarantine": qdir})
            self._update_fp(r, state_mutator.read_state_file(r.state_file)[0])
            return ok({"packageId": package_id, "quarantine": qdir, "txn": txn,
                       "rollback_hint": "Use rollback to restore this mod",
                       "log_path": _log_path(self.journal)})
        except Exception as e:
            try:
                # restore dir + state
                if os.path.isdir(qdir) and not os.path.isdir(src):
                    os.replace(qdir, src)
                snap = self.journal.read_snapshot(txn, "ModsConfig.xml.before")
                atomic_write_bytes(r.state_file, snap)
                self._update_fp(r, snap)
                self.journal.rolled_back(txn, {"reason": str(e)})
                code = e.code if isinstance(e, ModError) else (map_oserror(e).code if isinstance(e, OSError) else "E_OP_FAILED")
                return err(code, detail=str(e))
            except Exception as rb:
                self.journal.rollback_failed(txn, {"reason": str(rb)})
                return err("E_ROLLBACK_FAILED", detail=str(rb))

    # ------------------------------------------------------------------ rollback
    def rollback(self, txn: str) -> dict:
        """Restore the LAST committed op for txn (mainly uninstall) or recover
        a PREPARED/APPLYING txn. Mirrors uninstall/enable in reverse.
        """
        try:
            return self._rollback_inner(txn)
        except ModError as e:
            return err(e.code, detail=e.detail)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        except Exception as e:
            self.journal.log(f"rollback unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _rollback_inner(self, txn: str) -> dict:
        self._gate("rollback")
        self._check_not_running()
        events = self.journal.events(txn)
        if not events:
            raise ModError("E_UNKNOWN", detail=f"unknown txn {txn}")
        state = self.journal.state(txn)
        r = self._resolve()

        # find the uninstall event (the one with a quarantine path)
        uninst = next((e for e in events if e.get("event") == "MOD_UNINSTALLED"), None)
        if uninst and state in ("COMMITTED", "APPLYING", "PREPARED"):
            pid = uninst["packageId"]
            qdir = uninst["quarantine"]
            src = uninst["from_path"]
            # restore state file from the snapshot taken before uninstall
            try:
                snap = self.journal.read_snapshot(txn, "ModsConfig.xml.before")
            except ModError:
                snap = None
            # Round 65: mirrors smapi.py. This guard used to skip the move
            # silently and then rewrite ModsConfig.xml from the snapshot, which
            # is worse here than in the Stardew path: the game would be told to
            # load a mod whose folder is not on disk.
            if not os.path.isdir(qdir):
                raise ModError("E_MOD_NOT_FOUND",
                               detail=("the copy of %s saved for this transaction is gone "
                                       "(%s); nothing can be restored" % (pid, qdir)))
            if os.path.islink(src):
                raise ModError("E_PATH_INVALID",
                               detail=("refusing to restore %s over a symbolic link at %s"
                                       % (pid, src)))
            if os.path.exists(src):
                raise ModError("E_FILE_COLLISION",
                               detail=("%s already exists again; move it away before "
                                       "undoing this uninstall" % src))
            os.replace(qdir, src)  # same fs
            # Round 65: the transaction folder we just emptied is litter, and round
            # 54 taught us that litter in the quarantine gets counted, shown and
            # eventually offered for deletion. `os.rmdir` refuses a non-empty
            # directory, which is exactly the guard we want here.
            try:
                os.rmdir(os.path.dirname(qdir))
            except OSError:
                pass
            if snap is not None:
                atomic_write_bytes(r.state_file, snap)
                self._update_fp(r, snap)
            self.journal.record("MOD_ROLLBACK_RESTORED", txn, packageId=pid,
                                mod={"name": pid, "dir": src}, enabled=False)
            self.journal.committed(txn, {"rollback_of": "uninstall", "packageId": pid})
            return ok({"restored": pid, "dir": src, "txn": txn,
                       "log_path": _log_path(self.journal)})

        # Round 55: a handover transaction moved entries to the quarantine; the
        # confirm dialog promised Rollback would put them back, so it must.
        # Round 81: an engine can hand over more than one folder (root_merge has
        # no single Mods/), and each records its own event. Restoring only the
        # first would put one folder back and silently abandon the others, so
        # every event is replayed and the answer reports all of them.
        hands = [e for e in events if e.get("event") == "MODS_HANDOVER"]
        if hands and state in ("COMMITTED", "APPLYING", "PREPARED"):
            moved_all = []
            failed_all = {}
            multi = len(hands) > 1
            for hand in hands:
                got = handover.restore(hand.get("quarantine") or "",
                                       hand.get("from_path") or "",
                                       hand.get("moved") or [])
                moved_all.extend(got["moved"])
                for name, why in (got["failed"] or {}).items():
                    # One folder keeps the historical bare name; several folders
                    # need the path, because the same name can fail in two of
                    # them and one answer would hide the other.
                    key = "%s: %s" % (hand.get("from_path") or "", name) if multi else name
                    failed_all[key] = why
            self.journal.record("MOD_ROLLBACK_RESTORED", txn,
                                mod={"name": "handover",
                                     "dir": hands[0].get("from_path")},
                                moved=moved_all, failed=sorted(failed_all))
            self.journal.committed(txn, {"rollback_of": "handover"})
            return ok({"restored": "handover", "moved": moved_all,
                       "failed": failed_all, "txn": txn,
                       "log_path": _log_path(self.journal)})

        # Round 56: an upgrade moved the displaced version into the quarantine and
        # recorded where in `replaced_old`; nothing read it, so rollback answered
        # "nothing to roll back", the new version stayed on disk, and the old one
        # became an orphan that reclaim_quarantine is allowed to delete.
        inst = next((e for e in events
                     if e.get("event") == "MOD_INSTALLED" and e.get("replaced_old")), None)
        if inst and state in ("COMMITTED", "APPLYING", "PREPARED"):
            got = upgrade.undo_install(inst.get("replaced_old"), inst.get("dir"))
            if not got.get("ok"):
                raise ModError(got.get("code") or "E_OP_FAILED",
                               detail=got.get("detail") or "could not restore the previous copy")
            self.journal.record("MOD_ROLLBACK_RESTORED", txn,
                                packageId=inst.get("packageId"),
                                mod={"name": inst.get("packageId"), "dir": inst.get("dir")},
                                restored_from=inst.get("replaced_old"),
                                removed_new=bool(got.get("removed_new")))
            self.journal.committed(txn, {"rollback_of": "upgrade",
                                         "packageId": inst.get("packageId")})
            return ok({"restored": inst.get("packageId"), "dir": inst.get("dir"),
                       "restored_from": inst.get("replaced_old"),
                       "removed_new": bool(got.get("removed_new")), "txn": txn,
                       "log_path": _log_path(self.journal)})

        # generic: restore the pre-op state snapshot for enable/disable
        st = self.journal.state(txn)
        if st in ("PREPARED", "APPLYING"):
            try:
                snap = self.journal.read_snapshot(txn, "ModsConfig.xml.before")
                atomic_write_bytes(r.state_file, snap)
                self._update_fp(r, snap)
                self.journal.rolled_back(txn, {"recovered": True})
                return ok({"recovered": True, "txn": txn, "log_path": _log_path(self.journal)})
            except Exception as rb:
                self.journal.rollback_failed(txn, {"reason": str(rb)})
                return err("E_ROLLBACK_FAILED", detail=str(rb))
        raise ModError("E_UNKNOWN", detail=f"nothing to roll back for txn {txn} (state={state})")

    # ------------------------------------------------------------------ reclaim (round 54)
    def reclaim_quarantine(self, txns, *, after_confirm: bool = False) -> dict:
        """Delete quarantine folders the journal can no longer restore.

        The plan is identical to the file_drop engine's, on purpose: the
        quarantine is a filesystem fact about this GAME_ROOT, not about how the
        game reads mods. What differs is only the write gate order, which is
        this engine's own.
        """
        try:
            return self._reclaim_inner(txns, after_confirm)
        except ModError as e:
            return err(e.code, detail=e.detail)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        except Exception as e:
            self.journal.log(f"reclaim unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _reclaim_inner(self, txns, after_confirm: bool) -> dict:
        self._gate("uninstall_quarantine")
        self._check_not_running()
        self._check_no_pending()
        r = self._resolve()
        cfg = self._quarantine_cfg()
        if cfg.get("allow_reclaim") is False:
            raise ModError("E_CAPABILITY_DISABLED",
                           detail="reclaim is disabled in the descriptor")
        if isinstance(txns, str):
            txns = [txns]
        wanted = [str(t) for t in (txns or []) if str(t)]
        if not wanted:
            raise ModError("E_PATH_INVALID", detail="no transaction ids were given")
        limit = int(cfg.get("max_reclaim") or quarantine.MAX_DIRS)
        if len(wanted) > limit:
            raise ModError("E_PATH_INVALID",
                           detail=f"at most {limit} folders per call; %d were given"
                                  % len(wanted))
        survey = quarantine.survey(r.quarantine_root, self.journal,
                                   self._quarantine_cfg())
        out = quarantine.reclaim(r.quarantine_root, wanted, survey,
                                 after_confirm=after_confirm)
        if out.get("phase") == "confirm":
            # Same payload as the file_drop engine: runTwoPhase() reads
            # phase=="confirm" and needs a confirm_text to show.
            n = len(out.get("accepted") or [])
            out.update({
                "phase": "confirm",
                "plan": {"op": "reclaim",
                         "txns": list(out.get("accepted") or []),
                         "bytes": out.get("bytes"),
                         "files": out.get("files"),
                         "refused": dict(out.get("refused") or {})},
                "confirm_text": "Delete %d quarantine folder(s) permanently? "
                                "Rollback cannot bring them back." % n,
                "confirm_key": "CONFIRM_RECLAIM",
                "confirm_vars": {"n": str(n),
                                 "kb": str(int((out.get("bytes") or 0) / 1024))},
                "targets": {"w1_state_file": r.state_file,
                            "w2_quarantine": r.quarantine_root},
            })
        if out.get("phase") == "removed" and out.get("removed"):
            self.journal.record("QUARANTINE_RECLAIMED", new_txn_id(),
                                removed=out.get("removed"),
                                failed=sorted((out.get("failed") or {}).keys()),
                                bytes=out.get("bytes"))
        out["log_path"] = _log_path(self.journal)
        return ok(out)

    # ------------------------------------------------------------------ handover (round 55)
    def handover_mods(self, *, after_confirm: bool = False) -> dict:
        """Take ownership of ``Mods/`` away from another mod manager.

        Mirrors ``FileDropEngine.handover_mods``. It deliberately does not call
        ``_check_write_allowed``: that gate refuses exactly when this operation
        is needed. See ``deckymod/handover.py`` for what it will and will not
        move.
        """
        try:
            return self._handover_inner(after_confirm)
        except ModError as e:
            return err(e.code, detail=e.detail)
        except OSError as e:
            return err(map_oserror(e).code, detail=e.strerror)
        except Exception as e:
            self.journal.log(f"handover unexpected: {type(e).__name__}: {e}")
            return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")

    def _handover_inner(self, after_confirm: bool) -> dict:
        self._check_not_running()
        self._check_no_pending()
        r = self._resolve()
        d = self.registry.get_game(self.game_id)
        cfg = (d.get("loader_detection") or {}).get("handover") or {}
        if cfg.get("enabled") is False:
            raise ModError("E_CAPABILITY_DISABLED",
                           detail="handing the mod folder over is disabled in the descriptor")
        markers = (d.get("loader_detection") or {}).get("external_manager_markers") or None

        survey = handover.survey(r.game_root, r.mod_root, markers)
        txn = new_txn_id()
        planned = handover.plan(survey, os.path.join(r.quarantine_root, txn))
        if not planned.get("ok"):
            return err(planned.get("code") or "E_CAPABILITY_DISABLED",
                       detail=planned.get("detail") or "",
                       data={"blocking": planned.get("blocking") or [],
                             "explain": planned.get("explain") or "",
                             "movable": planned.get("movable") or []})

        if after_confirm:
            # Same reason as the file_drop engine: rollback needs a state.
            self.journal.begin(txn, "handover",
                               {"quarantine": os.path.join(r.quarantine_root, txn),
                                "count": len(planned.get("movable") or [])})
            self.journal.applying(txn)

        out = handover.execute(planned, after_confirm=after_confirm,
                               quarantine_root=r.quarantine_root, txn=txn)
        if out.get("phase") == "confirm":
            n = int(out.get("count") or 0)
            out.update({
                "plan": {"op": "handover", "txn": txn,
                         "moved": [row.get("name") for row in planned.get("movable") or []],
                         "quarantine": out.get("quarantine")},
                "confirm_text": "Move %d deployment entr(y/ies) out of Mods/ into "
                                "the quarantine? This plugin will then own the "
                                "folder; Rollback puts them back." % n,
                "confirm_key": "CONFIRM_HANDOVER",
                "confirm_vars": {"n": str(n), "what": planned.get("describe")
                                 or handover.describe(planned)},
                "targets": {"w1_state_file": r.state_file,
                            "w2_quarantine": r.quarantine_root},
            })
            out["log_path"] = _log_path(self.journal)
            return ok(out)

        moved = out.get("moved") or []
        if moved:
            self.journal.record("MODS_HANDOVER", txn,
                                moved=moved,
                                failed=sorted((out.get("failed") or {}).keys()),
                                quarantine=out.get("quarantine"),
                                from_path=r.mod_root)
            self.journal.committed(txn, {"handover": True, "moved": len(moved)})
        else:
            self.journal.rolled_back(txn, {"handover": True, "moved": 0})
        out["txn"] = txn
        out["log_path"] = _log_path(self.journal)
        return ok(out)

    # ------------------------------------------------------------------ history / refresh
    def history(self, limit: int = 50) -> dict:
        try:
            return ok({"items": self.journal.history(limit), "log_path": _log_path(self.journal)})
        except Exception as e:
            return err("E_UNKNOWN", detail=str(e))

    def refresh(self) -> dict:
        """Re-resolve + verify_on_open drift check; clear fp cache."""
        self._last_state_fp.clear()
        return self.status()

    def recovery(self) -> dict:
        try:
            return ok({"pending": self.journal.pending(), "log_path": _log_path(self.journal)})
        except Exception as e:
            return err("E_UNKNOWN", detail=str(e))
