"""Read-only projection of existing HDMV menu objects for the editor.

The list is in authored button order, not a new compositing/z-order model.
No fields are added to the project format and no export data is modified.
"""
from dataclasses import dataclass
from typing import Optional, Tuple

from core.disc_adapter import effective_background
from core.disc_model import BUTTON_NAV
from core.disc_rules import button_label, target_marker, has_target, resolve_content
from core.menu_design import start_button_id
from core.menu_layout import button_box


@dataclass(frozen=True)
class MenuObject:
    id: str
    label: str
    kind: str
    target: str
    missing_target: bool
    initial: bool
    geometry: Tuple[int, int, int, int]

    def matches(self, query: str, *extra: str) -> bool:
        text = ' '.join((self.label, self.kind, self.target, self.id, *extra)).casefold()
        return all(word in text for word in query.casefold().split())


@dataclass(frozen=True)
class BackgroundObjects:
    inherited: bool
    image: Optional[str]
    video: Optional[str]
    audio: Optional[str]


def objects_for(project, menu) -> Tuple[MenuObject, ...]:
    initial = start_button_id(project, menu)
    rows = []
    for button in menu.buttons:
        target = target_marker(project, menu, button)
        if button.kind == BUTTON_NAV:
            valid = project.node(button.target) is not None
        else:
            valid = has_target(project, menu, button)
            film, _ = resolve_content(project, menu, button)
            if film is not None:
                target = f'{target} · {film.name}'
        rows.append(MenuObject(button.id, button_label(project, menu, button), button.kind,
                               target, not valid, button.id == initial, button_box(menu, button)))
    return tuple(rows)


def background_for(project, menu) -> BackgroundObjects:
    main = project.main_menu
    inherited = main is not None and main.id != menu.id and not menu.background.is_set
    bg = effective_background(project, menu)
    return BackgroundObjects(inherited, bg.image, bg.video, bg.audio)
