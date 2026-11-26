"""M3 export-only studio: sequential, explicit jobs. No burner calls."""
from copy import deepcopy
from pathlib import Path
from gui.studio.preferences import output_parent
from PySide6.QtCore import QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,QLineEdit,QLabel,
    QPushButton,QFileDialog,QPlainTextEdit,QProgressBar,QListWidget,QCheckBox,QMessageBox)
from modules.mastering import master, CAPACITIES

class MasterWorker(QThread):
    log=Signal(str); progress=Signal(float); result=Signal(str); failed=Signal(str)
    def __init__(self,jobs,parent=None): super().__init__(parent); self.jobs=jobs
    def run(self):
        for n,job in enumerate(self.jobs):
            self.log.emit(f'Job {n+1}/{len(self.jobs)}: {job["label"]}')
            try:
                path=master(**job,log=self.log.emit,progress=lambda p:self.progress.emit((n+p)/len(self.jobs)))
                self.result.emit(str(path))
            except Exception as e:
                self.failed.emit(f'Job {n+1} stopped: {e}'); return

class MasteringDialog(QDialog):
    def __init__(self,controller,parent=None):
        super().__init__(parent); self.controller=controller; self.jobs=[]; self.worker=None; self.last=None
        self.setWindowTitle('Mastering & Export Studio'); self.resize(800,680)
        layout=QVBoxLayout(self); layout.setContentsMargins(18,18,18,18); layout.setSpacing(10)
        heading=QLabel('Disc Mastering'); heading.setObjectName('h1'); layout.addWidget(heading)
        subtitle=QLabel('Create a standard disc image or folder. No physical burning. No main A/V transcoding.'); subtitle.setObjectName('subtitle'); subtitle.setWordWrap(True); layout.addWidget(subtitle)
        form=QFormLayout(); layout.addLayout(form)
        self.kind=QComboBox(); self.kind.addItems(['Current Blu-ray project','Existing 2D BDMV disc root','Data source folder']); form.addRow('Source',self.kind)
        self.src=QLineEdit(); self.src.setReadOnly(True); self.src_btn=QPushButton('Choose…'); self.src_btn.clicked.connect(lambda:self.choose(self.src)); row=QHBoxLayout(); row.addWidget(self.src); row.addWidget(self.src_btn); form.addRow('Source directory',row)
        self.label=QLineEdit(controller.project.settings.project_name or 'DISC'); form.addRow('Volume label',self.label)
        self.dest=QLineEdit(output_parent()); dest_btn=QPushButton('Choose…'); dest_btn.clicked.connect(lambda:self.choose(self.dest)); row=QHBoxLayout();row.addWidget(self.dest);row.addWidget(dest_btn);form.addRow('Output parent',row)
        self.mode=QComboBox(); self.mode.addItems(['ISO image','Disc folder','Master package (ISO + folder)']); form.addRow('Output format',self.mode)
        self.capacity=QComboBox();self.capacity.addItems(list(CAPACITIES));self.capacity.setCurrentText('BD-50' if controller.project.settings.disc_size_key()=='bd50' else 'BD-25');form.addRow('Target capacity',self.capacity)
        self.fs=QComboBox();self.fs.addItems(['UDF 2.50 (BD data)','ISO9660 / Joliet (CD/DVD data)']);form.addRow('Data filesystem',self.fs)
        self.warn=QCheckBox('Allow reviewed warnings (errors still block output)');layout.addWidget(self.warn)
        self.note=QLabel('Review log warnings first. A master is not a certified or physically tested disc.');self.note.setWordWrap(True);layout.addWidget(self.note)
        self.kind.currentIndexChanged.connect(self.refresh);self.refresh()
        heading=QLabel("Export queue"); heading.setObjectName("h2"); layout.addWidget(heading)
        self.queue=QListWidget();self.queue.setAlternatingRowColors(True);layout.addWidget(self.queue)
        row=QHBoxLayout();self.add_btn=QPushButton('Add job');self.add_btn.clicked.connect(self.add_job);row.addWidget(self.add_btn);self.remove_btn=QPushButton('Remove selected');self.remove_btn.clicked.connect(self.remove_job);row.addWidget(self.remove_btn);self.start_btn=QPushButton('Run queue');self.start_btn.setObjectName('primary_btn');self.start_btn.clicked.connect(self.start);row.addWidget(self.start_btn);layout.addLayout(row)
        heading=QLabel("Quality control / activity"); heading.setObjectName("h2"); layout.addWidget(heading)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);layout.addWidget(self.log,1)
        self.progress=QProgressBar();layout.addWidget(self.progress)
        row=QHBoxLayout();self.reveal=QPushButton('Reveal latest master');self.reveal.setEnabled(False);self.reveal.clicked.connect(self.reveal_result);row.addWidget(self.reveal)
        self.copy=QPushButton('Copy burning input path');self.copy.setEnabled(False);self.copy.clicked.connect(self.copy_input);row.addWidget(self.copy)
        self.close_btn=QPushButton('Close');self.close_btn.clicked.connect(self.close);row.addWidget(self.close_btn);layout.addLayout(row)
    def choose(self,field):
        p=QFileDialog.getExistingDirectory(self,'Choose directory',field.text())
        if p: field.setText(p)
    def refresh(self):
        kind=self.kind.currentIndex();self.src.setEnabled(kind!=0);self.src_btn.setEnabled(kind!=0);self.fs.setEnabled(kind==2)
    def add_job(self):
        kind=self.kind.currentIndex();src=self.src.text().strip();dest=self.dest.text().strip()
        if not dest or (kind!=0 and not src): QMessageBox.warning(self,'Missing input','Select source and output directories.');return
        job=dict(output=dest,label=self.label.text(),mode=('iso','folder','package')[self.mode.currentIndex()],capacity=CAPACITIES[self.capacity.currentText()],allow_warnings=self.warn.isChecked(),data_filesystem=('udf250','iso9660')[self.fs.currentIndex()])
        if kind==0: job['project']=deepcopy(self.controller.project)
        elif kind==1: job['bdmv_source']=src
        else: job['data_source']=src
        self.jobs.append(job);self.queue.addItem(f'{self.kind.currentText()} — {job["label"]} — {job["mode"]}')
    def remove_job(self):
        i=self.queue.currentRow()
        if i>=0: self.jobs.pop(i);self.queue.takeItem(i)
    def start(self):
        if self.worker and self.worker.isRunning():return
        if not self.jobs:self.add_job()
        if not self.jobs:return
        self.worker=MasterWorker(list(self.jobs),self);self.log.clear();self.progress.setValue(0)
        self.worker.log.connect(self.log.appendPlainText);self.worker.progress.connect(lambda x:self.progress.setValue(int(x*100)))
        self.worker.result.connect(self.on_result);self.worker.failed.connect(lambda s:self.log.appendPlainText('ERROR: '+s));self.worker.finished.connect(self.on_finished)
        for w in (self.start_btn,self.add_btn,self.remove_btn,self.close_btn):w.setEnabled(False)
        self.worker.start()
    def on_result(self,path):
        if self.jobs: self.jobs.pop(0);self.queue.takeItem(0)
        self.last=Path(path);self.log.appendPlainText('Master created: '+path);self.reveal.setEnabled(True);self.copy.setEnabled(True)
    def on_finished(self):
        for w in (self.start_btn,self.add_btn,self.remove_btn,self.close_btn):w.setEnabled(True)
    def reveal_result(self):
        if self.last:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last)))
    def copy_input(self):
        if self.last:
            import json
            from PySide6.QtWidgets import QApplication
            m=json.loads((self.last/'Reports'/'manifest.json').read_text(encoding='utf-8'))
            QApplication.clipboard().setText(str(self.last/m['obs_input']))
    def reject(self):
        if self.worker and self.worker.isRunning():return
        super().reject()
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():event.ignore();return
        super().closeEvent(event)
