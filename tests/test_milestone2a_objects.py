"""Qt-free tests for the menu objects projection."""
import unittest
from copy import deepcopy
from core.disc_edit import starter_project, add_menu, add_nav_button, add_button
from core.disc_model import MenuButton, Background, Chapter, BUTTON_CHAPTER, BUTTON_SUBTITLE, SUBTITLE_OFF
from core.menu_objects import objects_for, background_for
from core.menu_layout import button_box


class ObjectTests(unittest.TestCase):
    def setUp(self):
        self.project = starter_project()
        self.menu = self.project.main_menu
        self.film = self.project.films[0]

    def test_list_is_readonly_and_keeps_order(self):
        add_nav_button(self.project, self.menu.id, 'Extras')
        before = deepcopy(self.project.to_dict())
        rows = objects_for(self.project, self.menu)
        self.assertEqual([r.id for r in rows], [b.id for b in self.menu.buttons])
        self.assertEqual(before, self.project.to_dict())

    def test_navigation_targets(self):
        missing = add_nav_button(self.project, self.menu.id, 'Missing', 'not-found')
        rows = {r.id: r for r in objects_for(self.project, self.menu)}
        self.assertTrue(rows[missing.id].missing_target)
        self.assertFalse(rows[self.menu.buttons[0].id].missing_target)
        self.assertIn(self.film.name, rows[self.menu.buttons[0].id].target)

    def test_default_focus(self):
        b = add_nav_button(self.project, self.menu.id, 'Extras', self.film.id)
        self.menu.default_button_id = b.id
        self.assertEqual([r.id for r in objects_for(self.project, self.menu) if r.initial], [b.id])

    def test_geometry(self):
        button = self.menu.buttons[0]
        button.position = [123, 456]
        button.size = [333, 55]
        self.assertEqual(objects_for(self.project, self.menu)[0].geometry, button_box(self.menu, button))

    def test_search(self):
        b = add_nav_button(self.project, self.menu.id, 'Hòa Nhạc', self.film.id)
        row = next(r for r in objects_for(self.project, self.menu) if r.id == b.id)
        self.assertTrue(row.matches('HÒA nav'))
        self.assertTrue(row.matches('navigation', 'Navigation'))
        self.assertFalse(row.matches('missing'))
        self.assertTrue(row.matches('   '))

    def test_content_target(self):
        self.film.chapters = [Chapter('ch1', '00:00:00.000', 'Opening')]
        b = add_button(self.menu, MenuButton('chapter', kind=BUTTON_CHAPTER, film_id=self.film.id, content_ref='ch1'))
        row = next(r for r in objects_for(self.project, self.menu) if r.id == b.id)
        self.assertEqual(row.label, 'Opening')
        self.assertIn(self.film.name, row.target)
        self.assertFalse(row.missing_target)
        b.content_ref = 'deleted'
        self.assertTrue(next(r for r in objects_for(self.project, self.menu) if r.id == b.id).missing_target)

    def test_subtitle_off_is_valid(self):
        b = add_button(self.menu, MenuButton('off', kind=BUTTON_SUBTITLE, film_id=self.film.id, content_ref=SUBTITLE_OFF))
        self.assertFalse(next(r for r in objects_for(self.project, self.menu) if r.id == b.id).missing_target)

    def test_background_inheritance(self):
        self.menu.background = Background(image='master.png', audio='master.wav')
        sub = add_menu(self.project, 'Sub', (0, 0))
        bg = background_for(self.project, sub)
        self.assertTrue(bg.inherited)
        self.assertEqual((bg.image, bg.audio), ('master.png', 'master.wav'))
        sub.background = Background(video='local.264')
        bg = background_for(self.project, sub)
        self.assertFalse(bg.inherited)
        self.assertEqual((bg.video, bg.audio), ('local.264', None))
        self.assertFalse(background_for(self.project, self.menu).inherited)

    def test_empty_menu(self):
        self.menu.buttons.clear()
        self.assertEqual(objects_for(self.project, self.menu), ())


if __name__ == '__main__':
    unittest.main()
