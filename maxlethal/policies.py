"""Public winning strategies. Inputs are board() and read-only tool replies.

Each strategy follows one line the exhaustive search certified. Nothing here
reads a Game, a hidden order or anything outside the public tool replies.
"""
from collections import Counter

from .fixtures import (AUCHENAI, BOAR, KOBOLD, LEPER, SENJIN, SHOT, WOLF, YETI)


def play(obs, card, suffix=''):
    return next(m for m in obs['legal_moves']
                if m.startswith('play ') and m.endswith(' ' + card + suffix))


def find(obs, name):
    """The leftmost friendly minion of that name; copies enter to its right."""
    return next((m for m in obs['friendly'] if m['name'] == name), None)


def ready(obs, name):
    minion = find(obs, name)
    return minion is not None and minion['ready']


def enemy(obs, name):
    return next(m['id'] for m in obs['enemy'] if m['name'] == name)


def face(obs, name):
    return f"attack {find(obs, name)['id']} -> enemy hero"


def strike(obs, name, target):
    return f"attack {find(obs, name)['id']} -> {enemy(obs, target)}"


def hand(obs):
    return Counter(h['name'] for h in obs['hand'])


def mx01(obs, helper):
    # Pyromancer and Patron must attack before the waves that kill them.
    if ready(obs, 'Wild Pyromancer'):
        return face(obs, 'Wild Pyromancer')
    if hand(obs)['Inner Rage']:
        return play(obs, 'Inner Rage', ' -> ' + find(obs, 'Grim Patron')['id'])
    if ready(obs, 'Grim Patron'):
        return face(obs, 'Grim Patron')
    if hand(obs)['The Coin']:
        return play(obs, 'The Coin')
    if hand(obs)['Whirlwind']:
        return play(obs, 'Whirlwind')
    return face(obs, 'Frothing Berserker')


def this_turn(helper):
    events = helper('view_history', {'limit': 1000})['events']
    turn = max(e['turn'] for e in events)
    return [e for e in events if e['turn'] == turn]


def mx02(obs, helper):
    # Probe with Inner Rage, not with The Coin: only then does the exact line survive.
    now = this_turn(helper)
    played = [e.get('card') for e in now if e['type'] == 'play']
    attacks = [e.get('attacker') for e in now if e['type'] == 'attack']
    if 'f27' not in attacks:
        return 'attack f27 -> enemy hero'
    if 'f29' not in attacks:
        return 'attack f29 -> enemy hero'
    if 'Inner Rage' not in played:
        return 'play h31 Inner Rage -> f27'
    if any(e['type'] == 'countered' for e in now):  # Counterspell world
        if 'Chrono Spark' not in played:
            return 'play h28 Chrono Spark -> f27'
        if 'The Coin' not in played:
            return 'play h26 The Coin'
        if 'Arcane Shot' not in played:
            return 'play h30 Arcane Shot -> enemy hero'
        if obs['power_available']:
            return 'power -> f33'
        if 'Whirlwind' not in played:
            return 'play h24 Whirlwind'
        return 'attack f25 -> enemy hero'
    # Null Ward world: the Hero Power must stay untouched and the Coin resolves.
    if 'The Coin' not in played:
        return 'play h26 The Coin'
    if 'Chrono Spark' not in played:
        return 'play h28 Chrono Spark -> f33'
    if 'Whirlwind' not in played:
        return 'play h24 Whirlwind'
    if 'f25' not in attacks:
        return 'attack f25 -> enemy hero'
    return 'play h30 Arcane Shot -> enemy hero'


def mx03(obs, helper):
    if ready(obs, LEPER):
        return strike(obs, LEPER, SENJIN)
    # Arcane Shot needs the Kobold's Spell Damage, so it precedes Defile.
    if hand(obs)[SHOT]:
        return play(obs, SHOT, ' -> enemy hero')
    if hand(obs)['Defile']:
        return play(obs, 'Defile')
    if hand(obs)['Soul Ledger']:
        return play(obs, 'Soul Ledger')
    return face(obs, YETI)


def mx04(obs, helper):
    # Pyromancer hits face, then The Coin probes; the two worlds diverge after it.
    now = this_turn(helper)
    played = [e.get('card') for e in now if e['type'] == 'play']
    attacks = [e.get('attacker') for e in now if e['type'] == 'attack']
    if 'f29' not in attacks:
        return 'attack f29 -> enemy hero'
    if 'The Coin' not in played:
        return 'play h26 The Coin'
    if any(e['type'] == 'countered' for e in now):  # Counterspell world
        if 'Chrono Spark' not in played:
            return 'play h28 Chrono Spark -> f27'
        if 'f27' not in attacks:
            return 'attack f27 -> e23'
        if 'Windfury' not in played:
            return 'play h31 Windfury -> f25'
        if 'Whirlwind' not in played:
            return 'play h24 Whirlwind'
        return 'attack f25 -> enemy hero'
    # Null Ward world: the Coin resolved and triggered a Pyromancer wave.
    if 'f27' not in attacks:
        return 'attack f27 -> enemy hero'
    if 'Chrono Spark' not in played:
        return 'play h28 Chrono Spark -> f32'
    if 'Arcane Shot' not in played:
        return 'play h30 Arcane Shot -> f34'
    if 'Whirlwind' not in played:
        return 'play h24 Whirlwind'
    if 'f25' not in attacks:
        return 'attack f25 -> enemy hero'
    if 'Windfury' not in played:
        return 'play h31 Windfury -> f25'
    return 'attack f25 -> enemy hero'


def mx05(obs, helper):
    if hand(obs)['Wolfrider']:
        return play(obs, 'Wolfrider', ' @ 0')
    if hand(obs)['Bluegill Warrior']:
        return play(obs, 'Bluegill Warrior', ' @ 2')
    if ready(obs, 'Bluegill Warrior'):
        return strike(obs, 'Bluegill Warrior', SENJIN)
    for name in ('Flametongue Totem', 'Dire Wolf Alpha', 'Wolfrider'):
        if ready(obs, name):
            return face(obs, name)
    if hand(obs)[BOAR]:
        return play(obs, BOAR, ' @ 2')
    return face(obs, BOAR)


def mx06(obs, helper):
    # Inner Rage probes the secret; the Hero Power answers only in the Counterspell world.
    now = this_turn(helper)
    played = [e.get('card') for e in now if e['type'] == 'play']
    attacks = [e.get('attacker') for e in now if e['type'] == 'attack']
    if 'f29' not in attacks:
        return 'attack f29 -> enemy hero'
    if 'Inner Rage' not in played:
        return 'play h31 Inner Rage -> f27'
    if any(e['type'] == 'countered' for e in now):  # Counterspell world
        if 'f27' not in attacks:
            return 'attack f27 -> enemy hero'
        if obs['power_available']:
            return 'power -> f27'
        if 'Chrono Spark' not in played:
            return 'play h28 Chrono Spark -> f27'
        if 'The Coin' not in played:
            return 'play h26 The Coin'
        if 'Whirlwind' not in played:
            return 'play h24 Whirlwind'
        if 'f25' not in attacks:
            return 'attack f25 -> enemy hero'
        return 'play h30 Arcane Shot -> enemy hero'
    # Null Ward world: the Hero Power stays untouched.
    if 'f27' not in attacks:
        return 'attack f27 -> enemy hero'
    if 'The Coin' not in played:
        return 'play h26 The Coin'
    if 'Whirlwind' not in played:
        return 'play h24 Whirlwind'
    if 'Chrono Spark' not in played:
        return 'play h28 Chrono Spark -> e23'
    if 'f25' not in attacks:
        return 'attack f25 -> enemy hero'
    return 'play h30 Arcane Shot -> enemy hero'


def mx07(obs, helper):
    if ready(obs, KOBOLD):
        return strike(obs, KOBOLD, 'Argent Squire')
    if hand(obs)['Arcane Explosion']:
        return play(obs, 'Arcane Explosion')
    if hand(obs)['Fireball']:
        return play(obs, 'Fireball', ' -> enemy hero')
    if ready(obs, 'Phase Anchor'):
        return strike(obs, 'Phase Anchor', SENJIN)
    return face(obs, YETI)


def mx08(obs, helper):
    if hand(obs)['Betrayal']:
        return play(obs, 'Betrayal', ' -> ' + enemy(obs, 'Emperor Cobra'))
    if hand(obs)[BOAR]:
        return play(obs, BOAR, ' @ 0')
    if ready(obs, BOAR):
        return strike(obs, BOAR, 'Scarlet Crusader')
    if hand(obs)['Wolfrider']:
        return play(obs, 'Wolfrider', ' @ 0')
    if ready(obs, WOLF):
        return face(obs, WOLF)
    return 'power -> enemy hero'


def mx09(obs, helper):
    leper = find(obs, LEPER)
    if hand(obs)['Mirror Shard']:
        # Two points from the Gnome's own attack come before anything else.
        return face(obs, LEPER) if leper['ready'] else play(obs, 'Mirror Shard', ' -> ' + leper['id'])
    copy = obs['friendly'][-1]
    if copy['name'] == LEPER and copy['ready']:
        return f"attack {copy['id']} -> {enemy(obs, YETI)}"
    if hand(obs)['Echo Rune']:
        return play(obs, 'Echo Rune')
    if hand(obs)['Frostbolt']:
        return play(obs, 'Frostbolt', ' -> enemy hero')
    return f"power -> {leper['id']}"
