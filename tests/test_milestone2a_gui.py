"""Qt integration tests, no real optical drive. Run directly with PYTHONPATH=."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['OPENBDAUTH_FAKE_BURNER'] = '1'
import unittest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from core.disc_edit import starter_project, add_nav_button
from gui.node_editor.controller import GraphController
from gui.studio.object_manager import ObjectManager

app = QApplication.instance() or QApplication([])


class ObjectGuiTests(unittest.TestCase):
    def setUp(self):
        self.controller = GraphController(starter_project())
        self.menu_id = self.controller.project.main_menu.id
        self.first = self.controller.project.main_menu.buttons[0].id
        self.second = add_nav_button(self.controller.project, self.menu_id, 'Extras').id
        self.panel = ObjectManager(self.controller)
        self.controller.changed.connect(self.refresh)
        self.controller.selection_changed.connect(self.refresh)
        self.controller.button_selected.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        self.panel.load_menu(self.controller.project, self.controller.project.menu(self.menu_id))

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        self.controller.deleteLater()
        app.processEvents()

    def test_controller_selection_updates_list(self):
        self.controller.select_buttons(self.menu_id, [self.first, self.second])
        self.assertEqual({i.data(0, Qt.UserRole) for i in self.panel.tree.selectedItems()}, {self.first, self.second})
        self.panel.btn_menu.click()
        self.assertEqual(self.controller.selection_in(self.menu_id), [])

    def test_list_selection_updates_controller(self):
        self.panel._items[self.second].setSelected(True)
        self.assertEqual(self.controller.selection_in(self.menu_id), [self.second])
        self.assertEqual(self.controller.undo_stack.count(), 0)

    def test_filter_does_not_change_selection_and_select_shown(self):
        self.controller.select_buttons(self.menu_id, [self.first, self.second])
        self.panel.search.setText('extras')
        self.assertTrue(self.panel._items[self.first].isHidden())
        self.assertEqual(len(self.controller.selection_in(self.menu_id)), 2)
        self.assertFalse(self.panel.btn_duplicate.isEnabled())
        self.panel.btn_all.click()
        self.assertEqual(self.controller.selection_in(self.menu_id), [self.second])
        self.assertTrue(self.panel.btn_duplicate.isEnabled())

    def test_duplicate_undo_and_redo(self):
        self.controller.select_buttons(self.menu_id, [self.second])
        self.panel.btn_duplicate.click()
        self.assertEqual(self.panel.tree.topLevelItemCount(), 3)
        self.controller.undo_stack.undo()
        self.assertEqual(self.panel.tree.topLevelItemCount(), 2)
        self.controller.undo_stack.redo()
        self.assertEqual(self.panel.tree.topLevelItemCount(), 3)

    def test_rename_refresh(self):
        self.controller.rename_button(self.menu_id, self.second, 'Bonus')
        self.assertIn('Bonus', self.panel._items[self.second].text(0))


class InspectorIntegrationTests(unittest.TestCase):
    def test_list_inspector_and_canvas_share_selection(self):
        from gui.studio.main_window import StudioWindow
        win = StudioWindow(persist_layout=False)
        try:
            ctrl = win.controller
            menu = ctrl.project.main_menu
            button = menu.buttons[0]
            win.scene.select_node(menu.id)
            app.processEvents()
            page = win.inspector.menu_page
            panel = page.object_manager
            self.assertEqual(panel.menu_id, menu.id)
            panel._items[button.id].setSelected(True)
            app.processEvents()
            self.assertEqual(page.mode, 'button')
            self.assertEqual(win.viewer.menu_preview.selection, {button.id})
            panel.btn_menu.click()
            app.processEvents()
            self.assertEqual(page.mode, 'menu')
            self.assertEqual(win.viewer.menu_preview.selection, set())
        finally:
            win.controller.undo_stack.setClean()
            win.close()
            win.deleteLater()
            app.processEvents()


if __name__ == '__main__':
    unittest.main()
