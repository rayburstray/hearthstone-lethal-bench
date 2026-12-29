"""Optional single-turn lethal puzzles with hidden draws and secrets."""
from . import fixtures, policies

CASES = {
    'DX01': (fixtures.dx01, policies.dx01,
             'Win this turn as Mage. No secrets. Both orders of the two cards left in your '
             'deck are possible. Starting minions are scenario grants.'),
    'DX02': (fixtures.dx02, policies.dx02,
             'Win this turn as Warlock. No secrets. Both remaining deck orders are possible. '
             'All starting minions were granted by the scenario.'),
    'DX03': (fixtures.dx03, policies.dx03,
             'Win this turn as Priest against a Mage with one active secret. Either remaining '
             'deck order is possible with either secret. All starting minions are scenario '
             'grants. The enemy deck is empty.'),
    'DX04': (fixtures.dx04, policies.dx04,
             'Win this turn against a Hunter. Either listed trap is possible. Both boards '
             'were granted at a scripted checkpoint in logged order.'),
    'DX05': (fixtures.dx05, policies.dx05,
             'Win this turn against a Mage. Either advertised secret and either remaining '
             'deck order are possible. Both starting boards were granted in logged order.'),
    'DX06': (fixtures.dx06, policies.dx06,
             'Win this turn against a Mage. Either secret is possible. The sandbox permits '
             'repeated cards in your deck. Starting minions and attack buffs were granted.'),
    'DX07': (fixtures.dx07, policies.dx07,
             'Win this turn. There are no secrets. Either order of your last two cards is '
             'possible. All starting minions are scenario grants in the logged order.'),
    'DX08': (fixtures.dx08, policies.dx08,
             'Win this turn as Priest against a Hunter with one trap. Either trap in the '
             'advertised pool and either remaining card order are possible. Starting minions '
             'were granted directly; the board includes all active auras.'),
    'DX09': (fixtures.dx09, policies.dx09,
             'Win this turn. One Mage secret is active. Either advertised secret can occur '
             'with either order of your last two cards. Starting minions are scenario grants.'),
    'DX10': (fixtures.dx10, policies.dx10,
             'Win this turn. One Mage secret is active. Either advertised secret can occur '
             'with either order of your last two cards. All starting minions are scenario '
             'grants. Cards drawn from the deck are logged.'),
}
