"""Memory reductions retain eager RNG forks and exhaustive navigation results."""
import random
import unittest
from collections import deque
from unittest.mock import patch
from modules.bdsim.hdmv import Machine
from modules.bdsim.explore import explore, _enqueue
import tests.test_bdsim_limits as limits

class SimulatorMemoryTests(unittest.TestCase):
    def test_deferred_nested_forks_match_eager_random_sequences(self):
        machine=Machine([],0,seed=123)
        eager=random.Random(123)
        for _ in range(20):
            child=machine.copy(); reference=random.Random(eager.random())
            self.assertIsNone(child._rng.value)
            self.assertEqual(child._rng.randint(1,65535),reference.randint(1,65535))
            grandchild=child.copy(); nested=random.Random(reference.random())
            self.assertIsNone(grandchild._rng.value)
            self.assertEqual([grandchild._rng.randint(1,127) for _ in range(10)],
                             [nested.randint(1,127) for _ in range(10)])
            self.assertEqual(child._rng.random(),reference.random())
        self.assertEqual(machine._rng.random(),eager.random())

    def test_compact_logs_preserve_all_states_paths_and_dead_end_diagnostics(self):
        from modules.bdsim.player import STATE_STOPPED
        class Logged(limits.TreePlayer):
            depth=3
            def copy(self):
                child=super().copy();child.machine.log=list(self.machine.log);return child
            def activate_button(self,button):
                super().activate_button(button)
                self.machine.log.extend(['old command',f'last command {self.node}'])
                if self.level==self.depth:self.state=STATE_STOPPED
        def original_enqueue(player,path,visited,queue,max_states):
            snap=player.snapshot()
            if snap not in visited:
                if len(visited)>=max_states:return False
                visited.add(snap);queue.append((player,path))
            return True
        disc=limits.ExplorationLimitTests().disc()
        with patch('modules.bdsim.explore.Player',Logged):
            compact=explore(disc)
            with patch('modules.bdsim.explore._enqueue',original_enqueue):full=explore(disc)
        self.assertEqual(compact.states,full.states)
        self.assertEqual(compact.pages_reached,full.pages_reached)
        self.assertEqual(compact.truncated,full.truncated)
        self.assertEqual([(x.code,x.text,x.path) for x in compact.findings],
                         [(x.code,x.text,x.path) for x in full.findings])

if __name__=='__main__':unittest.main()
