"""Object list for the existing MenuPage; selection belongs to GraphController."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem)

from core.menu_objects import background_for, objects_for
from core.translations import tr, ui_language
from gui.studio.widgets import Section


class ObjectManager(Section):
    def __init__(self, controller):
        super().__init__('m2a_objects', collapsed=False)
        self.controller = controller
        self.menu_id = None
        self._rows = ()
        self._signature = None
        self._items = {}
        self.background = QLabel()
        self.background.setWordWrap(True)
        self.background.setTextFormat(Qt.PlainText)
        self.layout_.addWidget(self.background)
        self.btn_menu = QPushButton()
        self.btn_menu.clicked.connect(lambda: self.controller.select_buttons(self.menu_id, []))
        self.layout_.addWidget(self.btn_menu)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.layout_.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tree.setSortingEnabled(False)
        self.tree.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.setMinimumHeight(130)
        self.tree.setMaximumHeight(210)
        self.layout_.addWidget(self.tree)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.layout_.addWidget(self.summary)
        actions = QHBoxLayout()
        self.btn_all = QPushButton()
        self.btn_all.clicked.connect(self._select_visible)
        self.btn_duplicate = QPushButton()
        self.btn_duplicate.clicked.connect(self._duplicate)
        actions.addWidget(self.btn_all)
        actions.addWidget(self.btn_duplicate)
        self.layout_.addLayout(actions)
        from gui.studio.pro_tools import ProTools
        self.pro_tools = ProTools(self)
        self.btn_pro = QPushButton("Professional tools…")
        self.btn_pro.clicked.connect(self.pro_tools.popup)
        self.layout_.addWidget(self.btn_pro)
        self.tree.itemSelectionChanged.connect(self._selection_from_tree)
        self.search.textChanged.connect(self._sync_selection)
        self.retranslate()

    def t(self, key, **kwargs):
        return tr(key, ui_language(), **kwargs)

    def retranslate(self):
        self.set_title(self.t('m2a_title'))
        self.btn_menu.setText(self.t('m2a_menu'))
        self.search.setPlaceholderText(self.t('m2a_search'))
        self.tree.setHeaderLabels([self.t('m2a_object'), self.t('m2a_kind'), self.t('m2a_target')])
        self.btn_all.setText(self.t('m2a_select_visible'))
        self.btn_duplicate.setText(self.t('m2a_duplicate'))
        self.btn_duplicate.setToolTip(self.t('m2a_duplicate_tip'))

    def load_menu(self, project, menu):
        if self.menu_id != menu.id:
            self.menu_id = menu.id
            previous = self.search.blockSignals(True)
            try:
                self.search.clear()
            finally:
                self.search.blockSignals(previous)
        self.retranslate()
        bg = background_for(project, menu)
        paths = [('m2a_image', bg.image), ('m2a_video', bg.video), ('m2a_audio', bg.audio)]
        title = self.t('m2a_bg_inherited' if bg.inherited else 'm2a_bg_local')
        details = [f'{self.t(key)}: {os.path.basename(path)}' for key, path in paths if path]
        self.background.setText(title + '\n' + ('\n'.join(details) or self.t('m2a_bg_empty')))
        self.background.setToolTip('\n'.join(path for _, path in paths if path))
        rows = objects_for(project, menu)
        signature = (menu.id, ui_language(), rows)
        if signature != self._signature:
            self._signature = signature
            self._rows = rows
            previous = self.tree.blockSignals(True)
            try:
                self.tree.clear()
                self._items = {}
                for row in rows:
                    label = row.label or self.t('m2a_unnamed')
                    if row.initial:
                        label = '★ ' + label
                    target = ('⚠ ' if row.missing_target else '') + row.target
                    item = QTreeWidgetItem([label, self.t('studio_kind_' + row.kind), target])
                    item.setData(0, Qt.UserRole, row.id)
                    x, y, w, h = row.geometry
                    tip = f'{label}\n{target}\nX: {x}  Y: {y}  W: {w}  H: {h}'
                    if row.initial:
                        tip += '\n' + self.t('m2a_initial')
                    if row.missing_target:
                        tip += '\n' + self.t('m2a_missing')
                    for column in range(3):
                        item.setToolTip(column, tip)
                    self.tree.addTopLevelItem(item)
                    self._items[row.id] = item
            finally:
                self.tree.blockSignals(previous)
        self._sync_selection()

    def _sync_selection(self, *_):
        selected = set(self.controller.selection_in(self.menu_id)) if self.menu_id else set()
        previous = self.tree.blockSignals(True)
        visible = 0
        hidden_selected = 0
        try:
            for row in self._rows:
                item = self._items[row.id]
                show = row.matches(self.search.text(), item.text(0), item.text(1), item.text(2))
                item.setHidden(not show)
                item.setSelected(row.id in selected)
                visible += int(show)
                hidden_selected += int(not show and row.id in selected)
        finally:
            self.tree.blockSignals(previous)
        self.summary.setText(self.t('m2a_summary', visible=visible, total=len(self._rows),
                                    selected=len(selected), hidden=hidden_selected))
        if hidden_selected:
            self.summary.setText(self.summary.text() + '\n' + self.t('m2a_hidden_warning'))
        self.btn_all.setEnabled(visible > 0)
        self.btn_duplicate.setEnabled(bool(selected) and not hidden_selected)

    def _selection_from_tree(self):
        if not self.menu_id:
            return
        # A deliberate list selection replaces the controller selection with visible rows.
        ids = [row.id for row in self._rows
               if not self._items[row.id].isHidden() and self._items[row.id].isSelected()]
        current = self.tree.currentItem()
        primary = current.data(0, Qt.UserRole) if current else None
        self.controller.select_buttons(self.menu_id, ids, primary=primary)
        self._sync_selection()

    def _select_visible(self):
        ids = [row.id for row in self._rows if not self._items[row.id].isHidden()]
        self.controller.select_buttons(self.menu_id, ids)
        self._sync_selection()

    def _duplicate(self):
        if self.menu_id and self.btn_duplicate.isEnabled():
            self.controller.duplicate_selection(self.menu_id)
