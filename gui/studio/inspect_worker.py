"""Read-only media inspection off the GUI thread; wait safely for bounded probe."""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QProgressBar
from core.professional_media import inspect_file

class InspectWorker(QThread):
    result=Signal(object); failed=Signal(str)
    def __init__(self,path,profile,kind,parent=None,*,inspect_fn=inspect_file,mvc_hint=False):
        super().__init__(parent); self.args=(path,profile,kind); self.inspect_fn=inspect_fn; self.mvc_hint=mvc_hint
    def run(self):
        try: self.result.emit(self.inspect_fn(*self.args,mvc_hint=self.mvc_hint))
        except Exception as e: self.failed.emit(str(e))

class InspectDialog(QDialog):
    def __init__(self,path,profile,kind,parent=None,*,inspect_fn=inspect_file,mvc_hint=False):
        super().__init__(parent); self.setWindowTitle('Inspect media'); self.report=None; self.error=None
        layout=QVBoxLayout(self); label=QLabel('Reading media metadata… No encoding.'); layout.addWidget(label); bar=QProgressBar(); bar.setRange(0,0); layout.addWidget(bar); self.resize(380,100)
        self.worker=InspectWorker(path,profile,kind,self,inspect_fn=inspect_fn,mvc_hint=mvc_hint); self.worker.result.connect(self.on_result); self.worker.failed.connect(self.on_error); self.worker.finished.connect(self.accept)
    def on_result(self,report): self.report=report
    def on_error(self,error): self.error=error
    def inspect(self):
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0,self.worker.start); self.exec(); return self.report
    def reject(self):
        # No forced thread termination; FFprobe has its own timeout.
        if self.worker.isFinished(): super().reject()
    def closeEvent(self,event):
        if not self.worker.isFinished(): event.ignore(); return
        super().closeEvent(event)
