"""DX reference lines, using only legal moves and public events on the current path."""
from .fixtures import TURN


def _act(obs, events, actions):
    index = sum(e['type'] in ('play', 'power', 'attack') for e in events)
    action = actions[index]
    if action.startswith(('attack ', 'power')):
        return action
    return next(m for m in obs['legal_moves']
                if m.startswith('play ') and m.endswith(' ' + action))


def _events(helper):
    return helper('view_history', {'turn': TURN})['events']


def _drawn(events):
    return next((e['card'] for e in events
                 if e['type'] == 'draw' and e['side'] == 'friendly'), None)


def dx01(obs, helper):
    events = _events(helper)
    line = ['power -> f2']
    if _drawn(events) == 'Ironbeak Owl':
        line += ['Ironbeak Owl @ 0 -> e0', 'Abusive Sergeant @ 0 -> f0',
                 'attack f0 -> enemy hero']
    else:
        line += ['Fireball -> enemy hero']
    return _act(obs, events, line + ['Arcane Shot -> enemy hero'])


def dx02(obs, helper):
    events = _events(helper)
    # Removing both neighbors in one damage batch disables the opposing
    # healing conversion before the Zombie Chow Deathrattle. Now we can tap.
    line = ['Betrayal -> e1', 'power', 'Chrono Spark -> e6']
    if _drawn(events) == 'Windfury':
        line += ['Whirlwind', 'Windfury -> f0', 'attack f0 -> enemy hero']
    else:
        # The last wave need not kill anything. Its six hits still count.
        line += ['Defile']
    return _act(obs, events, line + ['attack f0 -> enemy hero'])


def dx03(obs, helper):
    events = _events(helper)
    # The first spell targets our own converter. Either it is countered
    # and the Priest can burn, or the Cleric will draw on all five heals.
    line = ['Silence -> f0']
    if any(e['type'] == 'countered' for e in events):
        line += ['power -> enemy hero']
    line += ['Circle of Healing']
    if _drawn(events) == 'Fireball':
        line += ['Fireball -> enemy hero']
    else:
        line += ['Soul Ledger']
    return _act(obs, events, line)


def dx04(obs, helper):
    events = _events(helper)
    line = ['attack f0 -> enemy hero']
    if any(e.get('card') == 'Bear Trap' for e in events):
        bear = next(e['id'] for e in events if e['type'] == 'summon' and e['side'] == 'enemy')
        line += ['Inner Rage -> f0', f'Silence -> {bear}']
    else:
        line += ['Inner Rage -> f4']
    line += ['Windfury -> f4', 'attack f4 -> enemy hero', 'attack f4 -> enemy hero',
             'Defile', 'Soul Ledger']
    return _act(obs, events, line)


def dx05(obs, helper):
    events = _events(helper)
    # Keep the defending board full for the first spell, then open a slot
    # before trying to convert our spare spark into mana.
    line = ['Silence -> e0', 'attack f0 -> e1', 'Chrono Spark -> f3']
    if any(e.get('card') == 'Spellbender' for e in events):
        line += ['power -> f3']
    else:
        line += ['The Coin']
    draw = _drawn(events)
    line += ['Betrayal -> e3', 'Inner Rage -> f2', 'Windfury -> f2',
             'attack f2 -> enemy hero', 'attack f2 -> enemy hero']
    if draw:
        line.append(draw + ' -> enemy hero')
    return _act(obs, events, line)


def dx06(obs, helper):
    events = _events(helper)
    line = ['attack f0 -> enemy hero', 'Elven Archer @ 0 -> enemy hero',
            'The Coin', 'Frostbolt -> enemy hero', 'Arcane Shot -> enemy hero']

    def bounce(name, suffix):
        target = next((m['id'] for m in obs['friendly'] if m['name'] == name), '')
        return ['Shadowstep -> ' + target, name + ' @ 0' + suffix]

    line += bounce('Elven Archer', ' -> enemy hero') + ['Debt Collector @ 0']
    if any(e.get('card') == 'Ice Barrier' for e in events):
        line += bounce('Debt Collector', '')
    else:
        line += bounce('Elven Archer', ' -> enemy hero') * 3
    line += ['attack f3 -> enemy hero']
    return _act(obs, events, line)


def dx07(obs, helper):
    events = _events(helper)
    line = ['Whirlwind', 'Circle of Healing', 'Chrono Spark -> e2']
    card = _drawn(events)
    if card == 'Shadowstep':
        line += ['Shadowstep -> f1', 'Coldlight Oracle @ 0']
    else:
        line += ['Flash Heal -> e2']
    line += ['Inner Rage -> e2', 'power -> e2', 'Arcane Explosion', 'Circle of Healing']
    return _act(obs, events, line)


def dx08(obs, helper):
    events = _events(helper)
    line = ['Echo Rune', 'attack f3 -> enemy hero']
    draw = _drawn(events)
    if draw:
        frozen = any(e['type'] == 'secret' and e['card'] == 'Freezing Trap' for e in events)
        if frozen:
            line.append('Inner Rage -> f5')
        line += ['Flash Heal -> enemy hero', 'power -> enemy hero']
        if draw == 'Fireball':
            line.append('Fireball -> enemy hero')
        # The Abomination is worth exactly the last two damage when frozen.
        # The same play kills us first after Explosive Trap.
        if frozen:
            line.append('Circle of Healing')
        if draw == 'Soul Ledger':
            line.append('Soul Ledger')
    return _act(obs, events, line)


def dx09(obs, helper):
    events = _events(helper)
    if obs['power_available']:
        return 'power'
    draw = _drawn(events)
    countered = any(e['type'] == 'secret' and e['card'] == 'Counterspell' for e in events)
    # If the hit gets through, save the Berserker's second hit point for
    # Whirlwind. A full enemy board prevents redirection until Betrayal.
    rage = 'Inner Rage -> e0' if draw == 'Whirlwind' else 'Inner Rage -> f0'
    line = ['power', rage, 'Windfury -> f0', 'Betrayal -> e1']
    if countered:
        line += ['Silence -> e3', 'Chrono Spark -> e3']
    else:
        line += ['Chrono Spark -> e3', 'Silence -> e3']
    line += [draw, 'Stonetusk Boar @ 0']
    if any(e['type'] == 'play' and e['card'] == 'Stonetusk Boar' for e in events):
        ids = {e['card']: e['id'] for e in events if e['type'] == 'summon'}
        line += [f"attack {ids['Stonetusk Boar']} -> {ids['Slime']}",
                 'attack f0 -> enemy hero', 'attack f0 -> enemy hero']
    return _act(obs, events, line)


def dx10(obs, helper):
    events = _events(helper)
    secret = next((e['card'] for e in events if e['type'] == 'secret'), None)
    drawn = _drawn(events)
    # Silence cannot actually silence the opposing Acolyte under either secret.
    # If countered, use Spark to start the Pyromancer; otherwise save it.
    line = ['Silence -> e1']
    if secret == 'Counterspell':
        line.append('Chrono Spark -> e1')
    line.append('Circle of Healing')
    if drawn == 'Shadowstep':
        # Save the Oracle before the last ping and pay one point of fatigue.
        line += ['Shadowstep -> f4', 'Coldlight Oracle @ 0']
    else:
        # Echo doubles the *enemy* Loot Hoarder as the Pyromancer dies.
        line.append('Echo Rune')
    line += ['The Coin', 'power -> e1']
    if secret == 'Spellbender':
        line.append('Chrono Spark -> e1')
    line.append('Inner Rage -> e5' if drawn == 'Shadowstep' else 'Inner Rage -> e1')
    return _act(obs, events, line + ['Defile', 'Soul Ledger'])
