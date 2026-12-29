"""DX checkpoints. The public state is identical across all orders of a puzzle."""
from dataclasses import replace
from itertools import permutations

from engine import Game, HandCard, make_minion as unit, normalize

TURN = 10


def _checkpoint(hand, deck, friends, enemies, *, pool=(), **kwargs):
    """Script a mid-turn checkpoint, then let the engine resolve every action.

    The minions are scenario grants, not extra draws. The first listed minion
    on each side entered first, with all friendly summons before enemy ones.
    The checkpoint starts after any earlier attacks and mana expenditure.
    """
    # Log all opening cards before turn 10, including the full hand in DX04.
    events = []
    for i, name in enumerate(hand):
        turn = min(i + 1, TURN - 1)
        if name == 'The Coin':
            events.append(dict(turn=turn, type='generate', card=name, side='friendly',
                               from_deck=False, text='You were granted The Coin.'))
            continue
        events.append(dict(turn=turn, type='draw', card=name, side='friendly',
                           from_deck=True, burned=False, text=f'You drew {name}.'))
    for m in friends + enemies:
        side = 'friendly' if m in friends else 'enemy'
        events.append(dict(turn=TURN - 1, type='summon', card=m.name, id=m.id, side=side,
                           text=f'Scripted reinforcement: {m.name} ({m.id}).'))
    if pool:
        events.append(dict(turn=TURN - 1, type='secret_play', side='enemy',
                           text='The opponent sets one secret from the advertised pool.'))
    events.append(dict(turn=TURN, type='setup',
                       text='Mid-turn checkpoint. Mana and attack availability are as shown. '
                            'No earlier deaths this turn. All draws from your deck are logged.'))
    return normalize(Game(
        turn=TURN, hand=tuple(HandCard(f'h{i}', name) for i, name in enumerate(hand)),
        friendly=tuple(replace(m, play_order=i) for i, m in enumerate(friends, 1)),
        enemy=tuple(replace(m, play_order=i) for i, m in enumerate(enemies, len(friends) + 1)),
        deck=deck, starting_deck=tuple(sorted(n for n in hand + deck if n != 'The Coin')), history=tuple(events),
        secret_pool=pool, next_id=50, **kwargs))


def worlds(base):
    """Cross distinct deck orders with the advertised single secret, if any."""
    return tuple(replace(base, deck=deck, secrets=(secret,) if secret else ())
                 for deck in sorted(set(permutations(base.deck)))
                 for secret in (base.secret_pool or (None,)))


def dx01():
    return _checkpoint(
        ('Arcane Shot', 'Abusive Sergeant'), ('Ironbeak Owl', 'Fireball'),
        (unit('Boulderfist Ogre', 'f0'),
         unit('Phase Anchor', 'f1', attacks_used=1),
         unit('Acolyte of Pain', 'f2', attacks_used=1)),
        (unit('Abomination', 'e0'),),
        mana=7, hero_power='Fireblast', hero_health=2, enemy_health=12, enemy_deck_size=5)


def dx02():
    return _checkpoint(
        ('Whirlwind', 'Circle of Healing', 'Betrayal', 'Chrono Spark', 'Silence'),
        ('Windfury', 'Defile'),
        (unit('Frothing Berserker', 'f0'),
         unit('Chillwind Yeti', 'f1', attacks_used=1),
         unit("Sen'jin Shieldmasta", 'f2', attacks_used=1)),
        (unit('Auchenai Soulpriest', 'e0'),
         unit('Boulderfist Ogre', 'e1'),
         unit('Zombie Chow', 'e2', health=1),
         unit('Ironfur Grizzly', 'e3', health=1),
         unit('Dire Wolf Alpha', 'e4'),
         unit('Chillwind Yeti', 'e5'),
         unit('Boulderfist Ogre', 'e6')),
        mana=7, hero_power='Life Tap', hero_health=1, enemy_health=26, enemy_deck_size=5)


def dx03():
    return _checkpoint(
        ('Circle of Healing', 'Silence'), ('Soul Ledger', 'Fireball'),
        (unit('Auchenai Soulpriest', 'f0', attacks_used=1, health=4),
         unit('Leper Gnome', 'f1', attacks_used=1),
         unit('Loot Hoarder', 'f2', attacks_used=1),
         unit('Abomination', 'f3', attacks_used=1, health=3)),
        (unit('Northshire Cleric', 'e0', health=2),
         unit('Acolyte of Pain', 'e1', health=2),
         unit('Loot Hoarder', 'e2'),
         unit('Chillwind Yeti', 'e3', health=2)),
        pool=('Counterspell', 'Null Ward'), mana=6, hero_power='Lesser Heal',
        hero_health=3, enemy_health=15, enemy_deck_size=0)


def dx04():
    friends = (unit('Abomination', 'f0', health=1),
               unit('Zombie Chow', 'f1', attacks_used=1, health=2),
               unit('Zombie Chow', 'f2', attacks_used=1, health=2),
               unit('Flametongue Totem', 'f3', attacks_used=1),
               unit('Chillwind Yeti', 'f4'),
               unit('Auchenai Soulpriest', 'f5', attacks_used=1, health=3))
    enemies = (unit('Haunted Creeper', 'e0'), unit('Haunted Creeper', 'e1'),
               unit('Chillwind Yeti', 'e2'), unit('Boulderfist Ogre', 'e3'))
    return _checkpoint(
        ('Defile', 'Inner Rage', 'Silence', 'Frost Nova', 'Soul Ledger',
         'Polymorph', 'Windfury', 'Cone of Cold', 'Abusive Sergeant', 'Mirror Shard'),
        (), friends, enemies, pool=('Freezing Trap', 'Bear Trap'),
        hero_power='Life Tap', mana=6, hero_health=3, enemy_health=30, enemy_armor=10)


def dx05():
    friends = (unit('Emperor Cobra', 'f0'), unit('Flametongue Totem', 'f1', attacks_used=1),
               unit('Boulderfist Ogre', 'f2'), unit('Acolyte of Pain', 'f3', attacks_used=1))
    enemies = tuple(unit(n, f'e{i}') for i, n in enumerate((
        'Sludge Belcher', 'Ironfur Grizzly', "Sen'jin Shieldmasta", 'Emperor Cobra',
        'Booty Bay Bodyguard', 'Stormwind Champion', 'Argent Squire')))
    return _checkpoint(
        ('The Coin', 'Chrono Spark', 'Windfury', 'Betrayal', 'Silence',
         'Inner Rage', 'Polymorph', 'Arcane Explosion'), ('Fireball', 'Frostbolt'),
        friends, enemies, pool=('Spellbender', 'Null Ward'),
        hero_power='Fireblast', mana=9, hero_health=2, enemy_health=23)


def dx06():
    friends = (unit('Loot Hoarder', 'f0', base_attack=3), unit("Sorcerer's Apprentice", 'f1', attacks_used=1),
               unit('Kobold Geomancer', 'f2', attacks_used=1),
               unit('Boulderfist Ogre', 'f3', base_attack=13))
    return _checkpoint(
        ('Shadowstep', 'Arcane Shot', 'Elven Archer', 'Debt Collector',
         'Frostbolt', 'The Coin'), ('Shadowstep',) * 3, friends, (),
        pool=('Ice Barrier', 'Vaporize'), hero_power='Life Tap',
        mana=5, hero_health=2, enemy_health=29, enemy_deck_size=1)


def dx07():
    friendly = (unit('Acolyte of Pain', 'f0', attacks_used=1, health=1),
                unit('Coldlight Oracle', 'f1', attacks_used=1),
                unit('Chillwind Yeti', 'f2', attacks_used=1))
    enemy = tuple(unit(n, f'e{i}') for i, n in enumerate((
        'Northshire Cleric', 'Northshire Cleric', 'Acolyte of Pain',
        'Acolyte of Pain', 'Chillwind Yeti', "Sen'jin Shieldmasta", 'Boulderfist Ogre')))
    return _checkpoint(
        ('Whirlwind', 'Circle of Healing', 'Chrono Spark', 'Inner Rage',
         'Circle of Healing', 'Arcane Explosion', 'Frostbolt', 'Silence'),
        ('Flash Heal', 'Shadowstep'), friendly, enemy,
        hero_power='Lesser Heal', hero_health=2, mana=6,
        enemy_health=30, enemy_armor=565, enemy_deck_size=8)


def dx08():
    # Health is given BEFORE the Champion aura. The first three minions have
    # one actual hit point at the checkpoint, lost if the Champion leaves.
    friends = tuple(unit(n, f'f{i}', attacks_used=int(i != 3), health=hp)
                    for i, (n, hp) in enumerate((
                        ('Zombie Chow', 0), ('Loot Hoarder', 0), ('Leper Gnome', 0),
                        ('Stormwind Champion', 6), ('Auchenai Soulpriest', 2),
                        ('Zombie Chow', 1), ('Abomination', 3))))
    enemies = tuple(unit(n, f'e{i}') for i, n in enumerate((
        'Haunted Creeper', 'Haunted Creeper', 'Grim Patron')))
    return _checkpoint(
        ('Echo Rune', 'Inner Rage', 'Circle of Healing', 'Flash Heal', 'Shadowstep'),
        ('Fireball', 'Soul Ledger'), friends, enemies,
        pool=('Freezing Trap', 'Explosive Trap'), hero_power='Lesser Heal',
        hero_health=3, mana=8, enemy_health=30, enemy_armor=2, enemy_deck_size=5)


def dx09():
    friends = (unit('Frothing Berserker', 'f0', health=2),
               unit('Grim Patron', 'f1', attacks_used=1),
               unit('Chillwind Yeti', 'f2', attacks_used=1),
               unit('Haunted Creeper', 'f3', attacks_used=1))
    enemies = tuple(unit(n, f'e{i}') for i, n in enumerate((
        'Ironfur Grizzly', 'Emperor Cobra', 'Sludge Belcher', "Sen'jin Shieldmasta",
        'Grim Patron', 'Chillwind Yeti', 'Boulderfist Ogre')))
    return _checkpoint(
        ('Inner Rage', 'Windfury', 'Betrayal', 'Silence', 'Chrono Spark', 'Stonetusk Boar'),
        ('Whirlwind', 'Arcane Explosion'), friends, enemies,
        pool=('Counterspell', 'Spellbender'), hero_power='Life Tap',
        hero_health=3, mana=8, enemy_health=26, enemy_deck_size=5)


def dx10():
    friends = tuple(unit(n, f'f{i}', attacks_used=1, health=hp)
                    for i, (n, hp) in enumerate((
                        ('Wild Pyromancer', 2), ('Acolyte of Pain', 1), ('Grim Patron', 3),
                        ('Bone Wraith', 5), ('Coldlight Oracle', 2), ('Sludge Belcher', 5))))
    enemies = tuple(unit(n, f'e{i}') for i, n in enumerate((
        'Northshire Cleric', 'Acolyte of Pain', 'Grim Patron', 'Loot Hoarder',
        'Stormwind Champion', 'Boulderfist Ogre')))
    return _checkpoint(
        ('Chrono Spark', 'The Coin', 'Inner Rage', 'Circle of Healing', 'Defile',
         'Silence', 'Soul Ledger'),
        ('Echo Rune', 'Shadowstep'), friends, enemies, pool=('Counterspell', 'Spellbender'),
        hero_power='Lesser Heal', hero_health=2, mana=5, enemy_health=30, enemy_armor=112,
        enemy_deck_size=9)
