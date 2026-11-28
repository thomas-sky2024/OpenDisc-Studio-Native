"""Bounded navigation exploration: large valid discs and late failures. GPL-3.0."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.disc_model import DiscProject, FilmNode, MenuNode, MenuButton, Background, Chapter, Track
from modules.sim_disc import build_simulation_disc
from modules.bdsim.disc import load_disc
from modules.bdsim.explore import explore, DEFAULT_MAX_STATES
from modules.bdsim.player import Finding, STATE_MENU


class TreePlayer:
    """Finite, shallow state space; a real exploration error is beyond 10k states."""
    depth = 4
    error_node = None
    def __init__(self, disc, tv_3d=True):
        self.disc=disc;self.node=0;self.level=0;self.state=STATE_MENU
        self.playlist_id=0;self.page_id=0;self.findings=[];self.playback_log=[]
        self.machine=SimpleNamespace(suspended=None,log=[])
    def insert_disc(self): pass
    def snapshot(self): return self.node
    def copy(self):
        child=type(self)(self.disc);child.node=self.node;child.level=self.level;child.page_id=self.page_id
        return child
    def valid_buttons(self):
        return [SimpleNamespace(button_id=i,commands=[]) for i in range(1,14)] if self.level<self.depth else []
    def activate_button(self, button):
        self.node=self.node*13+button;self.level+=1;self.page_id=self.node
        if self.node==self.error_node:self.findings.append(Finding('fehler','late_navigation_error','Invalid navigation reached after 10k states'))
    def playlist_end(self): pass


class ExplorationLimitTests(unittest.TestCase):
    def disc(self):
        return SimpleNamespace(read_problems=[],compositions={},movie_objects=[],playlists={},index=SimpleNamespace(titles=[]))
    def test_exact_budget_completed_graph_is_not_truncated(self):
        class Single(TreePlayer): depth=0
        with patch('modules.bdsim.explore.Player',Single):
            report=explore(self.disc(),max_states=1)
        self.assertTrue(report.ok);self.assertFalse(report.truncated);self.assertEqual(report.states,1)
    def test_limit_is_strict_and_unfinished_verification_stays_truncated(self):
        with patch('modules.bdsim.explore.Player',TreePlayer):
            report=explore(self.disc(),max_states=10000)
        self.assertTrue(report.truncated);self.assertEqual(report.states,10000)
    def test_late_navigation_error_is_not_hidden_by_larger_default(self):
        class Invalid(TreePlayer): error_node=15001
        with patch('modules.bdsim.explore.Player',Invalid):
            short=explore(self.disc(),max_states=10000)
            full=explore(self.disc())
        self.assertTrue(short.truncated);self.assertEqual(short.count('fehler'),0)
        self.assertFalse(full.truncated);self.assertFalse(full.ok)
        self.assertTrue(any(f.code=='late_navigation_error' for f in full.findings))
        self.assertEqual(full.states,30941);self.assertEqual(full.max_states,DEFAULT_MAX_STATES)
    def test_invalid_budgets_are_rejected(self):
        for budget in (0,-1,True,1.5):
            with self.subTest(budget=budget),self.assertRaises(ValueError):explore(self.disc(),max_states=budget)
    def test_19_chapter_two_audio_one_subtitle_disc_finishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            film=FilmNode('film','Film',is_main=True,video_base='film.264',fps=24,
                audio_tracks=[Track('a1','a1.ac3','eng'),Track('a2','a2.ac3','vie')],
                subtitle_tracks=[Track('s1','s1.sup','vie')],
                chapters=[Chapter('c'+str(i),f'00:{i:02d}:00.000',f'Chapter {i+1}') for i in range(19)],end_target='main')
            main=MenuNode('main',name='Main',background=Background(image='main.png'),buttons=[
                MenuButton('play',label='Play',target='film',position=[120,200]),
                MenuButton('chapters',label='Chapters',target='chapters',position=[120,400]),
                MenuButton('tracks',label='Tracks',target='tracks',position=[120,600])])
            chapters=MenuNode('chapters',name='Chapters',background=Background(image='chapters.png'),buttons=[
                MenuButton('c'+str(i),kind='chapter',label=f'Chapter {i+1}',film_id='film',content_ref='c'+str(i),position=[100+(i%4)*420,100+(i//4)*150],size=[380,90]) for i in range(19)])
            chapters.buttons.append(MenuButton('back',label='Back',target='main',position=[1360,700],size=[380,90]))
            tracks=MenuNode('tracks',name='Tracks',background=Background(image='tracks.png'),buttons=[
                MenuButton('a1',kind='audio',film_id='film',content_ref='a1',position=[120,150]),
                MenuButton('a2',kind='audio',film_id='film',content_ref='a2',position=[120,300]),
                MenuButton('s1',kind='subtitle',film_id='film',content_ref='s1',position=[120,450]),
                MenuButton('off',kind='subtitle',film_id='film',content_ref='off',position=[120,600]),
                MenuButton('back',label='Back',target='main',position=[120,800])])
            project=DiscProject(films=[film],menus=[main,chapters,tracks],start_target='main')
            build_simulation_disc(project,tmp)
            disc=load_disc(tmp)
            short=explore(disc,max_states=10000);full=explore(disc)
            self.assertTrue(short.truncated)
            self.assertTrue(full.ok);self.assertFalse(full.truncated)
            self.assertGreater(full.states,10000);self.assertEqual(full.titles_reached,{1})
            self.assertEqual(len(full.pages_reached),3)


if __name__=='__main__':unittest.main()
