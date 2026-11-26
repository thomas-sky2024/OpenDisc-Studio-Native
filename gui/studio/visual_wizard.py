"""Guided authoring UI. All project changes use the controller trial/undo path."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QComboBox,QCheckBox,
    QDialogButtonBox,QLabel,QListWidget,QListWidgetItem,QAbstractItemView,QPushButton,
    QHBoxLayout,QMessageBox,QInputDialog)
from PySide6.QtCore import Qt
from core import visual_menu,studio_pro

class VisualWizard(QDialog):
    def __init__(self,panel):
        super().__init__(panel); self.panel=panel; self.controller=panel.controller
        self.setWindowTitle('Smart Menu Wizard');self.resize(560,560)
        layout=QVBoxLayout(self)
        label=QLabel('Generate linked menu pages from existing titles. Existing buttons remain; the selected menu is restyled and rearranged. No media transcoding.');label.setWordWrap(True);layout.addWidget(label)
        self.titles=QListWidget();self.titles.setDragDropMode(QAbstractItemView.InternalMove)
        for film in self.controller.project.films:
            item=QListWidgetItem(film.name);item.setData(Qt.UserRole,film.id);item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Checked);self.titles.addItem(item)
        layout.addWidget(QLabel('Titles — check and drag to reorder'));layout.addWidget(self.titles)
        form=QFormLayout();layout.addLayout(form)
        self.preset=QComboBox();self.preset.addItems(list(studio_pro.PRESETS));self.preset.setCurrentText('Concert Amber');form.addRow('Template',self.preset)
        self.mode=QComboBox();self.mode.addItems(['Play all / from selected','Single then return','Repeat playlist']);form.addRow('Playback',self.mode)
        self.chapters=QCheckBox('Generate chapter menu (one selected title)');self.chapters.setChecked(True);layout.addWidget(self.chapters)
        self.languages=QCheckBox('Generate language menu (one selected title)');self.languages.setChecked(True);layout.addWidget(self.languages)
        self.popup=QComboBox();self.popup.addItems(['off','bottom','side','floating']);self.popup.setCurrentText(self.controller.project.settings.popup_pilot);form.addRow('Experimental Pop-up',self.popup)
        self.sections={}
        for name in ['Songs','Chapters','Audio','Subtitles']:
            c=QCheckBox(name);c.setChecked(name in self.controller.project.settings.popup_sections);layout.addWidget(c);self.sections[name]=c
        warning=QLabel('HDMV only. Pop-up remains experimental (2D AVC 1080p23.976/24). BD-J is not available.');warning.setWordWrap(True);layout.addWidget(warning)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(self.generate);buttons.rejected.connect(self.reject);layout.addWidget(buttons)
    def generate(self):
        ids=[self.titles.item(i).data(Qt.UserRole) for i in range(self.titles.count()) if self.titles.item(i).checkState()==Qt.Checked]
        def apply(p):
            p.settings.popup_sections=[n for n,c in self.sections.items() if c.isChecked()]
            return visual_menu.smart_menu(p,self.panel.menu_id,ids,self.preset.currentText(),['chain','single','repeat'][self.mode.currentIndex()],self.chapters.isChecked(),self.languages.isChecked(),self.popup.currentText())
        try:self.controller._execute_trial('Smart menu wizard',apply)
        except Exception as e:QMessageBox.warning(self,'Smart Menu Wizard',str(e));return
        self.accept()

class PopupWizard(QDialog):
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.setWindowTitle('Pop-up Menu Wizard')
        layout=QVBoxLayout(self);label=QLabel('Choose a global layout and available sections. Pages are generated from each title at build time. Close / Resume is always included. Experimental HDMV only.');label.setWordWrap(True);layout.addWidget(label)
        self.choice=QComboBox();self.choice.addItems(['off','bottom','side','floating']);self.choice.setCurrentText(panel.controller.project.settings.popup_pilot);layout.addWidget(self.choice)
        self.sections={}
        for name in ['Songs','Chapters','Audio','Subtitles']:
            c=QCheckBox(name);c.setChecked(name in panel.controller.project.settings.popup_sections);layout.addWidget(c);self.sections[name]=c
        preview=QPushButton('Preview generated pages…');preview.clicked.connect(self.preview);layout.addWidget(preview)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(self.apply);buttons.rejected.connect(self.reject);layout.addWidget(buttons)
    def preview(self):
        from PySide6.QtGui import QPixmap
        from io import BytesIO
        p=self.panel.controller.project
        if self.choice.currentText()=='off' or not p.films:return
        labels=[f'{i+1}. {f.name}' for i,f in enumerate(p.films)]
        name,ok=QInputDialog.getItem(self,'Preview title','Title',labels,0,False)
        if not ok:return
        try:images=visual_menu.popup_preview(p,p.films[labels.index(name)].id,self.choice.currentText(),[n for n,c in self.sections.items() if c.isChecked()])
        except Exception as e:QMessageBox.warning(self,'Preview',str(e));return
        dialog=QDialog(self);dialog.setWindowTitle('Generated IG buttons — synthetic background');layout=QVBoxLayout(dialog);label=QLabel();layout.addWidget(label);page=QComboBox();page.addItems([f'Page {i+1}' for i in range(len(images))]);layout.addWidget(page)
        def update(i):
            stream=BytesIO();images[i].save(stream,format='PNG');pix=QPixmap();pix.loadFromData(stream.getvalue(),'PNG');label.setPixmap(pix)
        page.currentIndexChanged.connect(update);update(0);dialog.exec()
    def apply(self):
        from core.disc_adapter import build_export_plan
        def update(p):
            p.settings.popup_pilot=self.choice.currentText();p.settings.popup_sections=[n for n,c in self.sections.items() if c.isChecked()];build_export_plan(p)
        try:self.panel.controller._execute_trial('Pop-up menu wizard',update)
        except Exception as e:QMessageBox.warning(self,'Pop-up Menu Wizard',str(e));return
        self.accept()

class AnimationPreview(QDialog):
    """Design experiment; intentionally never writes animation into disc project."""
    def __init__(self,parent):
        from PySide6.QtWidgets import QGraphicsView,QGraphicsScene,QSlider,QPlainTextEdit
        from PySide6.QtGui import QColor,QBrush,QPen
        super().__init__(parent);self.setWindowTitle('Animation storyboard — preview only');self.resize(650,430)
        layout=QVBoxLayout(self);label=QLabel('Linear storyboard preview. Each line: seconds, X, Y, opacity (0–1). Not exported to HDMV or BD-J.');label.setWordWrap(True);layout.addWidget(label)
        self.keys=QPlainTextEdit('0, 100, 800, 0\n1, 300, 800, 1\n3, 300, 800, 1');self.keys.setMaximumHeight(90);layout.addWidget(self.keys)
        scene=QGraphicsScene(0,0,480,270,self);scene.setBackgroundBrush(QBrush(QColor('#171e2c')));view=QGraphicsView(scene);layout.addWidget(view)
        self.item=scene.addRect(0,0,150,22,QPen(Qt.NoPen),QBrush(QColor('#dab879')));text=scene.addText('Selected button');text.setParentItem(self.item);text.setDefaultTextColor(QColor('#191919'));text.setPos(4,-1)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,300);layout.addWidget(self.slider);self.status=QLabel();layout.addWidget(self.status)
        self.slider.valueChanged.connect(self.update_frame);self.keys.textChanged.connect(lambda:self.update_frame(self.slider.value()));self.update_frame(0)
    def update_frame(self,v):
        try:
            keys=[[float(x.strip()) for x in line.split(',')] for line in self.keys.toPlainText().splitlines() if line.strip()]
            x,y,opacity=visual_menu.interpolate(keys,v/100);self.item.setPos(x/4,y/4);self.item.setOpacity(opacity);self.status.setText(f'{v/100:.2f} s — preview only')
            maximum=round(keys[-1][0]*100);self.slider.setMaximum(maximum)
        except Exception as e:self.status.setText(str(e))
