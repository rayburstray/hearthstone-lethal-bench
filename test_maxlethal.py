"""Regression tests for the optional exact-lethal suite."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine import board
import maxlethal
from maxlethal import fixtures, validation
from player import execute_tool
import puzzles
import replay
import run
from test_player import answer, tool_call
import verifier

# Single determined world: (effective enemy Health, winning lines, shortest line).
SINGLE = {
    'MX01': (29, 3, 6), 'MX03': (17, 24, 5), 'MX05': (14, 104, 8),
    'MX07': (15, 16, 5), 'MX08': (4, 240, 6), 'MX09': (11, 120, 6),
}
# Secret two-world puzzles: guaranteed effective Health and per-world ceilings.
SECRET = {
    'MX02': (31, {'Counterspell': 33, 'Null Ward': 33}),
    'MX04': (49, {'Counterspell': 49, 'Null Ward': 53}),
    'MX06': (32, {'Counterspell': 35, 'Null Ward': 33}),
}


class MaxLethalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.certificates = {pid: verifier.verify_puzzle(pid) for pid in maxlethal.CASES}

    def test_puzzle_registry_and_certificates(self):
        expected = {**SINGLE, **SECRET}
        self.assertEqual(puzzles.MAXLETHAL_IDS, tuple(f'MX{i:02d}' for i in range(1, 10)))
        self.assertEqual(set(puzzles.MAXLETHAL_IDS), set(expected))
        self.assertTrue(set(expected).isdisjoint(puzzles.PUZZLE_IDS + puzzles.HISTORY_IDS))
        # The default certificate and baseline denominators are untouched.
        self.assertEqual(puzzles.PUZZLE_IDS, tuple(f'h{i:02d}' for i in range(1, 10)))
        for pid in SINGLE:
            with self.subTest(puzzle=pid):
                self.assert_single(pid)
        for pid in SECRET:
            with self.subTest(puzzle=pid):
                self.assert_secret(pid)

    def assert_single(self, pid):
        health, lines, shortest = SINGLE[pid]
        game, = puzzles.get_puzzle(pid).worlds
        self.assertEqual((game.secrets, game.deck, game.secret_pool), ((), (), ()))
        self.assertEqual((game.enemy_armor, game.enemy_health), (0, health))
        self.assertEqual(self.certificates[pid]['negative_controls'], {
            'slack_zero': {'passed': True, 'ceiling': health, 'winning_lines': lines,
                           'shortest_line': shortest},
            'every_card_required': {'passed': True, 'cards': len(game.hand)},
            'natural_openers_doomed': {'passed': True, 'openers': len(fixtures.SPEC[pid]['openers'])}})
        steps = (self.certificates[pid]['min_reference_steps'], self.certificates[pid]['max_reference_steps'])
        self.assertEqual(steps, (shortest, shortest))

    def assert_secret(self, pid):
        guarantee, ceilings = SECRET[pid]
        worlds = puzzles.get_puzzle(pid).worlds
        spare = sorted(fixtures.SPEC[pid].get('spare', ()))
        self.assertEqual(len(worlds), 2)
        self.assertEqual(self.certificates[pid]['world_count'], 2)
        self.assertEqual(self.certificates[pid]['negative_controls'], {
            'adaptive_required': {'passed': True, 'guarantee': guarantee, 'per_world_ceiling': ceilings},
            'every_card_required': {'passed': True, 'cards': len(worlds[0].hand),
                                    'required': len(worlds[0].hand) - len(spare), 'spare': spare},
            'natural_openers_doomed': {'passed': True, 'openers': len(fixtures.SPEC[pid]['openers'])}})
        # The worlds differ only in the hidden secret; everything public is equal.
        self.assertEqual({w.secrets for w in worlds}, {('Counterspell',), ('Null Ward',)})
        self.assertEqual({w.secret_pool for w in worlds}, {('Counterspell', 'Null Ward')})
        self.assertEqual(len({verifier.canonical(verifier.public_observation(w)) for w in worlds}), 1)
        # Exhaustive: a strategy exists at the guarantee and none at one point more.
        self.assertIsNotNone(validation.adaptive_strategy(
            tuple(validation.at_effective(w, guarantee) for w in worlds)))
        self.assertIsNone(validation.adaptive_strategy(
            tuple(validation.at_effective(w, guarantee + 1) for w in worlds)))
        self.assertFalse(verifier._open_loop_exists(
            tuple(validation.at_effective(w, guarantee) for w in worlds), 500_000)[0])

    def test_one_more_enemy_health_loses_under_both_provers(self):
        # The repository prover issued the certificate; the memoized oracle must agree.
        for pid, (health, _, _) in SINGLE.items():
            game, = puzzles.get_puzzle(pid).worlds
            oracle = validation.Oracle(game)
            self.assertTrue(oracle.wins(game), pid)
            self.assertFalse(oracle.wins(replace(game, enemy_health=health + 1)), pid)
            self.assertEqual(validation.ceiling(game), health)
            self.assertFalse(validation._wins(replace(game, enemy_health=health + 1)), pid)
        for pid, (guarantee, _) in SECRET.items():
            worlds = puzzles.get_puzzle(pid).worlds
            oracle = validation.Oracle(worlds[0])
            for world in worlds:
                self.assertTrue(oracle.wins(world), pid)

    def test_history_is_the_only_record_of_entry_order(self):
        for pid in maxlethal.CASES:
            for world in puzzles.get_puzzle(pid).worlds:
                turns = [e['turn'] for e in world.history]
                self.assertEqual(turns, sorted(turns), pid)
                self.assertLessEqual(turns[-1], world.turn, pid)
                for side in ('friendly', 'enemy'):
                    minions = getattr(world, side)
                    entries = [e['id'] for e in world.history
                               if e['type'] == 'summon' and e.get('id') in {m.id for m in minions}]
                    self.assertEqual(entries, [m.id for m in sorted(minions, key=lambda m: m.play_order)], pid)
                drawn = Counter(e['card'] for e in world.history
                                if e['type'] == 'draw' and e.get('side') == 'friendly' and e.get('from_deck'))
                self.assertEqual(Counter(world.starting_deck), drawn, pid)

    def test_natural_openers_are_legal_and_doomed(self):
        for pid in SINGLE:
            game, = puzzles.get_puzzle(pid).worlds
            for script in fixtures.SPEC[pid]['openers']:
                with self.subTest(puzzle=pid, opener=script):
                    self.assertIsNotNone(validation.follows(game, script))
                    self.assertTrue(validation.doomed(game, script))
        for pid in SECRET:
            worlds = puzzles.get_puzzle(pid).worlds
            at = tuple(validation.at_effective(w, SECRET[pid][0]) for w in worlds)
            for script in fixtures.SPEC[pid]['openers']:
                with self.subTest(puzzle=pid, opener=script):
                    states = validation.follows_worlds(at, script)
                    self.assertIsNotNone(states)
                    self.assertIsNone(validation.adaptive_strategy(states))
        game, = puzzles.get_puzzle('MX01').worlds
        # A prefix of a certified line still wins; an illegal script is never an opener.
        self.assertFalse(validation.doomed(game, ('Inner Rage -> Grim Patron', 'attack Grim Patron -> enemy hero')))
        self.assertFalse(validation.doomed(game, ('No Such Card',)))

    def test_each_hand_card_is_indispensable(self):
        for pid in SINGLE:
            game, = puzzles.get_puzzle(pid).worlds
            for card in game.hand:
                with self.subTest(puzzle=pid, card=card.name):
                    self.assertFalse(validation._wins(validation.without(game, card)))
        for pid in SECRET:
            worlds = puzzles.get_puzzle(pid).worlds
            at = tuple(validation.at_effective(w, SECRET[pid][0]) for w in worlds)
            spare = set(fixtures.SPEC[pid].get('spare', ()))
            for card in at[0].hand:
                if card.name in spare:
                    with self.subTest(puzzle=pid, card=card.name):
                        stripped = tuple(validation.without(w, card) for w in at)
                        self.assertIsNotNone(validation.adaptive_strategy(stripped))
                    continue
                with self.subTest(puzzle=pid, card=card.name):
                    stripped = tuple(validation.without(w, card) for w in at)
                    self.assertIsNone(validation.adaptive_strategy(stripped))

    def test_readable_scripts_resolve_names_to_exact_moves(self):
        game, = puzzles.get_puzzle('MX01').worlds
        pyro = next(m['id'] for m in board(game)['friendly'] if m['name'] == 'Wild Pyromancer')
        patron = next(m['id'] for m in board(game)['friendly'] if m['name'] == 'Grim Patron')
        final, moves = validation.follows(game, ('attack Wild Pyromancer -> enemy hero', 'Inner Rage -> Grim Patron'))
        self.assertEqual(moves, (f'attack {pyro} -> enemy hero', f'play h29 Inner Rage -> {patron}'))
        self.assertEqual(final.enemy_health, 29 - 3)

    def test_public_tools_show_a_closed_world(self):
        game = puzzles.make_game('MX03')
        _, view = execute_tool(game, 'view_board', {})
        self.assertEqual((view['secret_count'], view['deck_size'], view['enemy_health']), (0, 0, 17))
        _, decklist = execute_tool(game, 'view_decklist', {})
        self.assertEqual((sum(decklist['starting_deck'].values()), decklist['enemy_secret_pool']), (6, []))
        _, rules = execute_tool(game, 'view_rules', {'topic': 'death_and_deathrattle'})
        self.assertIn('ascending original play_order', rules['text'])
        # A secret puzzle shows its two-world pool and one hidden secret.
        secret = puzzles.make_game('MX02')
        _, view = execute_tool(secret, 'view_board', {})
        _, decklist = execute_tool(secret, 'view_decklist', {})
        self.assertEqual((view['secret_count'], decklist['enemy_secret_pool']), (1, ['Counterspell', 'Null Ward']))
        system, user = run.initial_messages('MX03')
        self.assertEqual(user['content'], f'MX03: {maxlethal.BRIEFING}')
        self.assertIn('single determined world', user['content'])
        # The briefing is a brief; it embeds neither the board nor the legal moves.
        for key in ('hero_health', 'enemy_health', 'legal_moves":', '"friendly"', '"mana"'):
            self.assertNotIn(key, user['content'])

    def test_single_trace_per_puzzle_runs_and_replays(self):
        def provider(messages, tools, **kwargs):
            replies = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not replies:
                return answer([tool_call('view_board'), tool_call('view_history'),
                               tool_call('view_rules', {'topic': 'triggers_and_chains'})])
            # Three inspection replies come first; every act then returns the new board.
            obs = replies[0] if len(replies) == 3 else replies[-1]['board']
            move = puzzles.get_puzzle('MX01').reference_policy(obs, lambda name, args: replies[1])
            return answer([tool_call('act', {'move': move})])

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'run'
            summary = run.run(out, puzzles=('MX01',), complete_fn=provider)
            self.assertEqual(summary['puzzles']['MX01']['world_count'], 1)
            self.assertEqual(summary['overall']['outcome_counts'], {'win': 1})
            self.assertEqual([p.name for p in out.glob('*.jsonl')], ['MX01-w000.jsonl'])
            self.assertEqual(replay.verify_run(out)['trace_count'], 1)

    def test_secret_puzzle_runs_two_shared_branches_and_replays(self):
        def provider(messages, tools, **kwargs):
            replies = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            if not replies:
                return answer([tool_call('view_board'), tool_call('view_history')])
            obs = replies[0] if len(replies) == 2 else replies[-1]['board']
            events = list(replies[1]['events'])
            for reply in replies[2:]:
                events.extend(reply.get('events', []))
            history = {'total': len(events), 'returned': len(events), 'events': events}
            move = puzzles.get_puzzle('MX02').reference_policy(obs, lambda name, args: history)
            return answer([tool_call('act', {'move': move})])

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'run'
            summary = run.run(out, puzzles=('MX02',), complete_fn=provider)
            self.assertEqual(summary['puzzles']['MX02']['world_count'], 2)
            self.assertEqual(summary['overall']['outcome_counts'], {'win': 2})
            self.assertEqual(sorted(p.name for p in out.glob('*.jsonl')), ['MX02-w000.jsonl', 'MX02-w001.jsonl'])
            self.assertEqual(replay.verify_run(out)['trace_count'], 2)

    def test_cli_selects_each_suite_explicitly(self):
        for flag, selected in ((['--maxlethal'], puzzles.MAXLETHAL_IDS), (['--history'], puzzles.HISTORY_IDS),
                               ([], puzzles.PUZZLE_IDS)):
            with patch.object(verifier, 'verify_all', return_value={'passed': True, 'puzzles': {}}) as verify, \
                    patch('sys.stdout') as stdout:
                self.assertEqual(verifier.main(flag), 0)
            verify.assert_called_once_with(selected)


if __name__ == '__main__':
    unittest.main()
