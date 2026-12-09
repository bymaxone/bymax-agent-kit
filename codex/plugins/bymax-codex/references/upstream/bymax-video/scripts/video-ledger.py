#!/usr/bin/env python3
"""Keep the record of every paid or external tool use a video asked for.

Layer: plugin helper script of /bymax-video:video and /bymax-video:generate (the spend gate).
A paid call needs an approval line first: what the tool is for, the estimate and the
words the user answered with. `spend` records what a call cost against that line and
refuses a line that does not exist or an amount past what was approved, so a second
approval is asked instead of assumed. The file is the evidence the final report
reads its totals from.

The approval is read from a JSON file written with the file tool, because the
user's words are data and must never become shell source:
  {"tool": "runway", "purpose": "narration, 80 words", "estimate": 5,
   "unit": "credits", "answer": "the words the user answered with"}

Usage: video-ledger.py approve <ledger.json> --request <approval.json>
       video-ledger.py spend <ledger.json> --id <n> --actual <number> [--task <id>] [--failed]
       video-ledger.py status <ledger.json>
Exit status: 0 on success, 1 when a spend is refused, 2 on an unreadable ledger.
"""
import argparse
import json
import math
import pathlib
import sys

REQUEST = ('tool', 'purpose', 'estimate', 'unit', 'answer')


def load(path):
    """The ledger's lines; an absent file is an empty ledger."""
    file = pathlib.Path(path)
    return json.loads(file.read_text()) if file.is_file() else []


def save(path, lines):
    """Write the ledger whole."""
    file = pathlib.Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(lines, ensure_ascii=False, indent=1) + '\n')


def approve(lines, tool, purpose, estimate, unit, answer):
    """Add an approval line and return its id; an empty answer is not an approval."""
    if not answer.strip():
        raise ValueError('an approval needs the words the user answered with')
    if not math.isfinite(estimate) or estimate <= 0:
        raise ValueError('an approval needs an estimate above zero')
    line = {'id': len(lines) + 1, 'tool': tool, 'purpose': purpose, 'estimate': estimate,
            'unit': unit, 'answer': answer.strip(), 'spends': []}
    lines.append(line)
    return line['id']


def spent(line):
    """What a line has cost so far; a failed call still counts, since providers rarely refund."""
    return sum(s['actual'] for s in line['spends'])


def spend(lines, ident, actual, task='', failed=False):
    """Record a call against its approval; refuse an unknown line or an amount past the estimate."""
    line = next((entry for entry in lines if entry['id'] == ident), None)
    if line is None:
        raise ValueError(f'no approval line {ident}: ask before spending')
    if not math.isfinite(actual) or actual < 0:
        raise ValueError(f'a spend is zero or more, never {actual}: a refund is not recorded as a spend')
    if spent(line) + actual > line['estimate']:
        raise ValueError(f"line {ident} was approved for {line['estimate']} {line['unit']}, "
                         f'{spent(line)} is spent and this call adds {actual}: ask again')
    line['spends'].append({'actual': actual, 'task': task, 'failed': failed})
    return line


def status(lines):
    """One summary row per approval line."""
    return [{'id': entry['id'], 'tool': entry['tool'], 'purpose': entry['purpose'], 'unit': entry['unit'],
             'approved': entry['estimate'], 'spent': spent(entry), 'left': entry['estimate'] - spent(entry),
             'failed_calls': sum(1 for s in entry['spends'] if s['failed'])} for entry in lines]


def run(args):
    """Apply one subcommand to the ledger file."""
    lines = load(args.ledger)
    if args.command == 'approve':
        asked = json.loads(pathlib.Path(args.request).read_text())
        missing = [key for key in REQUEST if key not in asked]
        if missing:
            raise ValueError('the approval file lacks: ' + ', '.join(missing))
        ident = approve(lines, str(asked['tool']), str(asked['purpose']), float(asked['estimate']),
                        str(asked['unit']), str(asked['answer']))
        save(args.ledger, lines)
        print(f'approval line {ident}')
    elif args.command == 'spend':
        spend(lines, args.id, args.actual, args.task, args.failed)
        save(args.ledger, lines)
    for row in status(lines):
        print(f"{row['id']}  {row['tool']}: {row['purpose']} — approved {row['approved']} {row['unit']}, "
              f"spent {row['spent']}, left {row['left']}, failed calls {row['failed_calls']}")


def main(argv=None):
    """Parse the subcommand and report a refusal on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    add = commands.add_parser('approve')
    add.add_argument('ledger')
    add.add_argument('--request', required=True, help='the approval as a JSON file')
    use = commands.add_parser('spend')
    use.add_argument('ledger')
    use.add_argument('--id', type=int, required=True)
    use.add_argument('--actual', type=float, required=True)
    use.add_argument('--task', default='')
    use.add_argument('--failed', action='store_true')
    commands.add_parser('status').add_argument('ledger')
    args = parser.parse_args(argv)
    try:
        run(args)
    except ValueError as refusal:
        print(str(refusal), file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError) as broken:
        print(f'{args.ledger}: {broken}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
