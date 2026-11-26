"""Script authoring editor: explicit save, subprocess build, compiled preview. GPL-3.0."""
import sys, tempfile, shutil, json
from pathlib import Path
from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QLabel,
    QPlainTextEdit,QFileDialog,QMessageBox,QSplitter,QInputDialog)
from core.script_menu import ROOT, init_template

class ScriptDialog(QDialog):
    def __init__(self,panel):
        super().__init__(panel);self.controller=panel.controller;self.setWindowTitle('Script Menu Studio');self.resize(1250,800)
        self.root=None;self.file=None;self.output=None;self.temp=None;self.process=None
        layout=QVBoxLayout(self);header=QHBoxLayout();layout.addLayout(header)
        for text,action in [('New template',self.create),('Open source folder',self.open),('Save source',self.save),('Build + test',self.build),('Reveal build',self.reveal)]:
            b=QPushButton(text);b.clicked.connect(action);header.addWidget(b)
        self.status=QLabel('Open or create a template. HTML/CSS/YAML are the source of truth. Build a new project copy.');layout.addWidget(self.status)
        split=QSplitter();layout.addWidget(split,1)
        from PySide6.QtWidgets import QWidget
        left=QWidget();ll=QVBoxLayout(left);self.files=QComboBox();ll.addWidget(self.files)
        self.editor=QPlainTextEdit();self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont));ll.addWidget(self.editor,1);split.addWidget(left)
        right=QWidget();rl=QVBoxLayout(right);self.previews=QComboBox();rl.addWidget(self.previews);self.preview=QLabel('Build to generate preview');self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview.setMinimumSize(320,180);rl.addWidget(self.preview,1);split.addWidget(right)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumHeight(180);layout.addWidget(self.log)
        self.files.currentIndexChanged.connect(self.select_file);self.previews.currentIndexChanged.connect(self.select_preview)
    def busy(self):return self.process is not None and self.process.state()!=QProcess.ProcessState.NotRunning
    def guard(self):
        if self.busy():QMessageBox.information(self,'Build running','Wait until the current build finishes.');return False
        if self.editor.document().isModified():
            v=QMessageBox.question(self,'Unsaved source','Save the currently edited source before continuing?')
            if v!=QMessageBox.StandardButton.Yes:return False
            return self.save()
        return True
    def create(self):
        if not self.guard():return
        template,ok=QInputDialog.getItem(self,'New template','Style',['concert','cinema','minimal'],0,False)
        if not ok:return
        folder=QFileDialog.getExistingDirectory(self,'Choose parent directory')
        if not folder:return
        name,ok=QInputDialog.getText(self,'New template','New folder name',text='MenuSource')
        if not ok or not name or Path(name).name!=name or name in ('.','..'):return
        path=Path(folder)/name
        try:
            popup=QMessageBox.question(self,'Pop-up menu','Include experimental HDMV Pop-up with songs, chapters, audio and subtitles?')==QMessageBox.StandardButton.Yes
            init_template(path,template,popup);self.load_root(path)
        except Exception as e:QMessageBox.warning(self,'Template',str(e))
    def open(self):
        if not self.guard():return
        folder=QFileDialog.getExistingDirectory(self,'Open source folder containing disc.yaml')
        if folder:self.load_root(Path(folder))
    def load_root(self,path):
        path=path.resolve()
        if not (path/'disc.yaml').is_file():QMessageBox.warning(self,'Source','disc.yaml is missing');return
        self.root=path;self.file=None;self.files.blockSignals(True);self.files.clear()
        self.files.addItems(sorted(str(p.relative_to(path)) for p in path.rglob('*') if p.is_file() and p.resolve().is_relative_to(path) and p.suffix.lower() in ('.html','.css','.yaml','.yml')));self.files.blockSignals(False);self.select_file(0);self.status.setText(str(path))
    def select_file(self,index):
        if index<0 or not self.root:return
        new=self.root/self.files.itemText(index)
        if self.file==new:return
        if self.editor.document().isModified() and not self.guard():
            self.files.blockSignals(True);self.files.setCurrentText(str(self.file.relative_to(self.root)));self.files.blockSignals(False);return
        try:
            if not new.resolve().is_relative_to(self.root) or new.stat().st_size>512000:raise ValueError('Invalid source file')
            self.editor.setPlainText(new.read_text(encoding='utf-8'));self.file=new;self.editor.document().setModified(False)
        except Exception as e:QMessageBox.warning(self,'Source',str(e))
    def save(self):
        if self.busy() or not self.file:return False
        try:
            from PySide6.QtCore import QSaveFile,QIODevice
            if not self.file.resolve().is_relative_to(self.root):raise ValueError('Source outside project')
            f=QSaveFile(str(self.file));data=self.editor.toPlainText().encode('utf-8')
            if not f.open(QIODevice.OpenModeFlag.WriteOnly) or f.write(data)!=len(data) or not f.commit():raise OSError('Could not save source')
            self.editor.document().setModified(False);return True
        except Exception as e:QMessageBox.warning(self,'Save',str(e));return False
    def build(self):
        if not self.root or not self.guard():return
        folder=QFileDialog.getExistingDirectory(self,'Select parent directory for a new compiled project')
        if not folder:return
        name,ok=QInputDialog.getText(self,'Build','New output folder',text='CompiledMenu')
        if not ok or not name or Path(name).name!=name or name in ('.','..'):return
        out=Path(folder)/name
        if out.exists():QMessageBox.warning(self,'Build','Output already exists. Choose a new name.');return
        self.temp=tempfile.TemporaryDirectory();snapshot=Path(self.temp.name)/'source.bdproj';self.controller.project.save_to_file(str(snapshot))
        self.output=out;self.previews.clear();self.preview.clear();self.log.clear();self.process=QProcess(self);self.process.setWorkingDirectory(str(ROOT));self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_log);self.process.finished.connect(self.finished);self.process.errorOccurred.connect(self.failed)
        self.editor.setReadOnly(True);self.files.setEnabled(False);self.status.setText('Building HDMV menu and testing simulation…')
        self.process.start(sys.executable,[str(ROOT/'tools/script_menu.py'),'build',str(self.root),str(snapshot),str(out),'--simulate'])
    def read_log(self):
        if self.process:self.log.appendPlainText(bytes(self.process.readAllStandardOutput()).decode('utf-8','replace'))
    def failed(self,error):
        if not self.busy():self.finished(1,None)
    def finished(self,code,_status):
        self.read_log();self.editor.setReadOnly(False);self.files.setEnabled(True)
        if self.temp:self.temp.cleanup();self.temp=None
        if code==0 and self.output and (self.output/'compiled.bdproj').is_file():
            self.status.setText('Build complete. Open compiled.bdproj in OpenDisc. Source project unchanged.')
            self.previews.clear();self.previews.addItems([str(p.relative_to(self.output)) for p in sorted(self.output.rglob('*preview.png'))]);self.select_preview(0)
        else:self.status.setText('Build failed. See log; no compiled project published.')
    def select_preview(self,index):
        if index>=0 and self.output:
            pix=QPixmap(str(self.output/self.previews.itemText(index)));self.preview.setPixmap(pix.scaled(620,350,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def reveal(self):
        if self.output and self.output.is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output)))
    def reject(self):
        if self.guard():super().reject()
