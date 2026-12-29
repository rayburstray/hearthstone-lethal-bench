"""Exact maximin damage for the MH fixtures.

Here each secret either reveals itself or has no effect. There are no cards
that check enemy Health/Armor or heal the enemy. A large Armor reserve lets us
measure damage without terminating early. The value of a move is the minimum
over public replies of immediate damage plus the best guaranteed follow-up.
Stopping at zero extra damage is always valid for this calculation because a
real game ends as soon as the target has been reached.
"""
import sys
import json
from dataclasses import replace
from engine import legal_moves, step
from . import CS, ME, SB, V, worlds


def solve(pid):
    roots = worlds(pid, 1000)
    for g in roots:
        if g.deck or len(g.secrets) != 1 or g.secrets[0] not in (CS, SB, V, ME):
            raise ValueError('Unsupported deck or secret')
        if any(int(e['id'][1:]) >= g.next_id for e in g.history if 'id' in e):
            raise ValueError('History contains reserved future IDs')
    memo = {}
    scores = {}

    def visit(group, root=False):
        g = group[0]
        # Single secret. All unrevealed outcomes share the same physical board.
        key = (g.mana, g.power_available, g.friendly, g.enemy, g.hand,
               tuple(t.secrets for t in group), g.minions_died_this_turn,
               g.echo_rune_active, g.next_id, g.next_play_order, g.hero_health, g.fatigue)
        if key in memo:
            return memo[key]
        best, paths = 0, ((),) * len(group)
        for move in legal_moves(g):
            if move == 'end turn':
                continue
            branches = {}
            for idx, state in enumerate(group):
                child = step(state, move)
                if child.outcome != 'ongoing' or child.enemy_health != 30:
                    raise ValueError('Unexpected terminal state')
                # Reveals identify the secret. Absent a reveal, no secret acted.
                branch = idx if not child.secrets else None
                branches.setdefault(branch, []).append((idx, replace(child, history=())))
            value = 1000
            lines = [None] * len(group)
            for children in branches.values():
                sub, tails = visit(tuple(child for _, child in children))
                value = min(value, g.enemy_armor - children[0][1].enemy_armor + sub)
                # Further branches can only lower this move’s guarantee.
                # Evaluate all branches at the root to certify even losing moves.
                if value <= best and not root:
                    break
                for (idx, _), tail in zip(children, tails):
                    lines[idx] = (move,) + tail
            if root:
                scores[move] = value
            if value > best:
                best, paths = value, tuple(lines)
        memo[key] = best, paths
        return memo[key]

    hp, paths = visit(tuple(replace(g, history=()) for g in roots), True)
    states = len(memo)
    memo.clear()
    return dict(hp=hp, paths=[list(line) for line in paths], states=states, scores=scores)


if __name__ == '__main__':
    print(json.dumps(solve(sys.argv[1]), indent=2))
