#!/usr/bin/env python3
"""Check a film's script before it is recorded: the beats and their order, how long each runs, and what backs every claim.

Layer: plugin helper script of /bymax-video:script (writing the script).
The script is a JSON file: `format` (reel, ugc or vsl), `rate` (spoken words a second),
optionally `length` (seconds the film should run), `beats` (each with a `kind`, the
`spoken` words and the `on_screen` words) and `claims` (each with what it `says`, its
`source`, and for a testimonial its `permission`). The command estimates the time of
every beat from its word count, and refuses a script whose required beats are missing
or out of order, whose figures have no sourced claim behind them, or whose testimonial
or guarantee has nothing on file. A beat that draws a list the voice walks through (the days
of a week, the steps of a plan) names it in `list`: one entry per item on screen, each with
what is `shown` and the word `spoken` for it; an item the voice never names is refused, because
a viewer hears the list skip what the screen shows. A beat may name the questions it `opens`
in the viewer's head and the ones it `closes` (a line, or a list of lines): a question no later
beat answers is refused, and so is an answer to a question no earlier beat opened; a stretch
before the last beat that neither waits on a question nor opens one is reported for a person to look at. A figure is matched as it is written: a sourced claim
that states the same figure backs it, whatever that claim measures, so the claims list is
still read by a person. What only a person can judge, such as whether the hook is any
good, it does not grade.

Usage: video-script.py check <script.json> [--retention] [--json]
Use --retention for production. The retention map is defined in skills/script/references/retention.md.
A supplied map is always checked, including when reading a draft.
"""
import argparse
import json
import pathlib
import re
import sys

KINDS = ('hook', 'problem', 'failed', 'story', 'mechanism', 'solution', 'demo', 'value', 'proof',
         'offer', 'objection', 'guarantee', 'call')
REQUIRED = {
    'reel': (('hook',), ('call',)),
    'ugc': (('hook',), ('solution', 'demo', 'value'), ('call',)),
    'vsl': (('hook',), ('problem',), ('mechanism',), ('proof',), ('offer',), ('call',)),
}
HOOK_SECONDS = {'reel': 3.0, 'ugc': 3.0, 'vsl': 10.0}
HOOK_WORDS_ON_SCREEN = 6
LENGTH_SLACK = 0.10
IDLE_SECONDS = {'reel': 6.0, 'ugc': 6.0, 'vsl': 30.0}
FIGURE = re.compile(r'\d[\d.,]*\d|\d')


def line(value):
    """A field as text: anything that is not a string counts as empty."""
    return value if isinstance(value, str) else ''


def words(text):
    """How many words a line has when spoken."""
    return len(line(text).split())


def timed(beats, rate):
    """Each beat with the seconds its spoken words take and its share of the whole."""
    seconds = [words(beat.get('spoken')) / rate for beat in beats]
    total = sum(seconds)
    return [{'kind': line(beat.get('kind')), 'words': words(beat.get('spoken')), 'seconds': round(length, 1),
             'share': round(length / total, 3) if total else 0.0} for beat, length in zip(beats, seconds)], total


def either(slot):
    """A place in the order as a person reads it: its one kind, or the kinds any of which fills it."""
    return slot[0] if len(slot) == 1 else f"{', '.join(slot[:-1])} or {slot[-1]}"


def order_failures(kinds, form, clean_end=False):
    """The places of the order that no beat fills, or that are filled only before the place they must follow."""
    failures, at = [], 0
    for index, slot in enumerate(REQUIRED[form]):
        if form == 'reel' and slot == ('call',) and clean_end and 'call' not in kinds:
            continue
        later = [kinds.index(kind, at) for kind in slot if kind in kinds[at:]]
        if not any(kind in kinds for kind in slot):
            failures.append(f'no {either(slot)} beat: a {form} script needs one')
        elif not later:
            failures.append(f'the {either(slot)} beat comes too early: in a {form} script it follows {either(REQUIRED[form][index - 1])}')
        else:
            at = min(later) + 1
    return failures


def figures(beats):
    """Every figure the script says or shows, with the beat it is in."""
    found = []
    for number, beat in enumerate(beats, 1):
        for text in (beat.get('spoken'), beat.get('on_screen')):
            found += [(figure, number) for figure in FIGURE.findall(line(text))]
    return found


def claim_failures(script):
    """Figures with no sourced claim behind them, and testimonials or guarantees with nothing on file."""
    claims = script.get('claims', [])
    backed = ' '.join(line(claim.get('says')) for claim in claims if line(claim.get('source')).strip())
    known = set(FIGURE.findall(backed))
    failures = [f'beat {beat}: the figure {figure} has no claim with a source' for figure, beat in figures(script['beats'])
                if figure not in known]
    for claim in claims:
        says = line(claim.get('says'))
        if not line(claim.get('source')).strip():
            failures.append(f'the claim "{says}" has no source')
        if claim.get('kind') == 'testimonial' and not line(claim.get('permission')).strip():
            failures.append(f'the testimonial "{says}" has no permission on file')
    kinds = [line(beat.get('kind')) for beat in script['beats']]
    if 'guarantee' in kinds and not any(claim.get('kind') == 'guarantee' and line(claim.get('source')).strip()
                                        for claim in claims):
        failures.append('a guarantee is spoken and no guarantee claim names the written terms')
    return failures


def fold(text):
    """A line as it is compared: one case, single spaces."""
    return ' '.join(line(text).casefold().split())


def list_failures(beats):
    """Items a beat draws as a list and its spoken line never names."""
    failures = []
    for number, beat in enumerate(beats, 1):
        entries = beat.get('list', [])
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            failures.append(f'beat {number}: list must be the items on screen, each with what is shown and the word spoken for it')
            continue
        said = fold(beat.get('spoken'))
        for entry in entries:
            shown, word = line(entry.get('shown')).strip(), fold(entry.get('spoken'))
            if not word:
                failures.append(f'beat {number}: the screen lists "{shown}" and the voice never names it')
            elif not re.search(rf'(?<!\w){re.escape(word)}(?!\w)', said):
                failures.append(f'beat {number}: "{shown}" is to be spoken as "{word}" and the spoken line does not say it')
    return failures


def questions(value):
    """The questions a field names, folded: a line is one, a list of lines is several; None when it is neither."""
    if value is None:
        return []
    named = [value] if isinstance(value, str) else value
    if not isinstance(named, list) or not all(isinstance(one, str) and one.strip() for one in named):
        return None
    return [fold(one) for one in named]


def loop_walk(beats):
    """What fails in the questions the beats open and close, and how many the viewer waits on during each beat."""
    failures, waiting, held = [], {}, []
    for number, beat in enumerate(beats, 1):
        before = len(waiting)
        closes, opens = questions(beat.get('closes')), questions(beat.get('opens'))
        if closes is None or opens is None:
            failures.append(f'beat {number}: opens and closes name questions, as a line or a list of lines')
            closes, opens = closes or [], opens or []
        for question in closes:
            if waiting.pop(question, None) is None:
                failures.append(f'beat {number} answers "{question}" and no earlier beat opened it')
        for question in opens:
            waiting.setdefault(question, number)
        held.append(max(before, len(waiting)))
    failures += [f'beat {number} opens "{question}" and no later beat answers it' for question, number in waiting.items()]
    return failures, held


def idle_warnings(rows, held, form):
    """Stretches before the last beat in which the viewer waits on no question, when the script names any."""
    warnings, start, seconds = [], None, 0.0
    spans = [(number, row['seconds'], count) for number, (row, count) in enumerate(zip(rows, held), 1)][:-1]
    for number, length, count in spans + [(len(rows), 0.0, 1)]:
        if count == 0:
            start, seconds = start or number, seconds + length
            continue
        if start and seconds > IDLE_SECONDS[form]:
            warnings.append(f'no question is open from beat {start} to beat {number - 1} ({seconds:.1f} s): '
                            f'over {IDLE_SECONDS[form]:g} s with nothing to wait for in a {form}')
        start, seconds = None, 0.0
    return warnings


def value_failures(plan, beats, call):
    """Check that each promised step delivers something before the call."""
    steps = plan.get('value_beats')
    if not isinstance(steps, list) or not steps or not all(type(i) is int and 1 <= i < call for i in steps):
        return ['value_beats must name one or more beats before the first call']
    if sorted(set(steps)) != steps or plan['payoff_beat'] not in steps:
        return ['list distinct value_beats in order including the payoff']
    errors = []
    for i in steps:
        if not any(line(beats[i - 1].get(key)).strip() for key in ('spoken', 'on_screen', 'action')):
            errors.append(f'beat {i} needs a spoken or visible result')
    if line(plan.get('sequence')).strip():
        return errors
    for start, end in zip(steps, steps[1:]):
        opened = {q for b in beats[start - 1:end - 1] for q in (questions(b.get('opens')) or [])}
        if opened.isdisjoint(questions(beats[end - 1].get('closes')) or []):
            errors.append(f'link value beats {start} and {end} with a question or explain the sequence')
    return errors


def retention_failures(script, kinds):
    """Require a viewer stake, a motivated change and a paid promise before the first call.

    A sales letter repeats its call after the objections, each with a question of its own,
    so the other questions have until the last call.
    """
    plan = script.get('retention')
    if not isinstance(plan, dict):
        return ['a production script needs a retention map']
    errors = [f'retention needs {key}' for key in ('promise', 'anchor', 'change', 'basis', 'payoff')
              if not line(plan.get(key)).strip()]
    call = kinds.index('call') + 1 if 'call' in kinds else len(kinds) + 1
    for key in ('change_beat', 'payoff_beat'):
        number = plan.get(key)
        if type(number) is not int or not 1 <= number < call:
            errors.append(f'{key} must name a beat before the first call')
    if errors:
        return errors
    beats = script['beats']
    errors.extend(value_failures(plan, beats, call))
    last = len(kinds) - kinds[::-1].index('call') if 'call' in kinds else call
    if any(beat.get('opens') or beat.get('closes') for beat in beats[last - 1:]):
        errors.append('resolve every question before the last call')
    opening = questions(beats[0].get('opens')) or []
    if opening:
        answers = questions(beats[plan['payoff_beat'] - 1].get('closes')) or []
        if opening[0] not in answers:
            errors.append('the payoff beat must answer the first question')
    elif not line(plan.get('direct')).strip():
        errors.append('open a question in the hook or explain the direct opening')
    return errors


def check(script, require_retention=False):
    """The whole report: the timed beats, what fails and what a person should look at again."""
    form, rate = script.get('format'), script.get('rate')
    beats = script.get('beats', [])
    if not isinstance(form, str) or form not in REQUIRED:
        return {'ok': False, 'failures': [f'format must be one of {", ".join(REQUIRED)}'], 'warnings': [], 'beats': []}
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or not 0.5 <= rate <= 6:
        return {'ok': False, 'failures': ['rate must be the spoken words a second, between 0.5 and 6'],
                'warnings': [], 'beats': []}
    if not beats:
        return {'ok': False, 'failures': ['the script has no beats'], 'warnings': [], 'beats': []}
    kinds = [line(beat.get('kind')) for beat in beats]
    failures = [f'beat {number}: "{kind}" is not a kind of beat' for number, kind in enumerate(kinds, 1)
                if kind not in KINDS]
    if kinds[0] != 'hook':
        failures.append('the first beat is not the hook')
    plan = script.get('retention')
    clean_end = isinstance(plan, dict) and bool(line(plan.get('ending')).strip())
    failures += order_failures(kinds, form, clean_end)
    failures += claim_failures(script)
    failures += list_failures(beats)
    loop, held = loop_walk(beats)
    failures += loop
    if require_retention or 'retention' in script:
        failures += retention_failures(script, kinds)
    rows, total = timed(beats, rate)
    warnings = idle_warnings(rows, held, form) if any(beat.get('opens') for beat in beats) else []
    if kinds[0] == 'hook':
        if rows[0]['seconds'] > HOOK_SECONDS[form]:
            warnings.append(f'the hook takes {rows[0]["seconds"]} s to say; over {HOOK_SECONDS[form]:g} s for a {form}')
        shown = words(beats[0].get('on_screen'))
        if shown > HOOK_WORDS_ON_SCREEN:
            warnings.append(f'the hook shows {shown} words; over {HOOK_WORDS_ON_SCREEN} is not read at a glance')
    length = script.get('length')
    if isinstance(length, (int, float)) and not isinstance(length, bool) and length > 0 \
            and abs(total - length) > length * LENGTH_SLACK:
        warnings.append(f'the words take {total:.1f} s at {rate:g} a second; the film is meant to run {length:g} s')
    return {'ok': not failures, 'format': form, 'rate': rate, 'seconds': round(total, 1), 'beats': rows,
            'failures': failures, 'warnings': warnings}


def lines(found):
    """The report as the lines a person reads."""
    out = [f'{number:>2}  {row["kind"]:<10} {row["words"]:>4} words  {row["seconds"]:>5.1f} s  {row["share"]:>5.0%}'
           for number, row in enumerate(found['beats'], 1)]
    if found['beats']:
        out.append(f'spoken: {found["seconds"]} s at {found["rate"]:g} words a second')
    out += [f'FAIL  {failure}' for failure in found['failures']]
    out += [f'LOOK  {warning}' for warning in found['warnings']]
    out.append('the script holds: order, time, claims and lists' if found['ok'] else 'the script does not hold yet')
    return out


def main(argv=None):
    """Print the report; exit 1 when the script fails a rule, 2 when the file cannot be read as a script."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    one = sub.add_parser('check')
    one.add_argument('script')
    one.add_argument('--retention', action='store_true')
    one.add_argument('--json', action='store_true')
    opts = parser.parse_args(argv)
    try:
        script = json.loads(pathlib.Path(opts.script).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read {opts.script}: {error}', file=sys.stderr)
        return 2
    if not isinstance(script, dict) or not all(
            isinstance(script.get(key, []), list) and all(isinstance(item, dict) for item in script.get(key, []))
            for key in ('beats', 'claims')):
        print(f'{opts.script} is not a script: an object with a list of beats and a list of claims', file=sys.stderr)
        return 2
    found = check(script, opts.retention)
    print(json.dumps(found, indent=1) if opts.json else '\n'.join(lines(found)))
    return 0 if found['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
