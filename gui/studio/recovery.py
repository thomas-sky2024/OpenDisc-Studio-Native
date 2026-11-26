# Modified 2026-11-25 for local Milestone 1B (GPL-3.0).
"""Studio recovery UI, separate from regular Save and the Prepare queue."""
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, QTimer
from PySide6.QtWidgets import QInputDialog, QMessageBox

from core.recovery import RecoverySession, read_record, scan_recoveries
from gui.app_language import SETTINGS_ORG, SETTINGS_APP


class RecoveryMixin:
    def init_recovery(self):
        self._recovery_dir = Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)) / "OpenBDAuth" / "recovery-m1b"
        self._recovery_session = None
        self._recovery_source = None
        self._restored_recovery = False
        self._recovery_timer = QTimer(self)
        self._recovery_timer.timeout.connect(self.autosave_tick)
        self.act_recovery.setEnabled(self._persist_layout)
        self.act_autosave.setEnabled(self._persist_layout)
        if not self._persist_layout:
            return
        settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
        try:
            interval = int(settings.value("recovery/interval_seconds", 60))
            if not 0 <= interval <= 3600:
                raise ValueError()
        except (ValueError, TypeError):
            interval = 60
        self.apply_autosave_interval(interval)
        QTimer.singleShot(0, lambda: self.offer_recovery(startup=True))

    def apply_autosave_interval(self, interval):
        self._autosave_interval = interval
        if interval:
            self._recovery_timer.start(interval * 1000)
        else:
            self._recovery_timer.stop()

    def configure_autosave(self):
        interval, ok = QInputDialog.getInt(self, self.t("recovery_settings"), self.t("recovery_interval"),
                                           self._autosave_interval, 0, 3600, 1)
        if ok:
            QSettings(SETTINGS_ORG, SETTINGS_APP).setValue("recovery/interval_seconds", interval)
            self.apply_autosave_interval(interval)

    def autosave_tick(self):
        if not self._persist_layout:
            return
        if self.controller.undo_stack.isClean():
            # Undo back to the saved state invalidates a previous dirty snapshot.
            self.finish_recovery()
            return
        try:
            if self._recovery_session is None:
                self._recovery_session = RecoverySession(self._recovery_dir)
            self._recovery_session.save(self.controller.project, self.current_file or self._recovery_source)
            self._status(self.t("recovery_saved"))
        except (OSError, ValueError, TypeError) as exc:
            self._status(self.t("recovery_error", err=exc))

    def finish_recovery(self):
        session, self._recovery_session = self._recovery_session, None
        self._recovery_source = None
        self._restored_recovery = False
        if session is not None:
            try:
                session.finish()
            except OSError as exc:
                self._status(self.t("recovery_error", err=exc))

    def offer_recovery(self, startup=False):
        if not self._persist_layout:
            return
        records, unreadable = scan_recoveries(self._recovery_dir)
        if unreadable:
            QMessageBox.warning(self, self.t("recovery_open"), self.t("recovery_unreadable", n=len(unreadable),
                                                                                  path=self._recovery_dir))
        if not records:
            if not startup and not unreadable:
                QMessageBox.information(self, self.t("recovery_open"), self.t("recovery_empty"))
            return
        labels = [f"{record.project.settings.project_name} | {record.source or self.t('studio_untitled')} | "
                  f"{record.saved_at} | {record.path.stem[:8]}" for record in records]
        label, ok = QInputDialog.getItem(self, self.t("recovery_open"), self.t("recovery_choose"), labels, 0, False)
        if not ok:
            return  # Do not remove snapshots on dismissal.
        record = records[labels.index(label)]
        session = RecoverySession(self._recovery_dir, record.path)
        try:
            if not session.acquire():
                raise OSError(self.t("recovery_busy"))
            record = read_record(record.path)  # Re-read while exclusively locked.
            if not self._confirm_discard():
                return
            self.set_project(record.project)  # No current_file: Save must go through Save As.
            self._recovery_session = session
            self._recovery_source = record.source
            self._restored_recovery = True
            self.controller.undo_stack.resetClean()
            self._update_title()
            self._status(self.t("recovery_restored"))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            QMessageBox.warning(self, self.t("recovery_open"), self.t("recovery_error", err=exc))
        finally:
            if self._recovery_session is not session:
                session.release()
