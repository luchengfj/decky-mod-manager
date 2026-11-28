"""Round 90: the two root_merge defects the audit found, pinned.

Both were "declared capability, honoured by the panel, then broken in the
engine":

* ``capabilities.rollback`` is TRUE for every root_merge game and the history
  panel puts "A = restore" on every row, but every branch of the inherited
  ``rollback()`` read a journal field this engine never writes. Undoing an
  uninstall raised ``KeyError: 'quarantine'``; undoing an install said "nothing
  to roll back".
* ``quarantine.survey()`` classified folders by "does the journal name this
  transaction". ``backup/`` is a fixed name, not a transaction, so it was an
  orphan -- and orphans are what ``reclaim()`` deletes. The probe that found it
  ended with the user's only copy of the original bytes removed.

The tests below reach the product the way the panel does: through ``status()``
for the audit, and through ``rollback()``/``reclaim_quarantine()`` for actions.
"""
import json
import os
import sys
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_handover_multiroot import MultiRootTree   # noqa: E402

from deckymod import quarantine as Q                # noqa: E402
from deckymod.root_merge import BACKUP_DIR, RootMergeEngine  # noqa: E402

_PREV_GAME_ID = None


def setUpModule():
    global _PREV_GAME_ID
    # test_mvp.py pins DECKYMOD_GAME_ID=rimworld at import time, and
    # Registry.enabled_games() honours a pin over every other descriptor.
    _PREV_GAME_ID = os.environ.pop("DECKYMOD_GAME_ID", None)


def tearDownModule():
    if _PREV_GAME_ID is not None:
        os.environ["DECKYMOD_GAME_ID"] = _PREV_GAME_ID


def _mod_zip(path, name, members):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mods/%s/info.json" % name,
                    json.dumps({"name": "probe.%s" % name.lower(), "version": "1.0.0"}))
        for rel, data in members.items():
            zf.writestr(rel, data)
    return path


class _Base(unittest.TestCase):
    def setUp(self):
        self.t = MultiRootTree()
        self.t.env()
        self.addCleanup(self.t.cleanup)
        self.eng = self.t.engine()
        self.r = self.eng._resolve()

    # -- helpers ---------------------------------------------------------
    def install(self, name, members=None, **kw):
        path = os.path.join(self.t.inbox, "%s.zip" % name)
        _mod_zip(path, name, members or {"mods/%s/data.bin" % name: b"DATA"})
        res = self.eng.install(path, after_confirm=True, **kw)
        self.assertTrue(res.get("ok"), res)
        return res["data"]

    def quar(self):
        st = self.eng.status()
        return ((st.get("data") or {}).get("state") or {}).get("quarantine") or {}

    def state_of(self, name):
        for e in self.quar().get("entries") or []:
            if e.get("txn") == name:
                return e.get("state")
        return None


class TestRollbackUndoesAnUninstall(_Base):
    def test_the_files_come_back_where_they_were(self):
        data = self.install("Alpha")
        live = os.path.join(self.r.game_root, "mods", "Alpha", "data.bin")
        self.assertTrue(os.path.isfile(live))

        un = self.eng.uninstall("probe.alpha", after_confirm=True)
        self.assertTrue(un.get("ok"), un)
        self.assertFalse(os.path.isfile(live))
        txn = un["data"]["txn"]

        back = self.eng.rollback(txn)
        self.assertTrue(back.get("ok"), back)
        self.assertTrue(os.path.isfile(live))
        with open(live, "rb") as f:
            self.assertEqual(f.read(), b"DATA")

    def test_the_package_is_managed_again_afterwards(self):
        self.install("Beta")
        txn = self.eng.uninstall("probe.beta", after_confirm=True)["data"]["txn"]
        self.assertNotIn("probe.beta", self.eng.journal.installed())
        self.eng.rollback(txn)
        self.assertIn("probe.beta", self.eng.journal.installed())

    def test_the_restored_row_keeps_the_name_and_version_it_had(self):
        """A rollback must not replace what it knows with placeholders.

        Round 91: the uninstall record never carried ``version``, so the undo
        path read None and put the mod back as version "unknown". The package
        reappeared -- which is why the older tests passed -- but the row had lost
        the one fact the user reads it for.
        """
        self.install("Epsilon")
        before = self.eng.journal.installed()["probe.epsilon"]
        txn = self.eng.uninstall("probe.epsilon", after_confirm=True)["data"]["txn"]
        self.eng.rollback(txn)
        after = self.eng.journal.installed()["probe.epsilon"]
        self.assertEqual(after.get("version"), before.get("version"))
        self.assertEqual(after.get("version"), "1.0.0")
        self.assertEqual(after.get("name"), before.get("name"))

    def test_the_parking_folder_does_not_outlive_the_rollback(self):
        self.install("Gamma")
        txn = self.eng.uninstall("probe.gamma", after_confirm=True)["data"]["txn"]
        self.assertTrue(os.path.isdir(os.path.join(self.r.quarantine_root, txn)))
        self.eng.rollback(txn)
        self.assertFalse(os.path.isdir(os.path.join(self.r.quarantine_root, txn)),
                         "the emptied parking tree stayed behind as reclaim litter")

    def test_a_second_rollback_is_refused_in_words(self):
        self.install("Delta")
        txn = self.eng.uninstall("probe.delta", after_confirm=True)["data"]["txn"]
        self.assertTrue(self.eng.rollback(txn).get("ok"))
        again = self.eng.rollback(txn)
        self.assertFalse(again.get("ok"))
        self.assertIn("already rolled back", str(again.get("detail") or ""))

    def test_a_collision_is_refused_rather_than_overwritten(self):
        self.install("Epsilon")
        un = self.eng.uninstall("probe.epsilon", after_confirm=True)
        txn = un["data"]["txn"]
        # Something else takes the path in the meantime.
        live = os.path.join(self.r.game_root, "mods", "Epsilon", "data.bin")
        os.makedirs(os.path.dirname(live), exist_ok=True)
        with open(live, "wb") as f:
            f.write(b"NOT-OURS")
        back = self.eng.rollback(txn)
        self.assertFalse(back.get("ok"), back)
        self.assertEqual(back.get("code"), "E_FILE_COLLISION")
        with open(live, "rb") as f:
            self.assertEqual(f.read(), b"NOT-OURS")

    def test_an_uninstall_from_before_this_round_says_so(self):
        """A legacy record has no parked rows: the files really are gone."""
        self.install("Zeta")
        live = os.path.join(self.r.game_root, "mods", "Zeta", "data.bin")
        os.remove(live)
        self.eng.journal.record("PREPARED", "20260101T000000-deadbeef",
                                op="root_merge_uninstall",
                                plan={"packageId": "probe.zeta"})
        self.eng.journal.record("MOD_UNINSTALLED", "20260101T000000-deadbeef",
                                packageId="probe.zeta", dir="probe.zeta",
                                files=2, restored=0)
        self.eng.journal.committed("20260101T000000-deadbeef",
                                   {"packageId": "probe.zeta", "removed": 2})
        res = self.eng.rollback("20260101T000000-deadbeef")
        self.assertFalse(res.get("ok"))
        self.assertIn("cannot be undone", str(res.get("detail") or ""))
        self.assertIn("parked", str(res.get("detail") or ""))


class TestRollbackUndoesAnInstall(_Base):
    def test_the_placed_files_are_taken_away(self):
        self.install("Iota")
        live = os.path.join(self.r.game_root, "mods", "Iota", "data.bin")
        self.assertTrue(os.path.isfile(live))
        undo = self.eng.rollback(self._txn_of("probe.iota"))
        self.assertTrue(undo.get("ok"), undo)
        self.assertFalse(os.path.exists(live))

    def test_the_package_leaves_the_managed_table(self):
        self.install("Kappa")
        self.assertIn("probe.kappa", self.eng.journal.installed())
        self.eng.rollback(self._txn_of("probe.kappa"))
        self.assertNotIn("probe.kappa", self.eng.journal.installed(),
                         "the panel would list a mod that is no longer on disk")

    def test_a_displaced_file_comes_back(self):
        target = os.path.join(self.r.game_root, "mods", "Lambda", "keep.cfg")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(b"USER-ORIGINAL")
        self.install("Lambda", {"mods/Lambda/keep.cfg": b"MOD-VERSION"})
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"MOD-VERSION")
        self.eng.rollback(self._txn_of("probe.lambda"))
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"USER-ORIGINAL")

    def _txn_of(self, pid):
        row = self.eng.journal.installed()[pid]
        return row["txn"]


class TestTheBackupFolderIsNeverOfferedForReclaim(_Base):
    """The data-loss defect. These assertions are the reason it cannot come back."""

    def _install_replacing_a_file(self):
        target = os.path.join(self.r.game_root, "mods", "Mu", "data.bin")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(b"ORIGINAL-PRECIOUS-BYTES")
        self.install("Mu", {"mods/Mu/data.bin": b"NEW"})
        self.assertTrue(os.path.isdir(os.path.join(self.r.quarantine_root, BACKUP_DIR)))
        return target

    def test_status_reports_it_held_not_orphan(self):
        self._install_replacing_a_file()
        self.assertEqual(self.state_of(BACKUP_DIR), Q.HELD)
        self.assertEqual(self.quar().get("orphans"), 0)
        self.assertEqual(self.quar().get("held"), 1)

    def test_the_panel_is_offered_nothing(self):
        self._install_replacing_a_file()
        # The exact filter src/index.tsx uses for the Reclaim button.
        offered = [e["txn"] for e in (self.quar().get("entries") or [])
                   if e.get("state") == "orphan" and (e.get("bytes") or 0) > 0]
        self.assertEqual(offered, [])

    def test_reclaim_refuses_it_even_when_asked_directly(self):
        self._install_replacing_a_file()
        res = self.eng.reclaim_quarantine([BACKUP_DIR], after_confirm=True)
        self.assertTrue(res.get("ok"), res)
        self.assertEqual((res.get("data") or {}).get("removed"), [])
        self.assertIn(BACKUP_DIR, (res.get("data") or {}).get("refused") or {})

    def test_the_original_bytes_survive_the_attempt(self):
        self._install_replacing_a_file()
        self.eng.reclaim_quarantine([BACKUP_DIR], after_confirm=True)
        keep = os.path.join(self.r.quarantine_root, BACKUP_DIR, "mods", "Mu", "data.bin")
        self.assertTrue(os.path.isfile(keep), "the only copy of the original was deleted")
        with open(keep, "rb") as f:
            self.assertEqual(f.read(), b"ORIGINAL-PRECIOUS-BYTES")

    def test_uninstalling_still_restores_from_it(self):
        """Held means "not reclaimable", not "ignored"."""
        target = self._install_replacing_a_file()
        self.eng.uninstall("probe.mu", after_confirm=True)
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"ORIGINAL-PRECIOUS-BYTES")

    def test_held_wins_even_if_a_journal_somehow_names_it(self):
        """The priority rule, stated directly.

        In practice the journal never names ``backup`` -- that is what made it
        look like an orphan. But "held" must be decided BEFORE the journal
        lookup, because the journal is the thing that cannot describe a
        fixed-name folder. If a record ever did claim that name, believing the
        journal would hand the user's backup to reclaim again.
        """
        import shutil
        from deckymod.journal import Journal
        from deckymod.quarantine import HELD, survey

        base = os.path.join(REPO, ".decky-test-tmp", "r90h-" + os.urandom(4).hex())
        os.makedirs(base)
        self.addCleanup(shutil.rmtree, base, True)
        jr = Journal(base, os.path.join(base, "logs"), "probe")
        jr.record("MOD_UNINSTALLED", BACKUP_DIR, packageId="probe.mu",
                  files=1, restored=0)
        self.assertIn(BACKUP_DIR, jr.read_all()[0]["txn"])

        root = os.path.join(base, "q")
        os.makedirs(os.path.join(root, BACKUP_DIR))
        got = survey(root, jr, {"held_names": [BACKUP_DIR]})
        states = {e["txn"]: e["state"] for e in got["entries"]}
        self.assertEqual(states, {BACKUP_DIR: HELD})


class TestFileDropIsUnaffected(unittest.TestCase):
    def test_its_held_list_is_empty(self):
        # file_drop really is one folder per transaction, so nothing it finds in
        # its quarantine is held on purpose -- the orphan bucket must keep working
        # there or this fix would have silenced a real signal.
        from deckymod.smapi import FileDropEngine
        self.assertEqual(tuple(FileDropEngine.HELD_QUARANTINE_NAMES), ())

    def test_root_merge_declares_exactly_the_backup_folder(self):
        self.assertEqual(tuple(RootMergeEngine.HELD_QUARANTINE_NAMES), (BACKUP_DIR,))

    def test_a_plain_orphan_is_still_an_orphan(self):
        """file_drop's own survey keeps its orphan bucket, names and all.

        This is the assertion that keeps the fix narrow: "held" is a list the
        engine hands over, not a rule inside survey(). A folder file_drop
        genuinely abandoned must still be reported as an orphan, or the fix
        would have silenced the signal reclaim exists for.
        """
        import shutil
        from deckymod.journal import Journal
        from deckymod.quarantine import ORPHAN, survey

        # tempfile.mkdtemp() cannot create the journal dir under the Windows
        # sandbox (PermissionError WinError 5), so the scratch tree lives
        # inside the repo the way the other suites do.
        base = os.path.join(REPO, ".decky-test-tmp",
                            "r90q-" + os.urandom(4).hex())
        os.makedirs(base)
        self.addCleanup(shutil.rmtree, base, True)
        jr = Journal(base, os.path.join(base, "logs"), "probe")
        root = os.path.join(base, "q")
        os.makedirs(os.path.join(root, "20260101T000000-feedface"))
        got = survey(root, jr, {"held_names": list(())})
        states = {e["txn"]: e["state"] for e in got["entries"]}
        self.assertEqual(states, {"20260101T000000-feedface": ORPHAN})


class TestTheEngineStillAnswersTheOldQuestions(unittest.TestCase):
    """The override must not have quietly dropped the base guarantees."""

    def test_rollback_is_gated_on_the_capability(self):
        import inspect
        src = inspect.getsource(RootMergeEngine._rollback_inner)
        self.assertIn('self._gate("rollback")', src)

    def test_a_handover_transaction_is_delegated_not_reimplemented(self):
        import inspect
        src = inspect.getsource(RootMergeEngine._rollback_inner)
        self.assertIn("MODS_HANDOVER", src)
        self.assertIn("super()._rollback_inner(txn)", src)

    def test_it_still_refuses_while_the_game_runs(self):
        import inspect
        src = inspect.getsource(RootMergeEngine._rollback_inner)
        self.assertIn("self._check_not_running()", src)


if __name__ == "__main__":
    unittest.main()
