"""Opt-in variants of MX01–09. One active secret, empty player deck."""
from dataclasses import replace
from .. import fixtures as f

CS, SB, V, ME = 'Counterspell', 'Spellbender', 'Vaporize', 'Mirror Entity'
SPARK, WIND, LEDGER = 'Chrono Spark', 'Windfury', 'Soul Ledger'

# Base checkpoint, remaining mana, generated hand cards, possible secrets.
CASES = {
    'MH01': (f.mx01, 3, (SPARK, WIND, LEDGER), (CS, SB, V)),
    'MH02': (f.mx02, 3, (WIND,), (CS, V, SB)),
    'MH03': (f.mx03, 6, (SPARK, 'Inner Rage', 'The Coin'), (CS, SB, V)),
    'MH04': (f.mx04, 3, (LEDGER,), (CS, SB, V)),
    'MH05': (f.mx05, 8, ('Crazed Alchemist', WIND), (V, ME)),
    'MH06': (f.mx06, 4, (LEDGER,), (CS, V, SB)),
    'MH07': (f.mx07, 7, (SPARK, 'Silence', WIND), (CS, SB, V)),
    'MH08': (f.mx08, 9, ('Abusive Sergeant', WIND, SPARK), (SB, V, ME)),
    'MH09': (f.mx09, 8, ('Inner Rage', WIND, SPARK), (CS, SB, V)),
}


def worlds(pid, hp):
    build, mana, cards, pool = CASES[pid]
    s = f.Scene()
    g = build()[0]
    s.game = replace(g, mana=mana, secrets=(), secret_pool=pool,
                     enemy_health=min(hp, 30), enemy_armor=max(0, hp - 30))
    if not g.secrets:
        s.note('secret_play', 'Enemy sets one secret.', side='enemy')
    if pid == 'MH02':
        ogre, = s.game.enemy
        s.game = replace(s.game, enemy=(replace(ogre, taunt=True),))
        s.note('setup', 'Enemy grants Boulderfist Ogre Taunt.')
    s.grant(*cards)
    s.note('setup', 'Checkpoint sets remaining mana and enemy Health and Armor as shown.',
           mana=mana, enemy_health=s.game.enemy_health, enemy_armor=s.game.enemy_armor)
    return tuple(replace(s.game, secrets=(secret,)) for secret in pool)


def policy(roots, paths):
    """Compile a public decision table. A reveal and the move count suffice."""
    from engine import step
    table = {}
    for state, path in zip(roots, paths, strict=True):
        for move in path:
            key = public_key(state.history)
            if table.setdefault(key, move) != move:
                raise ValueError('Inconsistent strategy before a public split')
            state = step(state, move)
            if state.outcome == 'win':
                break
        if state.outcome != 'win':
            raise ValueError('Incomplete reference path')

    def choose(obs, helper):
        return table[public_key(helper('view_history', {})['events'])]

    return choose


def public_key(history):
    secret = None
    count = 0
    for event in history:
        if event['type'] == 'setup':
            count = 0
        elif event['type'] == 'secret':
            secret = event['card']
        elif event['type'] in ('attack', 'power', 'play'):
            count += 1
    return count, secret


def controls(puzzle, games):
    from verifier import require
    from .solve import solve
    proof = solve(puzzle.id)
    require(proof == certificate(puzzle.id), 'MH proof mismatch')
    winners = [m for m, score in proof['scores'].items() if score == proof['hp']]
    require(len(winners) < len(proof['scores']), 'No losing opener')
    return {'maximin': {'passed': True, 'damage': proof['hp'], 'states': proof['states'],
                        'winning_openers': winners}}


def certificate(pid):
    import json
    from pathlib import Path
    return json.loads(Path(__file__).with_name(pid + '.json').read_text(encoding='utf-8'))
