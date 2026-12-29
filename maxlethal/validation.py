"""Exhaustive proofs for the MX puzzles: zero slack, indispensable cards, doomed openers.

A single-world puzzle hides nothing but entry order, which public history
records, so its enemy's effective Health equals the greatest damage any legal
line can deal. A secret puzzle has two worlds that differ only in the hidden
secret; its enemy's effective Health equals the greatest damage any adaptive
strategy can guarantee, and no fixed sequence wins both worlds.

All "can this still win" questions for single worlds and fixed sequences are
answered by the repository's open-loop prover, which merges equivalent states,
prunes only by admissible bounds and refuses a verdict when its node budget
runs out. The memoized searches below only count lines and test whether an
adaptive strategy exists; a test requires them to agree with the prover.
"""
from dataclasses import replace
import json
import re

from engine import board, legal_moves, step

NODES = 500_000
_SCRIPT = re.compile(r"^(?P<name>[^@>]+?)(?: @ (?P<pos>\d+))?(?: -> (?P<target>.+))?$")


def _effective(game):
    return game.enemy_health + game.enemy_armor


def at_effective(game, effective):
    """The same board with enemy Health capped at 30 and the rest as Armor."""
    health = min(effective, 30)
    return replace(game, enemy_health=health, enemy_armor=effective - health)


def _wins(game):
    """The repository prover's answer: does some legal line win from here?"""
    from verifier import _open_loop_exists
    return _open_loop_exists((game,), NODES)[0]


def ceiling(game, high=60):
    """Greatest enemy effective Health from which some line still wins.

    A line that wins at one Health wins at every lower one, because every
    transition before the win is identical, so bisection is exact.
    """
    from verifier import require
    require(game.enemy_armor <= 0 or game.enemy_health == 30,
            'Armor may only represent effective Health above the 30-Health cap.')
    if not _wins(at_effective(game, 1)):
        return 0
    low = 1
    while low < high:
        mid = (low + high + 1) // 2
        if _wins(at_effective(game, mid)):
            low = mid
        else:
            high = mid - 1
    return low


class Oracle:
    """Winnability of every reachable state, remembered across questions.

    This is the prover's decision for one world, minus its budget and resource
    bookkeeping, with the same admissible bound. It exists so that counting
    winning lines does not restart a search at every step.
    """

    def __init__(self, root):
        from verifier import _position_independent
        self.positions = _position_independent((root,))
        self.memo = {}

    def wins(self, game):
        from verifier import _combined_upper_bound, _proof_state, _state_key
        if game.outcome == 'win':
            return True
        if game.outcome == 'loss':
            return False
        state = _proof_state(game, self.positions)
        key = _state_key(state)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = False  # Cards and attacks are only spent, so no state recurs within a line.
        answer = _combined_upper_bound(state) >= state.enemy_health + state.enemy_armor and any(
            move != 'end turn' and self.wins(step(state, move)) for move in sorted(legal_moves(state)))
        self.memo[key] = answer
        return answer


def _gap(move):
    return move.split(' @ ', 1)[1].split(' -> ', 1)[0] if ' @ ' in move else None


def winning_lines(game, cap=200_000):
    """Every line that wins from here, shortest first, each as exact legal moves.

    Only moves whose result can still win are expanded, so the count is exact
    even though equivalent states were merged while deciding. When insertion
    gaps are provably equivalent, only gap 0 is listed, as in the prover.
    """
    from verifier import VerificationError
    oracle = Oracle(game)
    lines = []

    def walk(g, path):
        if g.outcome == 'win':
            lines.append(tuple(path))
            return
        if len(lines) >= cap:
            raise VerificationError('Too many winning lines to enumerate; no proof issued.')
        for move in sorted(legal_moves(g)):
            if move == 'end turn' or oracle.positions and _gap(move) not in (None, '0'):
                continue
            child = step(g, move)
            if oracle.wins(child):
                path.append(move)
                walk(child, path)
                path.pop()

    walk(game, [])
    return sorted(lines, key=lambda line: (len(line), line))


def _observation(parent, child):
    """The act reply an agent sees: the new public events and the new board."""
    delta = [dict(e) for e in child.history[len(parent.history):]]
    return json.dumps({'events': delta, 'board': board(child)}, sort_keys=True, ensure_ascii=False)


def adaptive_strategy(worlds, cap=200_000):
    """A winning strategy over the consistent worlds, or None if none exists.

    The search state is the set of worlds still possible under the observations
    so far. A move must be legal in every one of them; the reply then splits
    the set into groups that share the same new events and board. Admissible
    bounds from the repository prover prune worlds that can no longer win.
    """
    from verifier import VerificationError, _combined_upper_bound, _position_independent, _proof_state, _state_key
    worlds = tuple(worlds)
    positions = _position_independent(worlds)
    memo = {}
    steps_seen = [0]

    def solve(states):
        if all(g.outcome == 'win' for g in states):
            return {}
        if any(g.outcome == 'loss' for g in states):
            return None
        active = tuple(g for g in states if g.outcome == 'ongoing')
        if any(_combined_upper_bound(g) < g.enemy_health + g.enemy_armor for g in active):
            return None
        key = tuple(sorted(_state_key(_proof_state(g, positions)) for g in active))
        if key in memo:
            return memo[key]
        memo[key] = None
        steps_seen[0] += 1
        if steps_seen[0] > cap:
            raise VerificationError('Adaptive search exceeded its state budget; no proof issued.')
        common = None
        for g in active:
            moves = set(legal_moves(g)) - {'end turn'}
            common = moves if common is None else common & moves
        for move in sorted(common):
            children = [step(g, move) for g in active]
            groups = {}
            for parent, child in zip(active, children):
                groups.setdefault(_observation(parent, child), []).append(child)
            subtrees = {}
            ok = True
            for obs, group in groups.items():
                if all(g.outcome == 'win' for g in group):
                    continue
                sub = solve(tuple(group))
                if sub is None:
                    ok = False
                    break
                subtrees[obs] = sub
            if ok:
                answer = (move, subtrees)
                memo[key] = answer
                return answer
        return None

    return solve(worlds)


def _entity(game, token):
    """An exact id, or the first friendly then enemy minion carrying that name."""
    if re.fullmatch(r'[fe]\d+', token):
        return token
    for side in (game.friendly, game.enemy):
        found = next((m for m in side if m.name == token), None)
        if found:
            return found.id
    return token


def _resolve(game, item):
    if item.startswith('attack '):
        attacker, _, target = item[len('attack '):].partition(' -> ')
        return f'attack {_entity(game, attacker.strip())} -> {_entity(game, target.strip())}'
    if item.startswith('power'):
        _, _, target = item.partition(' -> ')
        return item if not target else f'power -> {_entity(game, target.strip())}'
    part = _SCRIPT.match(item)
    if not part:
        return None
    suffix = f" @ {part['pos']}" if part['pos'] else ''
    suffix += f" -> {_entity(game, part['target'])}" if part['target'] else ''
    return next((m for m in legal_moves(game)
                 if m.startswith('play ') and m.endswith(' ' + part['name'] + suffix)), None)


def follows(game, script):
    """Play a readable script and return its final game and exact legal moves.

    `Name`, `Name @ pos` and `Name -> target` play the first matching hand
    card. `attack Name -> target` and `power -> target` are resolved the same
    way; a target may be an exact id or a minion name. None as soon as a step
    is illegal.
    """
    moves = []
    for item in script:
        move = _resolve(game, item)
        if move is None or move not in legal_moves(game):
            return None
        moves.append(move)
        game = step(game, move)
    return game, tuple(moves)


def follows_worlds(worlds, script):
    """Apply one readable script to every world, or None if any step is illegal."""
    states = []
    for world in worlds:
        played = follows(world, script)
        if played is None:
            return None
        states.append(played[0])
    return tuple(states)


def doomed(game, script):
    """True when a readable opener is legal, does not win, and no continuation can.

    The opener is played on the real board: with zero slack, a line that
    reaches lethal is a winning line by definition, never a trap.
    """
    played = follows(game, script)
    return bool(played) and played[0].outcome != 'win' and (
        played[0].outcome == 'loss' or not _wins(played[0]))


def controls(puzzle, worlds):
    """Verifier hook: prove the puzzle's tightness, cards and losing openers."""
    from verifier import require
    from . import fixtures
    if len(worlds) > 1:
        return _multi_controls(puzzle, worlds, fixtures.SPEC[puzzle.id])
    game, = worlds
    health = _effective(game)
    require(game.enemy_armor == 0 and health < 30,
            'MX single-world puzzles carry no enemy Armor and must leave room for the +1 counterfactual.')
    spec = fixtures.SPEC[puzzle.id]
    top = ceiling(game)
    require(top == health, f'Enemy Health {health} is not the damage ceiling {top}; slack must be zero.')
    # The two facts the certificate rests on, stated for the prover itself.
    require(_wins(game), 'No legal line wins at the stated Health.')
    require(not _wins(replace(game, enemy_health=health + 1)),
            'A legal line still wins with one more enemy Health.')
    lines = winning_lines(game)
    shortest = min(map(len, lines))
    require(shortest == spec['shortest'] and len(lines) == spec['lines'],
            f'Expected {spec["lines"]} winning lines of {spec["shortest"]} moves; '
            f'found {len(lines)} with shortest {shortest}.')
    for script in spec['openers']:
        played = follows(game, script)
        require(bool(played), f'Illegal opener: {script}')
        require(played[0].outcome != 'win' and (played[0].outcome == 'loss' or not _wins(played[0])),
                f'A declared natural opener still wins: {script}')
    spare = [card.name for card in game.hand if _wins(without(game, card))]
    require(not spare, f'Cards that no line needs: {spare}.')
    return {
        'slack_zero': {'passed': True, 'ceiling': top, 'winning_lines': len(lines),
                       'shortest_line': shortest},
        'every_card_required': {'passed': True, 'cards': len(game.hand)},
        'natural_openers_doomed': {'passed': True, 'openers': len(spec['openers'])},
    }


def without(game, card):
    """The same board with one hand card removed."""
    return replace(game, hand=tuple(h for h in game.hand if h.id != card.id))


def _multi_controls(puzzle, worlds, spec):
    """Certificate for a secret puzzle: guaranteed Health, adaptivity, cards, openers."""
    from verifier import _open_loop_exists, require
    guarantee = spec['guarantee']
    at = tuple(at_effective(w, guarantee) for w in worlds)
    require(adaptive_strategy(at) is not None,
            f'No adaptive strategy wins every world at effective Health {guarantee}.')
    require(adaptive_strategy(tuple(at_effective(w, guarantee + 1) for w in worlds)) is None,
            'An adaptive strategy still wins with one more effective enemy Health.')
    require(not _open_loop_exists(at, NODES)[0],
            'A fixed sequence wins every world; adaptivity is not required.')
    for script in spec['openers']:
        states = follows_worlds(at, script)
        require(states is not None, f'Illegal opener: {script}')
        require(adaptive_strategy(states) is None,
                f'A declared natural opener still allows a win: {script}')
    spare = []
    for card in at[0].hand:
        stripped = tuple(replace(w, hand=tuple(h for h in w.hand if h.id != card.id)) for w in at)
        if adaptive_strategy(stripped) is not None:
            spare.append(card.name)
    require(set(spare) == set(spec.get('spare', ())),
            f'Spare cards {sorted(spare)} differ from the declared {sorted(spec.get("spare", ()))}.')
    per_world = {}
    for secret, world in zip(spec['secrets'], worlds):
        per_world[secret] = ceiling(world)
    return {
        'adaptive_required': {'passed': True, 'guarantee': guarantee, 'per_world_ceiling': per_world},
        'every_card_required': {'passed': True, 'cards': len(at[0].hand),
                                'required': len(at[0].hand) - len(spare), 'spare': sorted(spare)},
        'natural_openers_doomed': {'passed': True, 'openers': len(spec['openers'])},
    }
