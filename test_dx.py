"""Offline regression tests for the optional DX puzzles."""
from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dx.fixtures import TURN
import puzzles
import replay
import run
from test_player import answer, tool_call
import verifier


class DXTests(unittest.TestCase):
    def test_worlds_reference_lines_and_feedback(self):
        ids = tuple(f'DX{i:02d}' for i in range(1, 11))
        self.assertEqual(puzzles.DX_IDS, ids)
        self.assertTrue(set(ids).isdisjoint(puzzles.PUZZLE_IDS + puzzles.HISTORY_IDS))
        proof = verifier.verify_all(puzzles.DX_IDS)
        self.assertTrue(proof['passed'], proof)
        self.assertEqual(set(proof['puzzles']), set(ids))
        for pid, worlds in zip(ids, (2, 2, 4, 2, 4, 2, 2, 4, 4, 4)):
            with self.subTest(puzzle=pid):
                row = proof['puzzles'][pid]
                self.assertEqual(row['world_count'], worlds)
                self.assertGreater(row['public_fork_count'], 0)
                self.assertEqual(set(row['reference_trace_lengths']), set(puzzles.branch_ids(pid)))
                controls = row['negative_controls']
                self.assertTrue(controls['reference_requires_feedback']['passed'])
                if pid in ('DX01', 'DX02', 'DX03'):
                    self.assertTrue(controls['adaptive_required']['passed'])
                    self.assertGreater(controls['adaptive_required']['exhaustive_nodes'], 0)
                else:
                    self.assertNotIn('adaptive_required', controls)
                game = puzzles.make_game(pid)
                turns = [e['turn'] for e in game.history]
                self.assertEqual(turns, sorted(turns))
                self.assertLessEqual(max(turns), game.turn)

    def test_incomplete_or_invalid_worlds_are_rejected(self):
        p = puzzles.get_puzzle('DX03')
        first, *others = p.worlds
        changed = replace(first, next_play_order=first.next_play_order + 1)
        for worlds, error in [(p.worlds[:-1], 'hidden order'),
                              ((changed, *others), 'variation'),
                              ((first, first, *others), 'Duplicate physical')]:
            with self.subTest(error=error), patch.dict(puzzles.PUZZLES, {p.id: replace(p, worlds=worlds)}):
                with self.assertRaisesRegex(verifier.VerificationError, error):
                    verifier.verify_puzzle(p.id)

    def test_winning_without_using_feedback_is_rejected(self):
        p = puzzles.get_puzzle('DX01')
        # At 2 HP, Arcane Shot wins both worlds even if a draw reveals the order.
        worlds = tuple(replace(w, enemy_health=2) for w in p.worlds)
        for draw_first, error in [(False, 'public fork'), (True, 'trace wins')]:
            def policy(obs, helper):
                if draw_first and obs['power_available']:
                    return 'power -> f2'
                return 'play h0 Arcane Shot -> enemy hero'

            changed = replace(p, worlds=worlds, reference_policy=policy, negative_controls={})
            with self.subTest(draw_first=draw_first), patch.dict(puzzles.PUZZLES, {p.id: changed}):
                with self.assertRaisesRegex(verifier.VerificationError, error):
                    verifier.verify_puzzle(p.id)

    def test_selection_is_opt_in(self):
        self.assertEqual(puzzles.PUZZLE_IDS, tuple(f'h{i:02d}' for i in range(1, 10)))
        with redirect_stdout(io.StringIO()), patch.object(run, 'run', return_value={}) as invoke:
            run.main(['--out', 'unused'])
            self.assertEqual(tuple(invoke.call_args.args[1]), puzzles.PUZZLE_IDS)
        for flags, ids in [([], puzzles.PUZZLE_IDS), (['--history'], puzzles.HISTORY_IDS),
                           (['--dx'], puzzles.DX_IDS), (['--maxlethal'], puzzles.MAXLETHAL_IDS),
                           (['--hard'], puzzles.HARD_IDS)]:
            with redirect_stdout(io.StringIO()) as output, patch.object(verifier, 'verify_puzzle', return_value={'passed': True}):
                self.assertEqual(verifier.main(flags), 0)
                self.assertEqual(set(json.loads(output.getvalue())['puzzles']), set(ids))

    def test_runner_shares_requests_until_draw_and_replays(self):
        def provider(messages, **kwargs):
            history = tool_call('view_history', {'turn': TURN}, id='history')
            if len(messages) == 2:
                return answer([tool_call('view_board'), history])
            reply = json.loads(messages[-2]['content'])
            events = json.loads(messages[-1]['content'])
            move = puzzles.get_puzzle('DX01').reference_policy(reply.get('board', reply), lambda name, args: events)
            return answer([tool_call('act', {'move': move}), history])

        with tempfile.TemporaryDirectory() as tmp, patch.object(run.provider, 'complete', side_effect=provider):
            out = Path(tmp) / 'run'
            with redirect_stdout(io.StringIO()):
                run.main(['--out', str(out), '--puzzles', 'DX01'])
            result = replay.verify_run(out)
            self.assertEqual(result['summary']['overall']['outcome_counts'], {'win': 2})
            # Shared inspection and draw, then two and four separate moves.
            self.assertEqual((result['trace_count'], result['request_count']), (2, 8))


if __name__ == '__main__':
    unittest.main()
