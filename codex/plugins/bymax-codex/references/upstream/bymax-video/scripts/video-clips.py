#!/usr/bin/env python3
"""Find the short clips a long recording holds, and cut the approved ones out of it.

Layer: plugin helper script of /bymax-video:clips.
`candidates` reads the word timings of a long recording (a podcast, a live, a lesson),
joins them into sentences and measures every run of whole sentences that fits the
length asked for: whether it opens on a question or a number, whether its first word
leans on something said before it, how fast it is spoken and how long its longest
pause is. It keeps the best runs that do not overlap and says, for each, why in
numbers. It does not judge meaning: whether a run stands alone and pays off is read
from its text by the agent, and the shortlist is shown to the user before anything is
cut.
`cut` writes one file per approved clip, re-encoded so every cut lands on its time,
with a short audio fade at both ends. The source is never modified.

Usage: video-clips.py candidates <words.json> --out <candidates.json>
                      [--min 20] [--max 60] [--top 10]
       video-clips.py cut <source> <clips.json> --outdir <folder>
                      [--pad 0.04] [--fps 30] [--dry-run]
`clips.json` is the approved list: `[{"id", "start", "end"}]` in seconds of the source.
Exit status: 0 on success, 1 when nothing fits or an approved list is refused, 2 when a
file cannot be read or ffmpeg fails.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

CONNECTIVES = {
    'E', 'ENTÃO', 'MAS', 'PORQUE', 'POIS', 'ISSO', 'AÍ', 'DAÍ', 'TIPO', 'OU', 'QUE', 'ELE',
    'ELA', 'ELES', 'ELAS', 'TAMBÉM', 'AINDA', 'AND', 'SO', 'BUT', 'BECAUSE', 'THAT', 'IT',
    'THIS', 'OR', 'ALSO', 'THEN', 'Y', 'PERO', 'ENTONCES', 'ESO',
}
PACE = (2.2, 3.6)
CALM_PAUSE = 0.8
DEAD_PAUSE = 2.0
FADE = 0.03
WEIGHTS = {'hook': 0.3, 'open': 0.3, 'pace': 0.2, 'pauses': 0.2}


def ends_sentence(word):
    """Whether a word closes a sentence: `stop` when the timings carry it, else `sentence_end`.

    `sentence_end` is also set after a comma or a colon, where a caption breaks and a sentence
    goes on, so a clip read on it would start or end in the middle of a sentence.
    """
    return bool(word['stop']) if 'stop' in word else bool(word.get('sentence_end'))


def sentences(words):
    """Consecutive words up to and including each sentence end; a trailing run counts too."""
    result, current = [], []
    for word in words:
        current.append(word)
        if ends_sentence(word):
            result.append(current)
            current = []
    if current:
        result.append(current)
    return result


def longest_pause(words):
    """The longest silence between two consecutive words, in seconds."""
    gaps = [b['start'] - a['end'] for a, b in zip(words, words[1:])]
    return max(gaps, default=0.0)


def measure(run):
    """Score one run of sentences, each part in [0, 1], with the reason for each in words."""
    words = [w for sentence in run for w in sentence]
    duration = words[-1]['end'] - words[0]['start']
    first = run[0]
    first_word = words[0]['text'].rstrip('?')
    reasons = []

    if first[-1]['text'].endswith('?'):
        hook = 1.0
        reasons.append('opens with a question')
    elif any(re.search(r'\d', w['text']) for w in first):
        hook = 1.0
        reasons.append('opens with a number')
    else:
        hook = 0.5

    if first_word in CONNECTIVES:
        opening = 0.0
        reasons.append(f'first word "{first_word}" leans on what came before')
    else:
        opening = 1.0

    rate = len(words) / duration if duration > 0 else 0.0
    low, high = PACE
    if low <= rate <= high:
        pace = 1.0
    else:
        distance = (low - rate) if rate < low else (rate - high)
        pace = max(0.0, 1.0 - distance / low)
        reasons.append(f'pace {rate:.1f} words/s, outside {low}-{high}')

    pause = longest_pause(words)
    if pause <= CALM_PAUSE:
        pauses = 1.0
    else:
        pauses = max(0.0, (DEAD_PAUSE - pause) / (DEAD_PAUSE - CALM_PAUSE))
        reasons.append(f'longest pause {pause:.1f} s')

    parts = {'hook': hook, 'open': opening, 'pace': pace, 'pauses': pauses}
    score = sum(WEIGHTS[name] * value for name, value in parts.items())
    return {
        'start': round(words[0]['start'], 3),
        'end': round(words[-1]['end'], 3),
        'duration': round(duration, 2),
        'score': round(score, 3),
        'parts': {name: round(value, 3) for name, value in parts.items()},
        'words_per_second': round(rate, 2),
        'longest_pause': round(pause, 2),
        'reasons': reasons,
        'text': ' '.join(w['text'] for w in words),
    }


def runs(groups, shortest, longest):
    """Every run of whole consecutive sentences whose spoken length fits the bounds."""
    found = []
    for first in range(len(groups)):
        for last in range(first, len(groups)):
            duration = groups[last][-1]['end'] - groups[first][0]['start']
            if duration > longest:
                break
            if duration >= shortest:
                found.append(groups[first:last + 1])
    return found


def shortlist(words, shortest=20.0, longest=60.0, top=10):
    """The best-scoring runs that do not overlap, best first; ties go to the earlier run."""
    if shortest <= 0 or longest < shortest:
        raise ValueError('the bounds need 0 < min <= max')
    measured = [measure(run) for run in runs(sentences(words), shortest, longest)]
    measured.sort(key=lambda c: (-c['score'], c['start']))
    chosen = []
    for candidate in measured:
        if len(chosen) == top:
            break
        if all(candidate['end'] <= c['start'] or candidate['start'] >= c['end'] for c in chosen):
            chosen.append(candidate)
    for rank, candidate in enumerate(chosen, 1):
        candidate['rank'] = rank
    return chosen


def is_time(value):
    """Whether a value is a number of seconds; a boolean is not, though Python counts it as an int."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def approved(clips):
    """The reasons to refuse the approved list whole; empty when every entry is safe to cut."""
    seen = set()
    problems = []
    for clip in clips:
        if not isinstance(clip, dict):
            problems.append(f'an entry is not an object: {clip!r}')
            continue
        ident = str(clip.get('id', '')).strip()
        if not ident:
            problems.append('an entry has no id')
            continue
        if ident in seen:
            problems.append(f'id {ident} appears twice')
        seen.add(ident)
        if not re.fullmatch(r'[A-Za-z0-9_-]+', ident):
            problems.append(f'id {ident} must be letters, digits, - or _')
        start, end = clip.get('start'), clip.get('end')
        if not (is_time(start) and is_time(end) and 0 <= start < end):
            problems.append(f'clip {ident} needs 0 <= start < end')
    return problems


def cut_command(source, clip, outdir, pad=0.04, fps=30):
    """One ffmpeg command that re-encodes one clip with a fade at both ends of its sound."""
    start = max(0.0, clip['start'] - pad)
    duration = clip['end'] + pad - start
    fade_out = max(0.0, duration - FADE)
    target = pathlib.Path(outdir) / f"clip-{clip['id']}.mp4"
    return [
        'ffmpeg', '-y', '-v', 'error',
        '-ss', f'{start:.3f}', '-i', str(source), '-t', f'{duration:.3f}',
        '-vf', f'fps={fps}',
        '-af', f'afade=t=in:d={FADE},afade=t=out:st={fade_out:.3f}:d={FADE}',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
        str(target),
    ]


def main(argv=None, runner=subprocess.run):
    """Dispatch the two modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    find = modes.add_parser('candidates')
    find.add_argument('words')
    find.add_argument('--out', required=True)
    find.add_argument('--min', type=float, default=20.0)
    find.add_argument('--max', type=float, default=60.0)
    find.add_argument('--top', type=int, default=10)
    cut = modes.add_parser('cut')
    cut.add_argument('source')
    cut.add_argument('clips')
    cut.add_argument('--outdir', required=True)
    cut.add_argument('--pad', type=float, default=0.04)
    cut.add_argument('--fps', type=int, default=30)
    cut.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)

    if args.mode == 'candidates':
        try:
            words = json.loads(pathlib.Path(args.words).read_text())
        except (OSError, ValueError) as error:
            print(f'cannot read the word timings: {error}', file=sys.stderr)
            return 2
        try:
            chosen = shortlist(words, args.min, args.max, args.top)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        if not chosen:
            print(f'no run of whole sentences lasts between {args.min} and {args.max} s', file=sys.stderr)
            return 1
        pathlib.Path(args.out).write_text(json.dumps(chosen, ensure_ascii=False, indent=1) + '\n')
        for c in chosen:
            why = '; '.join(c['reasons']) or 'no penalty'
            print(f"#{c['rank']} {c['start']:.2f}-{c['end']:.2f} ({c['duration']} s) score {c['score']}: {why}")
        return 0

    try:
        clips = json.loads(pathlib.Path(args.clips).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read the approved list: {error}', file=sys.stderr)
        return 2
    if not isinstance(clips, list) or not clips:
        print('the approved list is empty', file=sys.stderr)
        return 1
    problems = approved(clips)
    if problems:
        print('refused: ' + '; '.join(problems), file=sys.stderr)
        return 1
    outdir = pathlib.Path(args.outdir)
    if not args.dry_run:
        outdir.mkdir(parents=True, exist_ok=True)
    for clip in clips:
        command = cut_command(args.source, clip, outdir, args.pad, args.fps)
        if args.dry_run:
            print(' '.join(command))
            continue
        try:
            runner(command, check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f"ffmpeg could not cut clip {clip['id']}", file=sys.stderr)
            return 2
        print(command[-1])
    return 0


if __name__ == '__main__':
    sys.exit(main())
