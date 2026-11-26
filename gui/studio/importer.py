# gui/studio/importer.py
"""
Import von Dateien in Film-Knoten: Video (inkl. Analyse & Kompatibilitätsprüfung),
MVC, Tonspuren (unverändert), Untertitel und Kapitel (EDL).
"""

import os
from typing import Callable, List, Optional

from PySide6.QtCore import QObject, Signal, QPointF

from core.translations import tr
from core.disc_edit import TRACK_AUDIO, TRACK_SUBTITLE
from core.media_import import (
    classify_file, guess_language,
    KIND_VIDEO, KIND_MVC, KIND_AUDIO, KIND_SUBTITLE, KIND_CHAPTERS,
)
from gui.node_editor.controller import GraphController


class FilmImporter(QObject):
    media_report = Signal(object)
    status = Signal(str)
    busy_changed = Signal(bool)
    compliance_warnings = Signal(str)  # film_id, dessen Video Warnungen hat
    needs_prepare = Signal(object, list)  # (Film-ID oder None, Dateien) – erst vorbereiten (v1.23)

    def __init__(self, controller: GraphController, default_lang: Callable[[], str], parent=None):
        super().__init__(parent)
        self.controller = controller
        self._default_lang = default_lang
        from core.professional_media import inspect_file
        self.inspect_media = inspect_file
        self.probe = self._probe_video  # in Tests ersetzbar
        self.check_pair = self._check_pair  # in Tests ersetzbar (v1.21: 3D-Paar in eigenem Prozess prüfen)

    # --- Einstieg --------------------------------------------------------------
    def import_files(self, film_id: Optional[str], paths: List[str], pos: Optional[QPointF] = None) -> Optional[str]:
        """
        Importiert Dateien in den Film film_id. Ohne Film wird ein neuer Film angelegt,
        sofern ein Video dabei ist. Gibt die ID des betroffenen Films zurück.
        """
        classified = [(p, None if os.path.splitext(p)[1].lower() == ".mp4" else classify_file(p)) for p in paths]
        existing = self.controller.project.film(film_id)
        mvc_hint = any(k == KIND_MVC for _, k in classified) or bool(existing and existing.video_mvc)
        # Check before creating a film node. Unsupported containers are inspected, not encoded.
        known = []
        for path, kind in classified:
            if kind == KIND_CHAPTERS:
                known.append((path, kind))
            elif self.check_input(path, kind, mvc_hint=mvc_hint):
                if kind is not None:
                    known.append((path, kind))

        if film_id is None or self.controller.project.film(film_id) is None:
            video = next((p for p, k in known if k == KIND_VIDEO), None)
            if video is None:
                self.status.emit(tr("imp_need_video"))
                return None
            name = os.path.splitext(os.path.basename(video))[0]
            x, y = (pos.x(), pos.y()) if pos is not None else self.free_position()
            film_id = self.controller.add_film(name, (x, y))

        # MVC vor dem Video: Die Videoanalyse braucht den 3D-Hinweis (rohe 3D-Streams melden oft
        # fälschlich 25 fps). Video vor den Kapiteln, weil der EDL-Import die Bildrate braucht.
        order = {KIND_MVC: 0, KIND_VIDEO: 1, KIND_AUDIO: 2, KIND_SUBTITLE: 3, KIND_CHAPTERS: 4}
        for path, kind in sorted(known, key=lambda pk: order[pk[1]]):
            if kind == KIND_VIDEO:
                self.set_video(film_id, path, checked=True)
            elif kind == KIND_MVC:
                self.set_mvc(film_id, path, checked=True)
            elif kind == KIND_AUDIO:
                self.add_audio(film_id, path, checked=True)
            elif kind == KIND_SUBTITLE:
                self.add_subtitle(film_id, path, checked=True)
            elif kind == KIND_CHAPTERS:
                self.import_chapters(film_id, path)

        return film_id

    # --- Einzelne Dateiarten ------------------------------------------------------
    def check_input(self, path, kind, *, mvc_hint=False):
        profile = self.controller.project.authoring_profile
        parent = self.parent()
        # Only the visible desktop flow needs a progress dialog. Programmatic callers
        # retain the original synchronous contract; the worker never mutates the graph.
        if parent is not None and hasattr(parent, 'isVisible') and parent.isVisible():
            from gui.studio.inspect_worker import InspectDialog
            dialog = InspectDialog(path, profile, kind, parent, inspect_fn=self.inspect_media, mvc_hint=mvc_hint)
            report = dialog.inspect()
            error = dialog.error
            dialog.deleteLater()
            if report is None:
                self.status.emit('Media inspection failed: ' + (error or 'no result'))
                return False
        else:
            report = self.inspect_media(path, profile, kind, mvc_hint=mvc_hint)
        # Show actionable mismatches; routine metadata-only notices can be reviewed via Inspect Media.
        actionable = report.blocked or any(n.status == 'UNVERIFIED' and n.field not in
            {'Bitstream', 'Audio stream', 'Subtitle', 'MVC dependent view', 'Data file'} for n in report.notices)
        if actionable:
            self.media_report.emit(report)
        else:
            self.status.emit('Media inspected: ' + os.path.basename(path) + ' (metadata only)')
        return not report.blocked

    def set_video(self, film_id: str, path: str, checked=False):
        film = self.controller.project.film(film_id)
        if film is None:
            return
        if not checked and not self.check_input(path, KIND_VIDEO, mvc_hint=bool(film.video_mvc)):
            return
        details = self.probe(path, bool(film.video_mvc))
        warnings = details.get("warnings", []) if details else []
        warnings = warnings + self._stereo_warnings(details, path, film.video_mvc)
        self.controller.set_film_fields(
            film_id, "Video wählen",
            video_base=path,
            video_details=details,
            fps=details.get("fps", film.fps) if details else film.fps,
            compliance_warnings=warnings,
            warnings_acknowledged=False,
        )
        if warnings:
            self.compliance_warnings.emit(film_id)

    def set_mvc(self, film_id: str, path: Optional[str], checked=False):
        if path and not checked and not self.check_input(path, KIND_MVC):
            return
        film = self.controller.project.film(film_id)
        if film is None:
            return
        fields = {"video_mvc": path}
        if film.video_base:
            # Bildrate mit passendem 3D-Hinweis neu ermitteln (siehe import_files)
            details = self.probe(film.video_base, bool(path))
            if details:
                warnings = details.get("warnings", []) + self._stereo_warnings(details, film.video_base, path)
                fields.update(video_details=details, fps=details.get("fps", film.fps),
                              compliance_warnings=warnings, warnings_acknowledged=False)
        self.controller.set_film_fields(film_id, "3D-Video (MVC) wählen" if path else "3D-Video entfernen",
                                        **fields)
        if fields.get("compliance_warnings"):
            self.compliance_warnings.emit(film_id)

    def clear_video(self, film_id: str):
        self.controller.set_film_fields(film_id, "Video entfernen", video_base=None, video_details=None,
                                        compliance_warnings=[], warnings_acknowledged=False)

    def add_audio(self, film_id: str, path: str, checked=False):
        if not checked and not self.check_input(path, KIND_AUDIO):
            return
        # Do not use prepare_audio_file: upstream WAV cleanup resamples to 48 kHz.
        self.controller.add_track(film_id, TRACK_AUDIO, path, guess_language(path, self._default_lang()))

    def add_subtitle(self, film_id: str, path: str, checked=False):
        if not checked and not self.check_input(path, KIND_SUBTITLE):
            return
        self.controller.add_track(film_id, TRACK_SUBTITLE, path, guess_language(path, self._default_lang()))

    def import_chapters(self, film_id: str, path: str):
        from modules.edl_parser import EDLParser
        film = self.controller.project.film(film_id)
        if film is None:
            return
        try:
            times = EDLParser().parse_chapters(path, film.fps)
        except Exception as e:  # EDL-Dateien kommen aus fremden Programmen
            self.status.emit(tr("imp_edl_unreadable", err=e))
            return
        self.controller.set_chapter_times(film_id, times, "Kapitel aus EDL importieren")
        self.status.emit(tr("imp_chapters_imported", n=len(times)))

    # --- Intern -------------------------------------------------------------------
    def wait_for_workers(self):
        # Retained for callers from previous releases. Direct import no longer converts audio.
        pass

    def _stereo_warnings(self, details: Optional[dict], base: Optional[str], mvc: Optional[str]) -> list:
        """3D-Hinweise (v1.21): Format des Basis-Videos und ob Basis und MVC Bild für Bild zusammenpassen.
        Läuft, bevor der Film geändert wird – das Ergebnis landet im selben Schritt wie die Datei."""
        if not base or not mvc:
            return []
        from modules.prepare.checks import stereo_format_warnings
        return stereo_format_warnings(details) + self.check_pair(base, mvc)

    def _check_pair(self, base: str, mvc: str) -> list:
        """Prüft das 3D-Paar in einem eigenen Prozess, mit Fortschritt und Abbrechen (modules/prepare)."""
        from PySide6.QtCore import QEventLoop, QTimer, Qt
        from PySide6.QtWidgets import QProgressDialog
        from modules.prepare.background import BackgroundTask
        from modules.prepare.checks import check_pair, unchecked_warning

        task = BackgroundTask(check_pair, base, mvc)
        dialog = QProgressDialog(tr("imp_checking_pair", file=os.path.basename(mvc)), tr("imp_cancel"), 0, 100,
                                 self.parent())
        dialog.setWindowTitle(tr("imp_check_3d"))
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setMinimumDuration(400)
        dialog.canceled.connect(task.cancel)
        loop = QEventLoop()
        timer = QTimer()

        def tick():
            if task.poll():
                timer.stop()
                loop.quit()
            else:
                dialog.setValue(int(task.progress * 100))

        timer.timeout.connect(tick)
        timer.start(100)
        if not task.finished:
            loop.exec()
        dialog.close()
        if task.cancelled:
            self.status.emit(tr("imp_check_cancelled"))
            return [unchecked_warning(tr("cw_check_cancelled"))]
        if task.error:
            return [unchecked_warning(tr("cw_check_failed", err=task.error))]
        return task.result or []

    def free_position(self):
        positions = self.controller.project.view.node_positions.values()
        if not positions:
            return (720.0, 0.0)
        return (max(p[0] for p in positions), max(p[1] for p in positions) + 200.0)

    @staticmethod
    def _probe_video(path: str, is_3d: bool) -> dict:
        from modules.video_tools import VideoTools
        return VideoTools().probe_video_details(path, is_3d_hint=is_3d)
