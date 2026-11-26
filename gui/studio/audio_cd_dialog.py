"""M4 separate Audio CD project editor. No codec conversion, no physical burner."""
from pathlib import Path
from gui.studio.preferences import output_parent, cache_enabled
import json
from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QColor, QPainter, QPen, QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QComboBox,QLineEdit,QLabel,
    QPushButton,QFileDialog,QPlainTextEdit,QProgressBar,QTableWidget,QTableWidgetItem,QMessageBox,
    QHeaderView,QWidget,QApplication,QAbstractItemView)
from modules.audio_cd import (CDProject,Track,inspect_wav,plan,cdtime,save_project,load_project,
                             export,waveform,AudioCDError,CAPACITY,SAMPLES,RATE,RECOMMENDATION)

class WaveView(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.data=[]; self.setMinimumHeight(115)
    def set_data(self,data): self.data=data; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#19212c')); w=self.width(); h=self.height()
        p.setPen(QPen(QColor('#596475'),1)); p.drawLine(0,h//4,w,h//4); p.drawLine(0,3*h//4,w,3*h//4)
        p.setPen(QPen(QColor('#72c3d1'),1))
        for i,b in enumerate(self.data):
            x=int(i*w/max(1,len(self.data)))
            for c in (0,1):
                mid=(1+2*c)*h/4; scale=h/4/32768
                p.drawLine(x,int(mid-b[2*c+1]*scale),x,int(mid-b[2*c]*scale))
        p.setPen(QColor('#dae2ea')); p.drawText(6,14,'L'); p.drawText(6,h//2+14,'R')
        if not self.data:p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Select a track → Preview selected range')
        p.end()

class CDWorker(QThread):
    progress=Signal(float); result=Signal(str); preview=Signal(object); failed=Signal(str)
    def __init__(self,task,args,parent=None):super().__init__(parent);self.task=task;self.args=args
    def run(self):
        try:
            if self.task=='export': self.result.emit(str(export(*self.args,progress=self.progress.emit)))
            else:
                from core.studio_runtime import preview_waveform
                self.preview.emit(preview_waveform(*self.args,enabled=cache_enabled()))
        except Exception as e:self.failed.emit(str(e))

class AudioCDDialog(QDialog):
    headers=['Source WAV','Title','Performer','ISRC','Start sample','End sample (blank = EOF)','Silence gap (sectors)','Source INDEX 00 (sectors)','Pad final sector?']
    def __init__(self,parent=None):
        super().__init__(parent); self.worker=None;self.last=None;self.project_path=None;self.dirty=False;self._loading=False
        self.setWindowTitle('Audio CD Mastering Studio');self.resize(1150,740)
        layout=QVBoxLayout(self);layout.setContentsMargins(16,16,16,16);layout.setSpacing(8);heading=QLabel("Audio CD Mastering");heading.setObjectName("h1");layout.addWidget(heading); note=QLabel('PCM-only mastering: 16-bit / 44.1 kHz / stereo WAV. No resampling, normalization, dithering or physical burning.');note.setWordWrap(True);layout.addWidget(note)
        form=QFormLayout();layout.addLayout(form);self.title=QLineEdit('Audio CD');self.performer=QLineEdit();self.catalog=QLineEdit();self.minutes=QComboBox();self.minutes.addItems(['74','80']);self.minutes.setCurrentText('80')
        for name,w in [('Album title',self.title),('Album performer',self.performer),('Catalog (13 digits)',self.catalog),('Nominal minutes',self.minutes)]:form.addRow(name,w)
        row=QHBoxLayout();layout.addLayout(row);self.controls=[]
        def button(label,slot,where=row):
            b=QPushButton(label);b.clicked.connect(slot);where.addWidget(b);self.controls.append(b);return b
        button('New project',self.new_project);button('Open .cdproj…',self.open_project);button('Save .cdproj…',self.save);button('Add WAV files…',self.add_files);button('Duplicate range',self.duplicate);button('Remove',self.remove);button('↑',lambda:self.move(-1));button('↓',lambda:self.move(1))
        self.table=QTableWidget(0,len(self.headers));self.table.setAlternatingRowColors(True);self.table.setHorizontalHeaderLabels(self.headers);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive);self.table.setColumnWidth(0,260);self.table.setColumnWidth(1,150);layout.addWidget(self.table,2)
        self.status=QLabel();self.status.setWordWrap(True);layout.addWidget(self.status)
        note=QLabel('Track editor: source sample offsets (44,100/s), 75 sectors/s, 588 samples/sector. Blank end = whole source. Gapless = zero gaps; use contiguous ranges in one WAV for an unbroken album. Choose silence OR source INDEX 00. First track uses recorder-managed pregap. Padding is explicit.');note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout();layout.addLayout(row);button('Validate layout',self.validate,row);button('Preview selected range',self.preview_range,row)
        self.wave=WaveView();layout.addWidget(self.wave)
        form=QFormLayout();layout.addLayout(form);self.dest=QLineEdit(output_parent());row=QHBoxLayout();row.addWidget(self.dest);button('Choose…',self.choose_dest,row);form.addRow('Output parent',row)
        self.mode=QComboBox();self.mode.addItems(['BIN/CUE + WAV/CUE','BIN/CUE','WAV/CUE']);form.addRow('Master format',self.mode)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(300);layout.addWidget(self.log,1);self.bar=QProgressBar();layout.addWidget(self.bar)
        row=QHBoxLayout();layout.addLayout(row);button('Export master',self.start,row).setObjectName('primary_btn');self.reveal=button('Reveal master',self.reveal_result,row);self.copy=button('Copy CUE path',self.copy_input,row);button('Close',self.reject,row);self.reveal.setEnabled(False);self.copy.setEnabled(False)
        for w in (self.title,self.performer,self.catalog):w.textChanged.connect(self.changed)
        self.minutes.currentTextChanged.connect(self.changed);self.table.itemChanged.connect(self.changed);self.table.itemSelectionChanged.connect(lambda:self.wave.set_data([]));self.refresh_status()
    def changed(self,*args):
        if not self._loading:self.dirty=True;self.wave.set_data([]);self.refresh_status()
    def read_track(self,row):
        def s(c):
            item=self.table.item(row,c);return item.text() if item else ''
        try:return Track(s(0),s(1),s(2),s(3),int(s(4) or 0),int(s(5)) if s(5).strip() else None,int(s(6) or 0),int(s(7) or 0),self.table.item(row,8).checkState()==Qt.CheckState.Checked)
        except (ValueError,AttributeError) as e:raise AudioCDError(f'Track {row+1}: enter whole numbers for sample/sector fields') from e
    def project(self):return CDProject(self.title.text(),self.performer.text(),self.catalog.text(),int(self.minutes.currentText()),[self.read_track(i) for i in range(self.table.rowCount())])
    def append(self,t):
        old=self._loading;self._loading=True
        try:
            r=self.table.rowCount();self.table.insertRow(r)
            for c,v in enumerate([t.source,t.title,t.performer,t.isrc,t.start,'' if t.end is None else t.end,t.silence_sectors,t.index00_sectors]):self.table.setItem(r,c,QTableWidgetItem(str(v)))
            check=QTableWidgetItem();check.setFlags((check.flags()|Qt.ItemFlag.ItemIsUserCheckable)&~Qt.ItemFlag.ItemIsEditable);check.setCheckState(Qt.CheckState.Checked if t.pad else Qt.CheckState.Unchecked);self.table.setItem(r,8,check)
        finally:self._loading=old
    def populate(self,p):
        self._loading=True
        try:
            self.table.setRowCount(0);self.title.setText(p.title);self.performer.setText(p.performer);self.catalog.setText(p.catalog);self.minutes.setCurrentText(str(p.minutes))
            for t in p.tracks:self.append(t)
        finally:self._loading=False
        self.dirty=False;self.wave.set_data([]);self.refresh_status()
    def refresh_status(self):
        if not self.table.rowCount():self.status.setText('No tracks. Add prepared PCM WAV files.');return
        try:
            p=self.project();_,total,w=plan(p);self.status.setText(f'{len(p.tracks)} tracks | {cdtime(total)} / {p.minutes}:00:00 | {total*2352:,} PCM bytes | {len(w)} warning(s)')
        except Exception as e:self.status.setText('Not ready: '+str(e))
    def add_files(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Add mastered WAV files','','PCM WAV (*.wav *.WAV);;All files (*)');issues=[]
        for path in paths:
            if self.table.rowCount()>=99:issues.append('99 track limit reached');break
            try:
                info=inspect_wav(path); self.append(Track(str(info.path),info.path.stem));
                if info.samples%SAMPLES:issues.append(f'{info.path.name}: not sector-aligned. Edit end or explicitly allow padding.')
            except Exception as e:issues.append(f'{Path(path).name}: {e}')
        if paths:self.changed()
        if issues:QMessageBox.warning(self,'Media validation','\n\n'.join(issues))
    def duplicate(self):
        i=self.table.currentRow()
        if i<0 or self.table.rowCount()>=99:return
        try:self.append(self.read_track(i));self.table.selectRow(self.table.rowCount()-1);self.changed()
        except Exception as e:QMessageBox.warning(self,'Track',str(e))
    def remove(self):
        i=self.table.currentRow()
        if i>=0:self.table.removeRow(i);self.changed()
    def move(self,d):
        i=self.table.currentRow();j=i+d
        if i<0 or not 0<=j<self.table.rowCount():return
        self._loading=True
        try:
            for c in range(self.table.columnCount()):
                a=self.table.takeItem(i,c);b=self.table.takeItem(j,c);self.table.setItem(i,c,b);self.table.setItem(j,c,a)
        finally:self._loading=False
        self.table.selectRow(j);self.changed()
    def confirm_discard(self):
        if not self.dirty:return True
        r=QMessageBox.question(self,'Unsaved Audio CD project','Save changes before leaving?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
        return self.save() if r==QMessageBox.StandardButton.Save else r==QMessageBox.StandardButton.Discard
    def new_project(self):
        if self.confirm_discard():self.project_path=None;self.populate(CDProject())
    def open_project(self):
        if not self.confirm_discard():return
        p,_=QFileDialog.getOpenFileName(self,'Open Audio CD project','','Audio CD project (*.cdproj)')
        if p:
            try:self.populate(load_project(p));self.project_path=p
            except Exception as e:QMessageBox.warning(self,'Open project',str(e))
    def save(self):
        p,_=QFileDialog.getSaveFileName(self,'Save Audio CD project',self.project_path or 'Album.cdproj','Audio CD project (*.cdproj)')
        if not p:return False
        if not p.lower().endswith('.cdproj'):p+='.cdproj'
        try:save_project(self.project(),p);self.project_path=p;self.dirty=False;return True
        except Exception as e:QMessageBox.warning(self,'Save project',str(e));return False
    def choose_dest(self):
        p=QFileDialog.getExistingDirectory(self,'Export parent',self.dest.text())
        if p:self.dest.setText(p)
    def validate(self):
        try:
            rows,total,w=plan(self.project());self.log.setPlainText('\n'.join([f'{len(rows)} tracks; {cdtime(total)} MM:SS:FF',*[(f'Track {r["number"]:02}: INDEX 00 '+(cdtime(r['index00']) if r['index00'] is not None else '—')+'; INDEX 01 '+cdtime(r['index01'])+f'; pad {r["pad_samples"]} samples') for r in rows],*w,'Scoped PCM validation only; physical CD-Text/burn not verified.']));return True
        except Exception as e:self.log.setPlainText(str(e));return False
    def busy(self,value):
        for w in self.controls+[self.table,self.title,self.performer,self.catalog,self.minutes,self.dest,self.mode]:w.setEnabled(not value)
        if not value:self.reveal.setEnabled(self.last is not None);self.copy.setEnabled(self.last is not None)
    def run_worker(self,task,args):
        self.busy(True);self.worker=CDWorker(task,args,self);self.worker.progress.connect(lambda p:self.bar.setValue(int(p*100)));self.worker.result.connect(self.on_result);self.worker.preview.connect(self.wave.set_data);self.worker.failed.connect(lambda e:self.log.appendPlainText('ERROR: '+e));self.worker.finished.connect(lambda:self.busy(False));self.worker.start()
    def preview_range(self):
        i=self.table.currentRow()
        if i<0:return
        try:
            t=self.read_track(i);self.log.appendPlainText('Reading PCM waveform…');self.run_worker('preview',(t.source,t.start,t.end,600))
        except Exception as e:self.log.appendPlainText(str(e))
    def start(self):
        if not self.validate():return
        if not self.dest.text().strip():self.log.appendPlainText('Choose an output directory.');return
        p=self.project();_,_,warnings=plan(p)
        if warnings and QMessageBox.question(self,'Review warnings','\n'.join(warnings)+'\nContinue with explicitly selected settings?')!=QMessageBox.StandardButton.Yes:return
        self.bar.setValue(0);self.run_worker('export',(p,self.dest.text(),('both','bin','wav')[self.mode.currentIndex()]))
    def on_result(self,path):self.last=Path(path);self.log.appendPlainText('Master complete: '+path)
    def reveal_result(self):
        if self.last:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last)))
    def copy_input(self):
        if self.last:
            m=json.loads((self.last/'Reports/manifest.json').read_text(encoding='utf-8'));QApplication.clipboard().setText(str(self.last/m['obs_input']))
    def reject(self):
        if self.worker and self.worker.isRunning():return
        if self.confirm_discard():super().reject()
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():event.ignore();return
        # QDialog.closeEvent calls reject(); accept only if it actually closed.
        super().closeEvent(event)
