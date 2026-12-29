"""Opening boards assembled from real engine transitions.

The sandbox has no turn loop, so earlier turns are scripted checkpoints: mana,
opponent summons and granted cards are set here, while every friendly play,
attack, draw and death is resolved and logged by the engine itself. SPEC holds
what each document claims; the verifier recomputes every number from scratch.
"""
from dataclasses import replace

from engine import Game, HandCard, _Resolution, step

BOAR = 'Stonetusk Boar'
FISH = 'Bluegill Warrior'
WOLF = 'Wolfrider'
SHOT = 'Arcane Shot'
YETI = 'Chillwind Yeti'
OGRE = 'Boulderfist Ogre'
CHOW = 'Zombie Chow'
CREEPER = 'Haunted Creeper'
SENJIN = "Sen'jin Shieldmasta"
GRIZZLY = 'Ironfur Grizzly'
AUCHENAI = 'Auchenai Soulpriest'
KOBOLD = 'Kobold Geomancer'
LEPER = 'Leper Gnome'


class Scene:
    def __init__(self, deck=(), power='Fireblast', hp=30, target=30, enemy_deck=0,
                 enemy_hand=0, fatigue=0, enemy_fatigue=0):
        self.game = Game(mana=1, hero_power=power, hero_health=hp, enemy_health=target,
                         enemy_deck_size=enemy_deck, enemy_hand_size=enemy_hand,
                         fatigue=fatigue, enemy_fatigue=enemy_fatigue, next_id=20,
                         deck=tuple(deck), starting_deck=tuple(sorted(deck)))

    def turn(self, turn, mana=None):
        """Start one of your later turns; the opponent's turn in between is implicit."""
        g = self.game
        if turn <= g.turn or g.outcome != 'ongoing':
            raise ValueError('Invalid turn checkpoint.')
        fresh = tuple(replace(m, attacks_used=0, summoned_this_turn=False) for m in g.friendly + g.enemy)
        self.game = replace(g, turn=turn, mana=min(10, turn) if mana is None else mana,
                            power_available=True, minions_died_this_turn=0, echo_rune_active=False,
                            friendly=fresh[:len(g.friendly)], enemy=fresh[len(g.friendly):])

    def draw(self, count=1):
        r = _Resolution(self.game)
        r.draw('friendly', count)
        self.game = r.finish()

    def grant(self, *cards):
        """Cards created outside the deck; they never thin it."""
        r = _Resolution(self.game)
        for card in cards:
            r.hand.append(HandCard(r.fresh_id('h'), card))
            r.event('generate', f'friendly generates {card}.', side='friendly',
                    from_deck=False, card=card)
        self.game = r.finish()

    def summon(self, name, pos=None, **stats):
        """An enemy minion entering on the opponent's turn."""
        r = _Resolution(self.game)
        id = r.summon(name, 'enemy', pos, **stats)
        self.game = r.finish()
        return id

    def act(self, move):
        self.game = step(self.game, move)

    def play(self, name, suffix=''):
        card = next(c for c in self.game.hand if c.name == name)
        self.act(f'play {card.id} {name}{suffix}')

    def find(self, name):
        return next(m.id for m in self.game.friendly if m.name == name)

    def enemy_id(self, name):
        return next(m.id for m in self.game.enemy if m.name == name)

    def note(self, kind, text, **details):
        """Public record of a scripted change that the engine cannot replay."""
        r = _Resolution(self.game)
        r.event(kind, text, **details)
        self.game = r.finish()

    def hit(self, id, amount, text):
        """Scripted damage from the opponent's turn, recorded in the log."""
        r = _Resolution(self.game)
        r.damage(id, amount)
        self.game = r.finish()
        self.note('attack', text)

    def hit_hero(self, amount, text):
        r = _Resolution(self.game)
        r.damage_hero('friendly', amount)
        self.game = r.finish()
        self.note('spell', text)


def mx01():
    deck = ('Grim Patron', 'Frothing Berserker', 'Wild Pyromancer', 'Whirlwind', 'The Coin', 'Inner Rage')
    s = Scene(deck, 'Fireblast', 20, 30, enemy_deck=14, enemy_hand=5)
    s.draw(2)
    s.summon(OGRE)
    s.turn(3)
    s.draw()
    s.play('Frothing Berserker', ' @ 0')
    s.turn(5)
    s.draw()
    s.play('Grim Patron', ' @ 1')
    s.turn(7)
    s.draw()
    s.play('Wild Pyromancer', ' @ 2')
    s.turn(9, 3)
    s.draw()
    s.act('power -> enemy hero')
    return (s.game,)


PROBE_POOL = ('Counterspell', 'Null Ward')


def _probe_worlds(mana, hand, effective):
    """Two worlds that differ only in the hidden secret (Counterspell or Null Ward).

    Both worlds share one board: Frothing Berserker, Grim Patron and Wild
    Pyromancer against a Boulderfist Ogre. The deck opens with three cards and
    draws one each on turns 3, 5, 7 and 9, plus turn 11 for a fifth card. The
    enemy's effective Health is capped at 30 and the rest becomes Armor.
    """
    deck = ('Frothing Berserker', 'Grim Patron', 'Wild Pyromancer') + tuple(hand)
    s = Scene(deck, 'Fireblast', 20, 30, enemy_deck=12, enemy_hand=4)
    s.draw(3)
    s.summon(OGRE)
    s.turn(3)
    s.draw()
    s.play('Frothing Berserker', ' @ 0')
    s.turn(5)
    s.draw()
    s.play('Grim Patron', ' @ 1')
    s.turn(7)
    s.draw()
    s.play('Wild Pyromancer', ' @ 2')
    s.turn(9)
    s.draw()
    s.turn(11, mana)
    if len(hand) == 5:
        s.draw()
    s.note('secret_play', 'Enemy sets one secret.', side='enemy')
    health = min(effective, 30)
    armor = effective - health
    return tuple(replace(s.game, secrets=(secret,), secret_pool=PROBE_POOL,
                         enemy_health=health, enemy_armor=armor)
                 for secret in PROBE_POOL)


def mx02():
    """Counterspell vs Null Ward around Inner Rage: the natural Coin probe loses."""
    return _probe_worlds(2, ('Whirlwind', 'The Coin', 'Chrono Spark', 'Arcane Shot', 'Inner Rage'), 31)


def mx03():
    deck = (KOBOLD, YETI, LEPER, 'Defile', 'Soul Ledger', SHOT)
    s = Scene(deck, 'Life Tap', 24, 17, enemy_deck=10, enemy_hand=3)
    s.draw(2)
    s.turn(3)
    s.draw()
    s.play(KOBOLD, ' @ 0')
    s.summon('Spectral Spider')
    s.turn(5)
    s.draw()
    s.play(LEPER, ' @ 1')
    s.summon(CREEPER)
    s.turn(7)
    s.draw()
    s.play(YETI, ' @ 2')
    s.summon(GRIZZLY)
    s.summon(SENJIN)
    s.turn(9, 5)
    s.draw()
    return (s.game,)


def mx04():
    """Counterspell vs Null Ward around Windfury: two attacks on a 49-Health wall."""
    return _probe_worlds(2, ('Whirlwind', 'The Coin', 'Chrono Spark', 'Arcane Shot', 'Windfury'), 49)


def mx05():
    deck = ('Flametongue Totem', 'Dire Wolf Alpha', WOLF, FISH, BOAR)
    s = Scene(deck, 'Fireblast', 26, 15, enemy_deck=9, enemy_hand=3)
    s.draw(2)
    s.summon(SENJIN)
    s.turn(3)
    s.draw()
    s.play('Flametongue Totem', ' @ 0')
    s.turn(5)
    s.draw()
    s.play('Dire Wolf Alpha', ' @ 1')
    s.turn(7)
    s.draw()
    s.turn(9, 8)
    s.act('power -> enemy hero')
    return (s.game,)


def mx06():
    """Counterspell vs Null Ward around Inner Rage at four mana: a 32-Health wall."""
    return _probe_worlds(4, ('Whirlwind', 'The Coin', 'Chrono Spark', 'Arcane Shot', 'Inner Rage'), 32)


def mx07():
    deck = (KOBOLD, 'Phase Anchor', 'Flametongue Totem', YETI, 'Arcane Explosion', 'Fireball')
    s = Scene(deck, 'Fireblast', 25, 16, enemy_deck=12, enemy_hand=4)
    s.draw(3)
    s.summon('Argent Squire', taunt=True)
    s.note('play', 'Enemy Defender of Argus gave the Squire Taunt.', side='enemy', card='Argent Squire')
    s.turn(3)
    s.draw()
    s.play(KOBOLD, ' @ 0')
    s.summon(SENJIN)
    s.turn(5)
    s.draw()
    s.play('Phase Anchor', ' @ 1')
    s.summon(CREEPER)
    s.turn(7)
    s.draw()
    s.play('Flametongue Totem', ' @ 2')
    s.play(YETI, ' @ 3')
    s.summon(GRIZZLY)
    s.turn(9, 8)
    s.act('power -> enemy hero')
    return (s.game,)


def mx08():
    deck = ('Betrayal', BOAR, WOLF)
    s = Scene(deck, 'Fireblast', 24, 4, enemy_deck=13, enemy_hand=5)
    s.draw(2)
    s.summon('Scarlet Crusader', taunt=True)
    s.note('play', 'Enemy Defender of Argus gave the Crusader Taunt.', side='enemy',
           card='Scarlet Crusader')
    s.turn(3)
    s.draw()
    s.summon('Emperor Cobra')
    s.turn(5)
    s.summon(SENJIN)
    s.turn(9, 10)
    return (s.game,)


def mx09():
    deck = (LEPER, 'Mirror Shard', 'Echo Rune', 'Frostbolt')
    s = Scene(deck, 'Fireblast', 22, 11, enemy_deck=15, enemy_hand=3)
    s.draw(2)
    s.turn(3)
    s.draw()
    s.play(LEPER, ' @ 0')
    s.summon(YETI)
    s.turn(5)
    s.draw()
    s.turn(9, 7)
    return (s.game,)


# What each document claims. `lines` and `shortest` count every winning move
# sequence at the stated Health; `openers` are natural lines after which even
# the best continuation cannot win. The verifier recomputes all of it.
SPEC = {
    'MX01': {'shortest': 6, 'lines': 3, 'openers': (
        ('Inner Rage -> Boulderfist Ogre',), ('The Coin',), ('attack Grim Patron -> enemy hero',))},
    'MX02': {'secrets': ('Counterspell', 'Null Ward'), 'guarantee': 31, 'openers': (
        ('The Coin',), ('Chrono Spark -> Boulderfist Ogre',), ('Arcane Shot -> enemy hero',),
        ('Whirlwind',))},
    'MX03': {'shortest': 5, 'lines': 24, 'openers': (('Defile',), ('Soul Ledger',), ('power',))},
    'MX04': {'secrets': ('Counterspell', 'Null Ward'), 'guarantee': 49, 'openers': (
        ('Arcane Shot -> Grim Patron',), ('Chrono Spark -> Boulderfist Ogre',), ('Whirlwind',),
        ('Windfury -> Frothing Berserker',))},
    'MX05': {'shortest': 8, 'lines': 104, 'openers': (
        ('Wolfrider @ 1',), ('Bluegill Warrior @ 0',),
        ('Wolfrider @ 2', "attack Wolfrider -> Sen'jin Shieldmasta"))},
    'MX06': {'secrets': ('Counterspell', 'Null Ward'), 'guarantee': 32, 'spare': ('The Coin',),
             'openers': (('The Coin',), ('Chrono Spark -> Boulderfist Ogre',),
                         ('Arcane Shot -> enemy hero',), ('Whirlwind',))},
    'MX07': {'shortest': 5, 'lines': 16, 'openers': (
        ("attack Chillwind Yeti -> Sen'jin Shieldmasta",),
        ("attack Kobold Geomancer -> Argent Squire", "attack Phase Anchor -> Argent Squire"),
        ('Arcane Explosion', "attack Chillwind Yeti -> Sen'jin Shieldmasta"))},
    'MX08': {'shortest': 6, 'lines': 240, 'openers': (
        ("Betrayal -> Sen'jin Shieldmasta",), ("Betrayal -> Scarlet Crusader",),
        ('Wolfrider @ 0', "attack Wolfrider -> Sen'jin Shieldmasta"))},
    'MX09': {'shortest': 6, 'lines': 120, 'openers': (
        ('Echo Rune', 'attack Leper Gnome -> Chillwind Yeti'), ('Frostbolt -> Chillwind Yeti',),
        ('Mirror Shard -> Leper Gnome', 'Echo Rune', 'attack Leper Gnome -> Chillwind Yeti'))},
}
