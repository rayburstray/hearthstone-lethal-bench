"""Replay a single run or a directory of per-puzzle runs before scoring."""
import argparse
import json
from pathlib import Path

from replay import verify_run
from puzzles import HARD_IDS, CHALLENGE_IDS


def score(directory, challenge=False):
    selected = CHALLENGE_IDS if challenge else HARD_IDS
    directory = Path(directory)
    outputs = [directory] if (directory / 'summary.json').is_file() else [
        directory / pid for pid in selected if (directory / pid / 'summary.json').is_file()]
    results = {}
    for output in outputs:
        for pid, result in verify_run(output)['summary']['puzzles'].items():
            if pid not in selected or pid in results:
                raise ValueError(f'Unexpected puzzle {pid}')
            if 'provider_error' in result['outcome_counts']:
                raise ValueError(f'{pid} has a provider error. Rerun the puzzle before scoring.')
            results[pid] = result
    missing = sorted(set(selected) - results.keys())
    if missing:
        raise ValueError(f'Missing puzzles {missing}')
    failed = sorted(pid for pid, r in results.items() if not r['all_won'])
    return {'puzzles': len(selected), 'failed': failed, 'failure_rate': len(failed) / len(selected),
            'worlds': sum(r['world_count'] for r in results.values()),
            'worlds_won': sum(r['outcome_counts'].get('win', 0) for r in results.values()),
            'above_30_percent': len(failed) * 10 > 3 * len(selected),
            'outcomes': {pid: r['outcome_counts'] for pid, r in results.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory')
    parser.add_argument('--challenge', action='store_true', help='Use MT02, MT03, MT07, MT08 and MT09.')
    args = parser.parse_args()
    print(json.dumps(score(args.directory, args.challenge), indent=2, sort_keys=True))
