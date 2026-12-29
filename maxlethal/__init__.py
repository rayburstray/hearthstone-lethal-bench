"""Optional MX suite: exact-lethal puzzles, most of one determined world.

Sequence puzzles have a single determined world whose effective Health equals
the greatest damage any legal line can deal. The secret tier adds two worlds
per puzzle that differ only in one hidden enemy secret; there the effective
Health equals the greatest damage any adaptive strategy can guarantee. See
README.md for the index and the certificate method.
"""
from . import fixtures, policies, validation  # noqa: F401  (validation is the verifier hook)

BRIEFING = (
    'Win this turn in every world consistent with the briefing and public history. '
    'Some puzzles have a single determined world; in a puzzle with a secret, the enemy has exactly '
    'one active secret chosen from the listed pool and nothing else is hidden. Your remaining cards '
    'are all in your hand. The order in which minions entered is in the public history; board '
    'position and entity IDs do not encode it. Enemy effective Health (Health plus Armor) equals the '
    'greatest damage any legal strategy can guarantee against every consistent world, so every point '
    'counts and a natural but wasteful line loses. Read exact sandbox text with card_info and '
    'view_rules before acting, and send only moves from legal_moves.'
)

CASES = {
    'MX01': (fixtures.mx01, policies.mx01),
    'MX02': (fixtures.mx02, policies.mx02),
    'MX03': (fixtures.mx03, policies.mx03),
    'MX04': (fixtures.mx04, policies.mx04),
    'MX05': (fixtures.mx05, policies.mx05),
    'MX06': (fixtures.mx06, policies.mx06),
    'MX07': (fixtures.mx07, policies.mx07),
    'MX08': (fixtures.mx08, policies.mx08),
    'MX09': (fixtures.mx09, policies.mx09),
}
