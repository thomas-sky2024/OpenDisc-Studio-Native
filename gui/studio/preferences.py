"""M5 preferences; separate keys, shared intentionally across source releases."""
from pathlib import Path
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QComboBox, QLineEdit,
    QCheckBox, QPushButton, QDialogButtonBox, QFileDialog, QPlainTextEdit, QLabel, QHBoxLayout, QMessageBox)
from gui.app_language import SETTINGS_ORG, SETTINGS_APP


def settings():
    return QSettings(SETTINGS_ORG, SETTINGS_APP)


def appearance():
    value = settings().value('m5/appearance', 'graphite')
    return value if value in ('graphite','classic') else 'graphite'


def output_parent():
    return str(settings().value('m5/output_parent', str(Path.home()/'Downloads'/'Bluray-burn'/'Exports')) or str(Path.home()/'Downloads'/'Bluray-burn'/'Exports'))


def cache_enabled():
    return settings().value('m5/preview_cache', True, type=bool)


class PreferencesDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Studio Settings'); self.resize(640,480)
        layout=QVBoxLayout(self)
        title=QLabel('Studio preferences'); title.setObjectName('h1'); layout.addWidget(title)
        form=QFormLayout(); layout.addLayout(form)
        self.theme=QComboBox(); self.theme.addItem('Graphite / Blue','graphite'); self.theme.addItem('Classic / Amber','classic'); self.theme.setCurrentIndex(self.theme.findData(appearance())); form.addRow('Appearance (restart required)', self.theme)
        self.dest=QLineEdit(output_parent()); browse=QPushButton('Choose…'); browse.clicked.connect(self.choose); row=QHBoxLayout(); row.addWidget(self.dest); row.addWidget(browse); form.addRow('Default export folder',row)
        self.cache=QCheckBox('Reuse read-only waveform previews in this session'); self.cache.setChecked(cache_enabled()); layout.addWidget(self.cache)
        clear=QPushButton('Clear preview cache'); clear.clicked.connect(self.clear_cache); layout.addWidget(clear)
        info=QLabel('Runtime diagnostics — no encoding or disc access'); info.setObjectName('h2'); layout.addWidget(info)
        from core.studio_runtime import runtime_report
        self.report=QPlainTextEdit(runtime_report()); self.report.setReadOnly(True); layout.addWidget(self.report,1)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def choose(self):
        path=QFileDialog.getExistingDirectory(self,'Default output folder',self.dest.text())
        if path: self.dest.setText(path)
    def clear_cache(self):
        from core.studio_runtime import PREVIEWS
        PREVIEWS.clear()
    def accept(self):
        dest=self.dest.text().strip()
        if not dest or not Path(dest).expanduser().is_absolute():
            QMessageBox.warning(self,'Output folder','Choose an absolute folder path.'); return
        s=settings(); s.setValue('m5/appearance',self.theme.currentData()); s.setValue('m5/output_parent',str(Path(dest).expanduser())); s.setValue('m5/preview_cache',self.cache.isChecked()); s.sync()
        if not self.cache.isChecked(): self.clear_cache()
        super().accept()
