"""Multi-title navigation generator. No media is copied or transcoded."""
from core.disc_model import MenuNode, MenuButton, new_id
from core.disc_edit import new_menu_style
from core.menu_layout import place_new
from core.studio_pro import apply_preset


def create_playlist(project, parent_id, film_ids, mode='chain'):
    parent = project.menu(parent_id)
    ids = list(film_ids)
    if not parent or not 1 <= len(ids) <= 120 or len(set(ids)) != len(ids):
        raise ValueError('Select a menu and 1–120 distinct titles.')
    films = [project.film(i) for i in ids]
    if any(f is None for f in films):
        raise ValueError('Unknown title.')
    if mode not in ('chain', 'single', 'repeat'):
        raise ValueError('Unknown playback mode.')
    if any(f.end_target not in (None, parent_id) for f in films):
        raise ValueError('Selected titles already have custom end links. Clear them explicitly first.')
    if any(m.name.startswith('Playlist Selection ') for m in project.menus):
        raise ValueError('A generated playlist already exists. Remove it explicitly before creating another.')
    if mode == 'repeat' and len(ids) == 1:
        raise ValueError('Repeat playlist needs at least two titles.')
    def button(label, target):
        return MenuButton(new_id('btn'), label=label, target=target)
    pages = [MenuNode(new_id('menu'), name=f'Playlist Selection {i+1}', button_style=new_menu_style())
             for i in range((len(ids)+5)//6)]
    for i, page in enumerate(pages):
        page.buttons = [button(f'{j+1:02d}  {films[j].name}', ids[j]) for j in range(i*6,min((i+1)*6,len(ids)))]
        if i: page.buttons.append(button('Previous', pages[i-1].id))
        if i+1<len(pages): page.buttons.append(button('Next', pages[i+1].id))
        page.buttons.append(button('Return', parent.id))
        project.menus.append(page)
        apply_preset(project,page.id,'Concert Amber','grid')
        x,y=project.view.node_positions.get(parent.id,[0,0]); project.view.node_positions[page.id]=[x+420,y+220*i]
    for f, target in zip(films, (ids[1:]+[ids[0] if mode=='repeat' else parent_id])):
        f.end_target=parent_id if mode=='single' else target
    links=[button('Song Selection',pages[0].id)]
    if mode!='single': links.insert(0,button('Play All' if mode=='chain' else 'Repeat Playlist',ids[0]))
    for b in links:
        place_new(parent,b); parent.buttons.append(b)
    return [p.id for p in pages]
