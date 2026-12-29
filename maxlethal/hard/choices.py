"""Full-hand variants for five MH positions. Verify feasibility, not optimality."""
from dataclasses import replace
import re

from . import worlds, certificate, policy
from ..fixtures import Scene

BRIEFING = (
    'Win this turn in every world consistent with public history. The opponent has exactly '
    'one active secret chosen from the listed pool. There are no cards left in your deck. '
    'The order in which minions entered is in the public history. Some cards can be left '
    'unused. Read exact sandbox text with card_info and view_rules before acting, and send '
    'only moves from legal_moves.'
)

ADDITIONS = {
    'MT02': ('Crazed Alchemist', 'Defile', 'Mirror Shard', 'Defender of Argus'),
    'MT03': ('Phase Anchor', 'Crazed Alchemist', 'Mirror Shard', 'Wild Pyromancer'),
    'MT07': ('Crazed Alchemist', 'Abusive Sergeant', 'Betrayal', 'Kobold Geomancer', 'Mirror Shard'),
    'MT08': ('Crazed Alchemist', 'Dire Wolf Alpha', 'Mirror Shard', 'Phase Anchor'),
    'MT09': ('Crazed Alchemist', 'Wild Pyromancer', 'Dire Wolf Alpha', 'Phase Anchor'),
}


def build(pid):
    source = 'MH' + pid[2:]
    proof = certificate(source)
    roots = worlds(source, proof['hp'])
    scene = Scene()
    scene.game = roots[0]
    scene.grant(*ADDITIONS[pid])
    # Avoid grouping the new choices at the end of the hand.
    hand = tuple(sorted(scene.game.hand, key=lambda h: h.name))
    games = tuple(replace(scene.game, secrets=g.secrets, hand=hand) for g in roots)

    # Granting cards shifts the IDs assigned to future summons by the engine.
    def shift(match):
        number = int(match[2])
        if number >= roots[0].next_id:
            number += len(ADDITIONS[pid])
        return match[1] + str(number)

    paths = [[re.sub(r'\b([fe])(\d+)\b', shift, m) for m in line] for line in proof['paths']]
    return games, policy(games, paths)
