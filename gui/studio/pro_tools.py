"""Menu Studio commands, using existing controller undo transactions."""
from pathlib import Path
from copy import deepcopy
from io import BytesIO
from PySide6.QtCore import Qt, QRectF, QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import (QMenu, QInputDialog, QFileDialog, QMessageBox, QDialog,
                               QVBoxLayout, QPlainTextEdit, QDialogButtonBox)
from core import studio_pro, menu_design
from core.disc_adapter import effective_background


def show_report(parent, title, text):
    dialog=QDialog(parent); dialog.setWindowTitle(title); dialog.resize(650,460)
    layout=QVBoxLayout(dialog); edit=QPlainTextEdit(text); edit.setReadOnly(True); layout.addWidget(edit)
    buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
    dialog.exec()


def import_art(source, destination):
    """Render a new PNG; never overwrite the source or an existing destination."""
    from PIL import Image, ImageOps
    source=Path(source); destination=Path(destination)
    if source.resolve()==destination.resolve() or destination.suffix.lower()!='.png':
        raise ValueError('Select a new .png destination.')
    if destination.exists(): raise ValueError('Destination exists. Choose a new file.')
    if source.suffix.lower()=='.svg':
        from PySide6.QtSvg import QSvgRenderer
        renderer=QSvgRenderer(QByteArray(studio_pro.safe_svg_bytes(source)))
        if not renderer.isValid(): raise ValueError('Invalid or unsupported SVG.')
        size=renderer.viewBoxF()
        if size.width()<=0 or size.height()<=0: raise ValueError('SVG needs positive dimensions.')
        scale=min(1920/size.width(),1080/size.height()); w=size.width()*scale; h=size.height()*scale
        image=QImage(1920,1080,QImage.Format_ARGB32); image.fill(Qt.black)
        painter=QPainter(image)
        try: renderer.render(painter,QRectF((1920-w)/2,(1080-h)/2,w,h))
        finally: painter.end()
        from PySide6.QtCore import QBuffer, QIODevice
        buffer=QBuffer(); buffer.open(QIODevice.WriteOnly)
        if not image.save(buffer,'PNG'): raise ValueError('Could not render SVG.')
        data=bytes(buffer.data())
    elif source.suffix.lower()=='.psd':
        with Image.open(source) as im:
            if im.format!='PSD' or im.width*im.height>40_000_000: raise ValueError('Invalid or oversized PSD.')
            flat=ImageOps.contain(im.convert('RGBA'),(1920,1080),Image.Resampling.LANCZOS)
            canvas=Image.new('RGBA',(1920,1080),'black'); canvas.alpha_composite(flat,((1920-flat.width)//2,(1080-flat.height)//2))
            buffer=BytesIO(); canvas.convert('RGB').save(buffer,format='PNG'); data=buffer.getvalue()
    else: raise ValueError('Select a PSD or SVG file.')
    with destination.open('xb') as f: f.write(data)


class ProTools:
    def __init__(self,panel): self.panel=panel; self.controller=panel.controller
    @property
    def project(self): return self.controller.project
    @property
    def menu(self): return self.project.menu(self.panel.menu_id)
    def popup(self):
        if not self.menu: return
        menu=QMenu(self.panel)
        for label,handler in [('Fit selected inside title safe',lambda:self.align('fit')),
                              ('Center selected in title safe',lambda:self.align('center')),
                              ('Script Menu Studio…',self.script_studio),('Smart Menu Wizard…',self.smart_wizard),('Pop-up Menu Wizard…',self.popup_wizard),('Export universal menu JSON…',self.export_visual),('Import universal menu JSON…',self.import_visual),('Import PPTX button layout…',self.pptx),('Auto navigation / repair…',self.auto_nav),('Engine compatibility report…',self.engine_report),('Button state colors…',self.state_colors),('Animation storyboard (preview only)…',self.animation_preview),('Apply design preset…',self.preset),('Typography…',self.typography),
                              ('Create song selection…',self.songs),('Multi-title playlist…',self.playlist),('Experimental HDMV popup…',self.popup_settings),('Motion background report…',self.motion),
                              ('Motion frame preview…',self.motion_preview),
                              ('Import PSD / SVG as background…',self.art),('Remote navigation report…',self.navigation)]:
            menu.addAction(label,lambda _=False,h=handler:self.run(h))
        menu.exec(self.panel.btn_pro.mapToGlobal(self.panel.btn_pro.rect().bottomLeft()))
    def run(self,handler):
        try: handler()
        except Exception as exc: QMessageBox.warning(self.panel,'Professional Menu Studio',str(exc))
    def align(self,mode):
        mid=self.menu.id; ids=self.controller.selection_in(mid)
        if not ids: raise ValueError('Select one or more buttons first.')
        if any(self.panel._items[bid].isHidden() for bid in ids if bid in self.panel._items): raise ValueError('Clear the search filter first.')
        positions=studio_pro.safe_positions(self.menu,ids,mode)
        self.controller.execute('Title safe alignment',lambda p:menu_design.move_items(p,mid,positions))
    def preset(self):
        name,ok=QInputDialog.getItem(self.panel,'Design preset','Style for entire menu',list(studio_pro.PRESETS),0,False)
        if not ok: return
        layout,ok=QInputDialog.getItem(self.panel,'Design preset','Layout (may move and resize all buttons)', ['Keep positions','Left column','Three-column grid'],0,False)
        if not ok: return
        mid=self.menu.id
        self.controller._execute_trial('Apply design preset',lambda p:studio_pro.apply_preset(p,mid,name,{'Keep positions':None,'Left column':'column','Three-column grid':'grid'}[layout]))
    def typography(self):
        style=self.menu.button_style
        if style.kind!='text': raise ValueError('Choose a text-button preset first.')
        font,ok=QInputDialog.getItem(self.panel,'Typography','Font',['liberation','noto'],int(style.text_font=='noto'),False)
        if not ok: return
        size,ok=QInputDialog.getInt(self.panel,'Typography','Font size in pixels (0 = auto)',style.text_size,0,96)
        if not ok: return
        align,ok=QInputDialog.getItem(self.panel,'Typography','Text alignment',['left','center','right'],['left','center','right'].index(style.text_align) if style.text_align in ('left','center','right') else 1,False)
        if not ok: return
        treat,ok=QInputDialog.getItem(self.panel,'Typography','Button treatment',['classic','text','underline'],['classic','text','underline'].index(style.text_treatment) if style.text_treatment in ('classic','text','underline') else 0,False)
        if ok: self.controller.set_button_style(self.menu.id,text_font=font,text_size=size,text_align=align,text_treatment=treat)
    def songs(self):
        films=self.project.films
        if not films: raise ValueError('Import a film first.')
        labels=[f'{i+1}. {f.name}' for i,f in enumerate(films)]
        label,ok=QInputDialog.getItem(self.panel,'Song selection','Film',labels,0,False)
        if not ok: return
        fid=films[labels.index(label)].id
        text,ok=QInputDialog.getMultiLineText(self.panel,'Song list','One timestamp TAB title per line. Existing chapter times must match.', '00:00:00.000\tOpening\n00:05:00.000\tSecond song')
        if not ok: return
        mid=self.menu.id
        self.controller._execute_trial('Create song selection',lambda p:studio_pro.create_song_menus(p,mid,fid,text))
    def motion(self): show_report(self.panel,'Motion background',studio_pro.motion_report(self.project,self.menu))
    def motion_preview(self):
        bg=effective_background(self.project,self.menu)
        if not bg.video or not Path(bg.video).is_file(): raise ValueError('Select an existing menu background video first.')
        from gui.studio.motion_preview import MotionPreview
        MotionPreview(bg.video,bg.duration,self.panel).exec()
    def navigation(self): show_report(self.panel,'Remote navigation',studio_pro.navigation_report(self.project,self.menu))
    def art(self):
        source,_=QFileDialog.getOpenFileName(self.panel,'Import flattened background','','Design files (*.psd *.svg)')
        if not source: return
        dest,_=QFileDialog.getSaveFileName(self.panel,'Save new PNG background',str(Path(source).with_suffix('.menu.png')),'PNG (*.png)')
        if not dest: return
        import_art(source,dest)
        mid=self.menu.id; bg=deepcopy(effective_background(self.project,self.menu)); bg.image=str(Path(dest).resolve()); bg.video=None
        self.controller.execute('Import flattened background',lambda p:setattr(p.menu(mid),'background',deepcopy(bg)))

    def playlist(self):
        from core.playlist_studio import create_playlist
        films=self.project.films
        if not films: raise ValueError('Import titles first.')
        names='\n'.join(f'{i+1}. {f.name}' for i,f in enumerate(films))
        order,ok=QInputDialog.getText(self.panel,'Multi-title playlist',names+'\nEnter title numbers in playback order (comma-separated)',text=','.join(str(i+1) for i in range(len(films))))
        if not ok: return
        indices=[int(i.strip()) for i in order.split(',')]
        if any(i<1 or i>len(films) for i in indices): raise ValueError('Unknown title number.')
        mode,ok=QInputDialog.getItem(self.panel,'Playback behavior','One end-link policy applies to every entry point.', ['Play All / from selected','Single then return','Repeat playlist'],0,False)
        if not ok: return
        mid=self.menu.id; ids=[films[i-1].id for i in indices]
        self.controller._execute_trial('Create multi-title playlist',lambda p:create_playlist(p,mid,ids,{'Play All / from selected':'chain','Single then return':'single','Repeat playlist':'repeat'}[mode]))
    def popup_settings(self):
        current=self.project.settings.popup_pilot
        choices=['off','bottom','side','floating']
        value,ok=QInputDialog.getItem(self.panel,'Experimental HDMV popup','Not hardware certified. 2D AVC 1080p23.976/24 only; unsupported playlists stop export.',choices,choices.index(current) if current in choices else 0,False)
        if ok: self.controller.execute('Experimental HDMV popup',lambda p:setattr(p.settings,'popup_pilot',value))

    def script_studio(self):
        from gui.studio.script_dialog import ScriptDialog
        ScriptDialog(self.panel).exec()
    def smart_wizard(self):
        from gui.studio.visual_wizard import VisualWizard
        VisualWizard(self.panel).exec()
    def popup_wizard(self):
        from gui.studio.visual_wizard import PopupWizard
        PopupWizard(self.panel).exec()
    def export_visual(self):
        from core.visual_menu import save_document
        path,_=QFileDialog.getSaveFileName(self.panel,'Export universal menu','menu.visual.json','JSON (*.json)')
        if path: save_document(self.project,path)
    def import_visual(self):
        from core.visual_menu import read_document,apply_document
        path,_=QFileDialog.getOpenFileName(self.panel,'Import universal menu','','JSON (*.json)')
        if not path:return
        doc=read_document(path)
        if QMessageBox.question(self.panel,'Replace menu pages?','Replace all menu pages in current project? Title and end-link IDs must match. Undo is available.')!=QMessageBox.Yes:return
        self.controller._execute_trial('Import visual menu',lambda p:apply_document(p,doc))
    def pptx(self):
        from core.pptx_menu import read_layout,import_layout
        path,_=QFileDialog.getOpenFileName(self.panel,'Import 16:9 PPTX button layout','','PowerPoint (*.pptx)')
        if not path:return
        rows=read_layout(path)
        skipped=sum(r['skipped'] for r in rows)
        if QMessageBox.question(self.panel,'Import button layout',f'{len(rows)} slides. {skipped} unmarked objects are NOT imported. Only BTN:title:N / BTN:slide:N / BTN:back geometry and text; use separate PNG backgrounds. Continue?')!=QMessageBox.Yes:return
        mid=self.menu.id
        self.controller._execute_trial('Import PPTX button layout',lambda p:import_layout(p,mid,path))
    def auto_nav(self):
        from core.visual_menu import auto_navigation
        if QMessageBox.question(self.panel,'Reset navigation?','Replace custom remote direction links with automatic spatial navigation (repair disconnected buttons if needed)?')!=QMessageBox.Yes:return
        mid=self.menu.id
        self.controller._execute_trial('Automatic navigation',lambda p:auto_navigation(p,mid,True))
    def engine_report(self):
        from core.visual_menu import engine_report
        show_report(self.panel,'Engine compatibility',engine_report(self.project))

    def animation_preview(self):
        from gui.studio.visual_wizard import AnimationPreview
        AnimationPreview(self.panel).exec()
    def state_colors(self):
        from PySide6.QtWidgets import QColorDialog
        from PySide6.QtGui import QColor
        style=self.menu.button_style; changes={}
        for state in ('normal','selected','activated'):
            color=QColorDialog.getColor(QColor(getattr(style,'color_'+state)),self.panel,state.title()+' color')
            if not color.isValid():return
            opacity,ok=QInputDialog.getInt(self.panel,state.title(),'Opacity (%)',getattr(style,'opacity_'+state),0,100)
            if not ok:return
            changes['color_'+state]=color.name();changes['opacity_'+state]=opacity
        self.controller.set_button_style(self.menu.id,**changes)
