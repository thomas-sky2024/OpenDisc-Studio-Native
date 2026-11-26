"""Read-only frame scrubber for an authored background; no media encoding/export."""
from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QSlider,QPushButton,QDialogButtonBox)
from modules.external_tools import find_tool, FFMPEG

class MotionPreview(QDialog):
    def __init__(self,path,duration,parent=None):
        super().__init__(parent); self.path=path; self.setWindowTitle('Motion background frame preview'); self.resize(720,480)
        layout=QVBoxLayout(self)
        self.image=QLabel('Select a time and click Preview frame'); self.image.setAlignment(Qt.AlignCenter); self.image.setMinimumSize(480,270); layout.addWidget(self.image,1)
        self.slider=QSlider(Qt.Horizontal); self.slider.setRange(0,max(0,min(3600000,int(duration*1000)-1))); layout.addWidget(self.slider)
        row=QHBoxLayout(); self.time=QLabel('0.000 s'); row.addWidget(self.time); self.slider.valueChanged.connect(lambda v:self.time.setText(f'{v/1000:.3f} s'))
        self.button=QPushButton('Preview frame'); self.button.clicked.connect(self.preview); row.addWidget(self.button); layout.addLayout(row)
        layout.addWidget(QLabel('Read-only preview of the configured loop range; no trim, keyframes or audio playback.'))
        buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        self.process=QProcess(self); self.process.finished.connect(self.frame_finished); self.process.errorOccurred.connect(self.error)
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self.timeout)
    def preview(self):
        exe=find_tool(FFMPEG)
        if not exe: self.image.setText('FFmpeg not found'); return
        if self.process.state()!=QProcess.NotRunning: return
        self.button.setEnabled(False); self.image.setText('Reading frame…')
        self.process.start(exe,['-nostdin','-v','error','-i',self.path,'-ss',f'{self.slider.value()/1000:.3f}', '-frames:v','1','-vf','scale=640:360:force_original_aspect_ratio=decrease','-f','image2pipe','-vcodec','png','pipe:1'])
        self.timer.start(15000)
    def frame_finished(self,code,status):
        self.timer.stop(); self.button.setEnabled(True)
        data=self.process.readAllStandardOutput(); self.process.readAllStandardError()
        pix=QPixmap()
        if code==0 and pix.loadFromData(data): self.image.setPixmap(pix)
        else: self.image.setText('No frame at this time, or video could not be decoded.')
    def error(self,*_):
        self.timer.stop(); self.button.setEnabled(True); self.image.setText('FFmpeg could not complete the preview.')
    def timeout(self):
        self.process.kill()
    def done(self,result):
        self.timer.stop()
        if self.process.state()!=QProcess.NotRunning:
            self.process.kill(); self.process.waitForFinished(1000)
        super().done(result)
