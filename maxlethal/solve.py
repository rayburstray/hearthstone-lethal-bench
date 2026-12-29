"""Print the certified reference line of one MX puzzle, move by move.

    python3 -m maxlethal.solve MX03

The line comes from the public reference policy, and every event shown is the
engine's own log. Meant for discussing a puzzle, never for the model's context.
"""
import argparse

from engine import board, step
from puzzles import MAXLETHAL_IDS, get_puzzle
from verifier import run_policy

NOTABLE = ('death', 'deathrattle', 'summon', 'fatigue', 'countered', 'secret', 'return')


def _one(pid, world, puzzle):
    final, trace, _ = run_policy(puzzle, world)
    view = board(world)
    secret = f", secret {world.secrets[0]}" if world.secrets else ''
    rows = [f"{pid}: turn {world.turn}, mana {view['mana']}, you {view['hero_health']}, "
            f"enemy {view['enemy_health']}+{view['enemy_armor']}{secret}, power {view['hero_power']}"]
    game = world
    for index, move in enumerate(trace, 1):
        before = len(game.history)
        game = step(game, move)
        view = board(game)
        minions = ', '.join(f"{m['name'][:10]} {m['attack']}/{m['health']}" for m in view['friendly'])
        events = '; '.join(e['text'] for e in game.history[before:] if e['type'] in NOTABLE)
        effective = view['enemy_health'] + view['enemy_armor']
        rows.append(f"{index}. {move:36s} enemy {effective:3d} you {view['hero_health']:3d}"
                    f" | {minions}" + (f" | {events}" if events else ''))
    rows.append(f"Outcome: {final.outcome} after {len(trace)} moves.")
    return rows


def solve(pid):
    puzzle = get_puzzle(pid)
    sections = []
    for world in puzzle.worlds:
        sections.append('\n'.join(_one(pid, world, puzzle)))
    return '\n\n'.join(sections)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('puzzle_id', choices=MAXLETHAL_IDS)
    args = parser.parse_args(argv)
    print(solve(args.puzzle_id))


if __name__ == '__main__':
    main()
