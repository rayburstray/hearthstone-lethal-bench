"""Fast checks on MH certificates. Run verifier.py --hard for a fresh search."""
import unittest

from engine import legal_moves
from maxlethal import hard
from puzzles import CHALLENGE_IDS, HARD_IDS, PUZZLE_IDS, MAXLETHAL_IDS, get_puzzle
from verifier import verify_initial, run_policy
from maxlethal.hard.score import score
from unittest.mock import patch


class HardTests(unittest.TestCase):
    def test_suite(self):
        self.assertEqual(HARD_IDS, tuple(f'MH{i:02d}' for i in range(1, 10)))
        self.assertTrue(set(HARD_IDS).isdisjoint(PUZZLE_IDS + MAXLETHAL_IDS))
        for pid in HARD_IDS:
            with self.subTest(pid=pid):
                p = get_puzzle(pid)
                verify_initial(p, p.worlds)
                proof = hard.certificate(pid)
                scores = proof['scores']
                self.assertEqual(set(scores), set(legal_moves(p.worlds[0])) - {'end turn'})
                self.assertEqual(max(scores.values()), proof['hp'])
                self.assertLess(min(scores.values()), proof['hp'])
                self.assertEqual(tuple(g.secrets for g in p.worlds), tuple((s,) for s in p.secret_pool))
                decisions = {}
                for g in p.worlds:
                    self.assertEqual(g.enemy_health + g.enemy_armor, proof['hp'])
                    self.assertEqual(g.deck, ())
                    final, trace, _ = run_policy(p, g, decisions)
                    self.assertEqual(final.outcome, 'win')
                    self.assertEqual(scores[trace[0]], proof['hp'])

    def test_challenge(self):
        self.assertEqual(CHALLENGE_IDS, ('MH01', 'MT02', 'MT03', 'MH04', 'MH05', 'MH06', 'MT07', 'MT08', 'MT09'))
        for pid in CHALLENGE_IDS:
            if pid.startswith('MT'):
                p = get_puzzle(pid)
                verify_initial(p, p.worlds)
                decisions = {}
                for g in p.worlds:
                    self.assertEqual(len(g.hand), 10)
                    self.assertEqual(run_policy(p, g, decisions)[0].outcome, 'win')

    @patch('maxlethal.hard.score.verify_run')
    @patch('pathlib.Path.is_file', return_value=True)
    def test_threshold(self, _, replay):
        results = {}
        replay.return_value = {'summary': {'puzzles': results}}
        with self.assertRaisesRegex(ValueError, 'Missing'):
            score('.')
        for i, pid in enumerate(HARD_IDS):
            results[pid] = dict(world_count=3, all_won=i >= 3, outcome_counts={'win': 2, 'loss': 1} if i < 3 else {'win': 3})
        self.assertTrue(score('.')['above_30_percent'])
        results['MH03'] = dict(world_count=3, all_won=True, outcome_counts={'win': 3})
        self.assertFalse(score('.')['above_30_percent'])
        results['MH01']['outcome_counts'] = {'provider_error': 3}
        with self.assertRaisesRegex(ValueError, 'provider error'):
            score('.')
