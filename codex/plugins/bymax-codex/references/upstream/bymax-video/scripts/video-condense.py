#!/usr/bin/env python3
"""Condense a long teaching recording into short videos that keep what it teaches.

Layer: plugin helper script of /bymax-video:condense.
A masterclass, a course module or a webinar is teaching wrapped in what a live room
needs: a greeting, roll calls, repeated explanations, logistics. Which sentence teaches
and which one wraps is read from the transcript by the agent; this script does what can
be measured around that reading, on the numbered sentences and the measured silences
`video-transcript.py` writes.
`queue` lists the recordings of a folder with the stage each one reached, so a batch
stopped halfway goes on from there. `plan` turns the kept sentences of each video into
the stretches to keep: each end of a stretch is moved into the nearest measured silence,
a long pause inside a stretch is shortened, and every time is put on the frame grid so
picture and sound stay the same length. It refuses a plan that names a sentence that
does not exist, repeats or reorders one inside a video, has videos that together run past the target
length, or leaves a teaching point of the outline with no kept sentence and no stated
reason. `check`
compares the words heard in a rendered video with the words its plan kept and lists the
differences to read. `subtitles` writes the same heard words as subtitle cues, so no
second hearing can leave part of the video without a line; with `--report` and `--id` a
phrase the plan kept and that hearing lacks is put back from the plan and printed. The source is never modified; `video-lesson.py cut` renders
each `<id>.keep.json` written here.

Usage: video-condense.py queue <folder> --project <folder> --out <queue.json>
       video-condense.py plan <sentences.json> <keep.json> --silences <silences.json>
                         --out-dir <folder> [--audio <take.wav>] [--target 1200] [--fps 30]
                         [--max-pause 0.6] [--pause 0.3] [--window 0.4] [--pad 0.04]
       video-condense.py check <folder>/condense.json <id> <words-of-the-cut.json>
                         [--near 1.5] [--min-share 0.9]
       video-condense.py subtitles <words-of-the-cut.json> --out <file.srt> [--chars 42]
                         [--report <folder>/condense.json --id <id>]
`keep.json` is `{"points": [{"point", "sentences": [...]} or {"point", "dropped"}],
"videos": [{"id", "title", "keep": [...], "chapters": [{"sentence", "title"}]}]}`; an
entry of `sentences` or `keep` is a sentence number or an inclusive range such as "12-40".
`--target` is the longest the videos of one recording may last together, in seconds.
`--audio` is the recording's sound as a 16-bit PCM WAV: a cut end with no measured silence
in reach is then placed at the quietest point just before the word that follows it.
`--out-dir` is the plan's own folder: every `*.keep.json`, `*.chapters.json` and
`condense.json` in it is removed before the plan is read, so a refused plan leaves none.
Exit status: 0 on success, 1 when a list or a plan is refused or a rendered video matches
its plan below the share asked for, 2 when a file cannot be read or written.
"""
import argparse
import difflib
import json
import math
import pathlib
import re
import subprocess
import sys
import textwrap
import wave

MAX_SECONDS = 1_000_000.0
IDENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
RANGE = re.compile(r'(\d{1,7})-(\d{1,7})')
MARK = re.compile(r'[\[(*].*[\])*]')
REPORT = 'condense.json'
SUFFIXES = ('.keep.json', '.chapters.json')
VIDEO = ('.mp4', '.mov', '.m4v', '.mkv', '.webm')
LATE = 0.1
DIP_BEFORE = 0.15
DIP_AFTER = 0.05
DIP_SPAN = 0.02
DIP_STEP = 0.005
LOST = '\ufffd'
MISSED = 3
PACE = 0.25
CUE_LINES = 2
CUE_SECONDS = (0.8, 6.0)
CUE_HOLD = 0.85


def is_time(value):
    """Whether a value is a number of seconds a recording can hold; a boolean and NaN are not."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= MAX_SECONDS


def stamp(seconds):
    """mm:ss below an hour, h:mm:ss from an hour."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes:02d}:{secs:02d}'


# --- queue -------------------------------------------------------------------------------

def probe_seconds(path, runner):
    """The length of a media file in seconds."""
    done = runner(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                  check=True, capture_output=True, text=True)
    return float(done.stdout.strip())


def slug(name):
    """A recording's folder name: its file name in lower case, every run of other characters a hyphen."""
    return re.sub(r'[^a-z0-9]+', '-', pathlib.Path(name).stem.lower()).strip('-')


def stage(film):
    """How far a recording got, read from the files its folder holds: new, timed, planned or done."""
    if not (film / 'material' / 'words.json').is_file():
        return 'new'
    try:
        report = json.loads((film / 'condense' / REPORT).read_text())
        idents = [video['id'] for video in report['videos']]
    except (OSError, ValueError, KeyError, TypeError):
        return 'timed'
    done = idents and all(isinstance(ident, str) and IDENT.fullmatch(ident)
                          and (film / 'out' / f'{ident}.mp4').is_file() for ident in idents)
    return 'done' if done else 'planned'


def queue(folder, project, runner):
    """Each recording of a folder with its folder name, length and stage, or the names that collide."""
    rows, problems, seen = [], [], {}
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in VIDEO or path.name.startswith('.'):
            continue
        name = slug(path.name)
        if not name or name in seen:
            problems.append(f'{path.name} and {seen.get(name, "a file with no letters")} would share a folder')
            continue
        seen[name] = path.name
        try:
            seconds = round(probe_seconds(path, runner), 1)
        except (OSError, ValueError, subprocess.CalledProcessError):
            rows.append({'file': path.name, 'slug': name, 'stage': 'unreadable', 'seconds': None})
            continue
        rows.append({'file': path.name, 'slug': name, 'stage': stage(project / name), 'seconds': seconds})
    return rows, problems


# --- plan: reading the lists -------------------------------------------------------------

def silence_problems(silences):
    """Reasons a silence list cannot place a cut; empty when it is a list of ordered stretches."""
    if not isinstance(silences, list):
        return ['the silences must be a list']
    previous_end = 0.0
    for index, quiet in enumerate(silences):
        if not (isinstance(quiet, dict) and is_time(quiet.get('start')) and is_time(quiet.get('end'))
                and previous_end <= quiet['start'] < quiet['end']):
            return [f'silence {index} needs start < end, after the silence before it']
        previous_end = quiet['end']
    return []


def sentence_problems(sentences):
    """Reasons the numbered sentences cannot carry a plan; empty when they are numbered 1..N in time order."""
    if not isinstance(sentences, list) or not sentences:
        return ['the sentences must be a list']
    previous_start = 0.0
    for number, sentence in enumerate(sentences, 1):
        if not (isinstance(sentence, dict) and sentence.get('n') == number and isinstance(sentence.get('text'), str)
                and is_time(sentence.get('start')) and is_time(sentence.get('end'))
                and previous_start <= sentence['start'] <= sentence['end']):
            return [f'sentence {number} needs its number, a text and start <= end, in time order']
        previous_start = sentence['start']
    return []


def expand(entry, count):
    """The sentence numbers one entry names, a number or "a-b" inclusive; None unless they all exist."""
    if isinstance(entry, int) and not isinstance(entry, bool):
        first = last = entry
    elif isinstance(entry, str) and RANGE.fullmatch(entry.strip()):
        first, last = (int(part) for part in RANGE.fullmatch(entry.strip()).groups())
    else:
        return None
    return list(range(first, last + 1)) if 1 <= first <= last <= count else None


def numbers(entries, count, what, problems):
    """Every sentence number a list of entries names, ascending; one problem per entry that cannot be read."""
    if not isinstance(entries, list) or not entries:
        problems.append(f'{what} names no sentence')
        return []
    found = []
    for entry in entries:
        chunk = expand(entry, count)
        if chunk is None:
            problems.append(f'{what}: {entry!r} is not a sentence or a range between 1 and {count}')
        elif found and chunk[0] <= found[-1]:
            problems.append(f'{what}: {entry!r} repeats a sentence or goes back in the recording')
        else:
            found += chunk
    return found


def text_of(item, key):
    """A non-empty string field of a plan entry, stripped; empty when it is missing or not a string."""
    value = item.get(key) if isinstance(item, dict) else None
    return value.strip() if isinstance(value, str) else ''


def read_videos(plan, count, problems):
    """Each video of the plan as its id, title, kept sentence numbers and chapters; problems gain the refusals."""
    listed = plan.get('videos')
    if not isinstance(listed, list) or not listed:
        problems.append('the plan lists no video')
        return []
    videos, seen = [], set()
    for index, item in enumerate(listed, 1):
        ident, title = text_of(item, 'id'), text_of(item, 'title')
        if not IDENT.fullmatch(ident) or ident in seen or not title:
            problems.append(f'video {index} needs a title and its own id of letters, digits, - or _')
            continue
        seen.add(ident)
        kept = numbers(item.get('keep'), count, f'video {ident}', problems)
        chapters = read_chapters(item.get('chapters', []), kept, ident, problems)
        videos.append({'id': ident, 'title': title, 'kept': kept, 'chapters': chapters})
    return videos


def read_chapters(listed, kept, ident, problems):
    """The chapters of one video as (sentence, title), each opening on a kept sentence, the first on the first."""
    if not isinstance(listed, list):
        problems.append(f'video {ident}: the chapters must be a list')
        return []
    chapters, kept_set = [], set(kept)
    for item in listed:
        number, title = (item.get('sentence') if isinstance(item, dict) else None), text_of(item, 'title')
        if not isinstance(number, int) or isinstance(number, bool) or number not in kept_set or not title:
            problems.append(f'video {ident}: a chapter needs a title and a kept sentence, not {number!r}')
        elif chapters and number <= chapters[-1][0]:
            problems.append(f'video {ident}: chapter "{title}" does not come after the one before it')
        else:
            chapters.append((number, title))
    if chapters and kept and chapters[0][0] != kept[0]:
        problems.append(f'video {ident}: the first chapter must open on its first kept sentence, {kept[0]}')
    return chapters


def read_points(plan, count, kept, problems):
    """The outline with how much of each point is kept; a point neither kept nor explained is a problem."""
    listed = plan.get('points')
    if not isinstance(listed, list) or not listed:
        problems.append('the plan has no outline of teaching points')
        return []
    points = []
    for index, item in enumerate(listed, 1):
        name, reason = text_of(item, 'point'), text_of(item, 'dropped')
        has_sentences = isinstance(item, dict) and 'sentences' in item
        if not name or has_sentences == bool(reason):
            problems.append(f'point {index} needs a name and either its sentences or why it is dropped')
            continue
        if reason:
            points.append({'point': name, 'dropped': reason})
            continue
        taught = numbers(item['sentences'], count, f'point "{name}"', problems)
        held = [number for number in taught if number in kept]
        if taught and not held:
            problems.append(f'point "{name}" has no kept sentence and no reason for being dropped')
        points.append({'point': name, 'sentences': len(taught), 'kept': len(held)})
    return points


# --- plan: from sentences to stretches ---------------------------------------------------

def runs(kept):
    """Consecutive sentence numbers as (first, last) pairs."""
    found = []
    for number in kept:
        if found and number == found[-1][1] + 1:
            found[-1][1] = number
        else:
            found.append([number, number])
    return [tuple(pair) for pair in found]


def nearest_silence(silences, moment, window, allowed):
    """The measured silence closest to a moment among those allowed, when one lies within the window."""
    best, best_distance = None, window
    for quiet in silences:
        distance = max(quiet['start'] - moment, moment - quiet['end'], 0.0)
        if distance <= best_distance and allowed(quiet) and (best is None or distance < best_distance):
            best, best_distance = quiet, distance
    return best


def quietest(sound, moment):
    """The middle of the quietest 20 ms just before a word's start, in a 16-bit PCM WAV; None when it cannot be read.

    Where two sentences run together there is no measured silence to cut in, and a word's
    time is where it starts. The dip between the two words lies just before that, so the
    search runs from 0.15 s before the moment to 0.05 s after it. Measured on the 304 part
    ends of one class: cut at the word time, 45 sat in sound; searching 0.15 s back, 26;
    searching 0.2 s back gained one more and cut the short last word of two more sentences.
    """
    if sound is None or sound.getsampwidth() != 2:
        return None
    rate, channels = sound.getframerate(), sound.getnchannels()
    begin = max(0, int((moment - DIP_BEFORE) * rate))
    sound.setpos(min(begin, sound.getnframes()))
    samples = memoryview(sound.readframes(int((DIP_BEFORE + DIP_AFTER) * rate))).cast('h')
    span, step = int(DIP_SPAN * rate) * channels, max(1, int(DIP_STEP * rate)) * channels
    if len(samples) < span:
        return None
    energy = [(sum(value * value for value in samples[offset:offset + span]), offset)
              for offset in range(0, len(samples) - span + 1, step)]
    offset = min(energy)[1]
    return (begin + (offset + span / 2) / channels) / rate


def stretch(first, last, silences, options):
    """One run of kept sentences as source times, each end moved into the measured silence beside it.

    A silence holding the middle of the run could serve both ends and leave nothing between
    them, so the start only takes a silence that ends before the middle and the end only
    one that begins after it. A silence that begins after the first kept word has started
    is a pause inside the sentence, so the start does not take it. Measured on one class:
    "So it's [pause] just a myth" began at the pause and lost "So it's"; with the rule the
    kept words lost at 170 run ends went from two "it's" and two closing "right?" to the
    two "right?", and as many part ends sat in sound as before, 23 of 286. An end with no silence in reach goes to the quietest point
    just before the word that follows it when the sound was given, and else keeps its word
    time; either way it is named in the third value.
    """
    middle = (first['start'] + last['end']) / 2
    lead = nearest_silence(silences, first['start'], options.window,
                           lambda quiet: quiet['end'] <= middle and quiet['start'] <= first['start'] + LATE)
    tail = nearest_silence(silences, last['end'], options.window,
                           lambda quiet: quiet['start'] >= middle)
    sound = getattr(options, 'sound', None)
    dips = (None if lead else quietest(sound, first['start']), None if tail else quietest(sound, last['end']))
    start = max(lead['start'], lead['end'] - options.pause / 2) if lead else max(0.0, first['start'] - options.pad)
    end = min(tail['end'], tail['start'] + options.pause / 2) if tail else last['end'] + options.pad
    start = dips[0] if dips[0] is not None else start
    dipped = (dips[0] is not None, dips[1] is not None and dips[1] > start)
    end = dips[1] if dipped[1] else end
    placed = ('cut at the word time', 'cut at the quietest point before the next word')
    loose = [{'sentence': sentence['n'], 'side': side, 'at': round(moment, 2),
              'why': f'no measured silence in reach; {placed[took]}'}
             for sentence, side, moment, hit, took in ((first, 'start', start, lead, dipped[0]),
                                                       (last, 'end', end, tail, dipped[1])) if not hit]
    return start, end, loose


def tighten(start, end, silences, options):
    """A stretch split around every silence inside it longer than the longest pause allowed."""
    parts, cursor = [], start
    for quiet in silences:
        if quiet['start'] <= start or quiet['end'] >= end or quiet['end'] - quiet['start'] <= options.max_pause:
            continue
        parts.append((cursor, quiet['start'] + options.pause / 2))
        cursor = quiet['end'] - options.pause / 2
    parts.append((cursor, end))
    return parts


def on_grid(parts, fps):
    """Stretches moved onto whole frames, never overlapping, so picture and sound cut to one length."""
    snapped, previous_end = [], 0
    for start, end in parts:
        first = max(previous_end, math.floor(start * fps + 1e-6))
        last = max(first + 1, math.ceil(end * fps - 1e-6))
        snapped.append((first, last))
        previous_end = last
    return [{'start': round(first / fps, 6), 'end': round(last / fps, 6)} for first, last in snapped]


def out_time(keep, moment):
    """Where a source moment lands in the condensed video: the kept time before it."""
    total = 0.0
    for part in keep:
        if moment <= part['start']:
            break
        total += min(moment, part['end']) - part['start']
    return total


def rushed_ends(first, last, by_number):
    """The ends of a run that fall between two sentences the transcript marked: the time between them is not known."""
    return [{'sentence': number, 'side': side, 'at': round(by_number[number][key], 2),
             'why': 'the time between this sentence and the cut one beside it is not known'}
            for side, number, neighbour, key in (('start', first, first - 1, 'start'), ('end', last, last + 1, 'end'))
            if all(by_number.get(each, {}).get('rushed') for each in (number, neighbour))]


def build_video(video, by_number, silences, options):
    """One video's kept stretches, its length, the times of its cuts and chapters, and its loose ends."""
    parts, loose = [], []
    for first, last in runs(video['kept']):
        start, end, unsnapped = stretch(by_number[first], by_number[last], silences, options)
        if parts and start < parts[-1][1]:
            start = max(start, by_number[first]['start'])
            parts[-1] = (parts[-1][0], min(parts[-1][1], start))
        parts += tighten(start, end, silences, options)
        loose += unsnapped + rushed_ends(first, last, by_number)
    keep = on_grid(parts, options.fps)
    duration = sum(part['end'] - part['start'] for part in keep)
    joins, total = [], 0.0
    for part in keep[:-1]:
        total += part['end'] - part['start']
        joins.append(round(total, 3))
    chapters = [{'start': round(out_time(keep, max(keep[0]['start'], by_number[number]['start'])), 3), 'title': title}
                for number, title in video['chapters']]
    if chapters:
        chapters[0]['start'] = 0
    return {'id': video['id'], 'title': video['title'], 'duration': round(duration, 3),
            'sentences': video['kept'], 'joins': joins, 'loose': loose, 'chapters': chapters, 'keep': keep}


def build_plan(sentences, silences, plan, options):
    """The built videos and the outline, or the reasons the plan is refused."""
    problems = []
    if not isinstance(plan, dict):
        return None, ['the plan must be an object with points and videos']
    count = len(sentences)
    videos = read_videos(plan, count, problems)
    kept = {number for video in videos for number in video['kept']}
    points = read_points(plan, count, kept, problems)
    if problems:
        return None, problems
    by_number = {sentence['n']: sentence for sentence in sentences}
    built = [build_video(video, by_number, silences, options) for video in videos]
    total = sum(video['duration'] for video in built)
    if total > options.target:
        lengths = ', '.join(f"{video['id']} {stamp(video['duration'])}" for video in built)
        problems.append(f'the videos last {stamp(total)} together ({lengths}), '
                        f'{stamp(total - options.target)} past the target {stamp(options.target)}')
    source = sentences[-1]['end'] - sentences[0]['start']
    return {'source_seconds': round(source, 3), 'target': options.target, 'fps': options.fps,
            'duration': round(total, 3), 'videos': built, 'points': points}, problems


def clear(folder):
    """Remove what an earlier plan left in the plan's folder, so only this run's files can be rendered."""
    for path in folder.iterdir():
        if path.is_file() and (path.name == REPORT or path.name.endswith(SUFFIXES)):
            path.unlink()


def write_plan(folder, report, sentences):
    """Write each video's kept stretches and chapters, then the report that names them."""
    by_number = {sentence['n']: sentence['text'] for sentence in sentences}
    for video in report['videos']:
        (folder / f"{video['id']}.keep.json").write_text(json.dumps({'keep': video['keep']}, indent=1) + '\n')
        if video['chapters']:
            (folder / f"{video['id']}.chapters.json").write_text(json.dumps(video['chapters'], indent=1) + '\n')
        video['text'] = ' '.join(by_number[number] for number in video['sentences'])
    (folder / REPORT).write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n')


def describe(report):
    """The lines a reader checks before rendering: each video's length and cuts, then the thin points."""
    kept = report['duration'] / report['source_seconds'] if report['source_seconds'] else 0.0
    lines = [f"{stamp(report['duration'])} in {len(report['videos'])} videos, {kept:.0%} of the "
             f"{stamp(report['source_seconds'])} spoken, against a target of {stamp(report['target'])}"]
    for video in report['videos']:
        share = video['duration'] / report['source_seconds'] if report['source_seconds'] else 0.0
        lines.append(f"{video['id']}: {stamp(video['duration'])} ({share:.0%} of the recording), "
                     f"{len(video['sentences'])} sentences, {len(video['joins'])} cuts, "
                     f"{len(video['loose'])} cut ends to look at")
        lines += [f"  loose {end['side']} of sentence {end['sentence']} at {end['at']} s: {end['why']}"
                  for end in video['loose']]
    for point in report['points']:
        if 'dropped' in point:
            lines.append(f"dropped: {point['point']} ({point['dropped']})")
        elif point['kept'] * 2 < point['sentences']:
            lines.append(f"thin: {point['point']} keeps {point['kept']} of {point['sentences']} sentences")
    return lines


# --- check -------------------------------------------------------------------------------

def word_problems(words):
    """Reasons the word timings cannot be read; empty when every word has a text and its two times."""
    if not isinstance(words, list) or not words:
        return ['the word timings must be a list of words']
    for index, word in enumerate(words):
        if not (isinstance(word, dict) and isinstance(word.get('text'), str)
                and is_time(word.get('start')) and is_time(word.get('end')) and word['start'] <= word['end']):
            return [f'word {index} needs a text and 0 <= start <= end']
    return []


def is_speech(word):
    """Whether a timed word is something said: a music or noise mark the speech model writes is not."""
    text = word['text'].strip()
    return bool(re.search(r'\w', text)) and not MARK.fullmatch(text)


def tokens(text):
    """The words of a text as compared: upper case, punctuation dropped, apostrophes kept.

    A curly apostrophe is made straight, and so is the mark whisper-cli writes where it
    split one between two tokens (measured: 7 words of 11,481 in an English class, each
    an apostrophe), so LET'S matches however a hearing wrote it.
    """
    return re.sub(r"[^\w']+", ' ', text.upper().replace('\u2019', "'").replace(LOST, "'")).split()


def compare(expected, heard, cuts, near):
    """The share of the kept words heard in order, and the differences to read.

    A difference of `MISSED` words or more is listed anywhere. Where a lost phrase was cannot
    be told: the hearing gives its seconds to a neighbour, and a repeated word lets the
    comparison place it elsewhere. A shorter one is listed if timed within `near` seconds of
    a cut, or if a cut lies between the words around it. Words the plan did not keep lower no
    share, so only this list shows them.
    """
    said = [(token, word['start'], word['end']) for word in heard for token in tokens(word['text'])]
    matcher = difflib.SequenceMatcher(None, expected, [token for token, *_ in said], autojunk=False)
    matched, beside = 0, []
    for tag, first, last, begin, finish in matcher.get_opcodes():
        if tag == 'equal':
            matched += last - first
            continue
        moment = said[min(begin, len(said) - 1)][1] if said else 0.0
        since = said[begin - 1][1] if begin else 0.0
        until = said[finish][2] if finish < len(said) else max(cuts, default=0.0)
        if max(last - first, finish - begin) >= MISSED \
                or any(abs(moment - cut) <= near or since <= cut <= until for cut in cuts):
            beside.append({'at': round(moment, 2), 'kept': ' '.join(expected[first:last]),
                           'heard': ' '.join(token for token, *_ in said[begin:finish])})
    return (matched / len(expected) if expected else 0.0), beside


# --- entry -------------------------------------------------------------------------------

def read_json(path):
    """A JSON file, or None with the reason printed."""
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read {path}: {error}', file=sys.stderr)
        return None


def write_out(path, text):
    """Write a result file, making its folder; False with the reason printed when it cannot be written."""
    try:
        target = pathlib.Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    except OSError as error:
        print(f'cannot write {path}: {error}', file=sys.stderr)
        return False
    return True


def refuse(problems):
    """Print the reasons a list was refused and return the refusal status."""
    print('refused: ' + '; '.join(problems), file=sys.stderr)
    return 1


def run_queue(args, runner):
    """List the recordings of a folder and the stage of each."""
    folder, project = pathlib.Path(args.folder), pathlib.Path(args.project)
    if not folder.is_dir():
        print(f'cannot read the folder {folder}', file=sys.stderr)
        return 2
    try:
        rows, problems = queue(folder, project, runner)
    except OSError as error:
        print(f'cannot read the folder {folder}: {error}', file=sys.stderr)
        return 2
    if problems or not rows:
        return refuse(problems or [f'{folder} holds no video file'])
    if not write_out(args.out, json.dumps(rows, ensure_ascii=False, indent=1) + '\n'):
        return 2
    for row in rows:
        length = stamp(row['seconds']) if row['seconds'] is not None else '?'
        print(f"{row['stage']:<10} {length:>8}  {row['slug']}")
    return 0


def run_plan(args):
    """Build every video of the plan, or refuse it and leave no file a renderer could take."""
    folder = pathlib.Path(args.out_dir)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        clear(folder)
    except OSError as error:
        print(f'cannot write the plan into {folder}: {error}', file=sys.stderr)
        return 2
    sentences, silences, plan = read_json(args.sentences), read_json(args.silences), read_json(args.keep)
    if sentences is None or silences is None or plan is None:
        return 2
    problems = sentence_problems(sentences) or silence_problems(silences)
    if not (0 < args.target <= MAX_SECONDS and 1 <= args.fps <= 240 and 0 <= args.pad <= 1
            and 0 < args.pause <= args.max_pause <= 60 and 0 < args.window <= 5):
        problems = problems or ['the options need target > 0, fps 1-240, 0 < pause <= max-pause, window 0-5 s']
    if problems:
        return refuse(problems)
    args.sound = None
    if args.audio:
        try:
            args.sound = wave.open(args.audio, 'rb')
        except (OSError, EOFError, wave.Error) as error:
            print(f'cannot read {args.audio} as a PCM WAV: {error}', file=sys.stderr)
            return 2
    report, problems = build_plan(sentences, silences, plan, args)
    if args.sound is not None:
        args.sound.close()
    if problems:
        return refuse(problems)
    try:
        write_plan(folder, report, sentences)
    except OSError as error:
        print(f'cannot write the plan into {folder}: {error}', file=sys.stderr)
        return 2
    print('\n'.join(describe(report)))
    return 0


def run_check(args):
    """Compare what a rendered video says with what its plan kept."""
    report, heard = read_json(args.report), read_json(args.words)
    if report is None or heard is None:
        return 2
    videos = report.get('videos') if isinstance(report, dict) else None
    video = next((v for v in videos if isinstance(v, dict) and v.get('id') == args.id), None) \
        if isinstance(videos, list) else None
    if video is None or word_problems(heard) or not isinstance(video.get('text'), str) \
            or not isinstance(video.get('joins'), list) or not is_time(video.get('duration')):
        return refuse([f'the report has no video {args.id}, or the word timings of the cut are not a list of words'])
    share, beside = compare(tokens(video['text']), [word for word in heard if is_speech(word)],
                            [0.0, *(join for join in video['joins'] if is_time(join)), video['duration']], args.near)
    print(f"{share:.1%} of the kept words are heard in order; {len(beside)} differences to read")
    for row in beside:
        print(f"  {stamp(row['at'])} kept \"{row['kept']}\" heard \"{row['heard']}\"")
    return 0 if share >= args.min_share else 1


def cue_text(group):
    """The words of a cue as the model wrote them, with their case and punctuation."""
    return ' '.join(str(word.get('said') or word['text']).strip() for word in group).replace(LOST, "'")


def spread(texts, begin, finish):
    """Words made from plan text, sharing a stretch of time evenly; `I` keeps its capital."""
    step = (finish - begin) / len(texts)
    return [{'text': text, 'said': re.sub(r"^i(?=$|')", 'I', text.lower()), 'sentence_end': False, 'stop': False,
             'start': round(begin + step * index, 3), 'end': round(begin + step * (index + 1), 3)}
            for index, text in enumerate(texts)]


def restored(expected, heard):
    """The heard words with each phrase only the plan holds put back, and those phrases with their times.

    The speech model drops a phrase now and then, and rarely the same one twice. Measured on
    five videos: the hearing of the cut lacked four phrases of seven or more words that were
    in the sound when those seconds were heard alone. Where the plan holds at least
    `MISSED` words more than the hearing does at one place, the plan's words take that
    place: between the word before and the word after, whose time they share. A hearing
    that drops a phrase gives its seconds to the next word (measured: a "So" lasting 2.6 s
    after fourteen dropped words), so the phrase takes back up to a quarter second a word.
    """
    heard = [dict(word) for word in heard]
    owner = [index for index, word in enumerate(heard) for _ in tokens(word['text'])]
    said = [token for word in heard for token in tokens(word['text'])]
    result, taken, done = [], [], 0
    for tag, first, last, begin, finish in difflib.SequenceMatcher(None, expected, said, autojunk=False).get_opcodes():
        if tag == 'equal' or (last - first) - (finish - begin) < MISSED:
            continue
        start = owner[begin] if begin < len(owner) else len(heard)
        stop = owner[finish - 1] + 1 if finish > begin else start
        result += heard[done:start]
        lead = [''] if stop == start and result else []
        texts = lead + expected[first:last]
        opens = heard[start]['start'] if stop > start else (result[-1]['start'] if result else 0.0)
        after = heard[stop]['start'] if stop < len(heard) else (heard[-1]['end'] if heard else 0.0)
        if stop < len(heard) and after - opens < PACE * len(texts):
            after = max(after, min(opens + PACE * len(texts), heard[stop]['end'] - PACE))
            heard[stop]['start'] = round(after, 3)
        fresh = spread(texts, opens, after)[len(lead):]
        if lead:
            result[-1]['end'] = fresh[0]['start']
        result += fresh
        taken.append({'at': fresh[0]['start'], 'words': ' '.join(expected[first:last])})
        done = stop
    return result + heard[done:], taken


def group_cues(words, width):
    """Timed words in cues: each word in one cue, in order, a cue never past two lines.

    A cue closes where a sentence ends once it holds half a line, when the next word would
    not fit, or when it would stay on screen past six seconds. A cue that lasts under 0.8 s
    joins the one before it when the two still fit.
    """
    shortest, longest = CUE_SECONDS
    groups, current = [], []
    for word in words:
        grown = current + [word]
        if current and (len(textwrap.wrap(cue_text(grown), width)) > CUE_LINES
                        or word['end'] - current[0]['start'] > longest):
            groups.append(current)
            grown = [word]
        current = grown
        if word.get('stop') and len(cue_text(current)) >= width // 2:
            groups.append(current)
            current = []
    groups += [current] if current else []
    joined = []
    for group in groups:
        both = joined[-1] + group if joined else group
        if joined and group[-1]['end'] - group[0]['start'] < shortest \
                and len(textwrap.wrap(cue_text(both), width)) <= CUE_LINES \
                and both[-1]['end'] - both[0]['start'] <= longest:
            joined[-1] = both
        else:
            joined.append(group)
    return joined


def srt_stamp(seconds):
    """A time as a subtitle file writes it: hours, minutes, seconds and milliseconds."""
    whole = int(round(seconds * 1000))
    return f'{whole // 3600000:02d}:{whole // 60000 % 60:02d}:{whole // 1000 % 60:02d},{whole % 1000:03d}'


def run_subtitles(args):
    """Write the words heard in a rendered video as subtitle cues."""
    heard = read_json(args.words)
    if heard is None:
        return 2
    if word_problems(heard) or not 20 <= args.chars <= 80:
        return refuse(['the word timings of the cut are not a list of words, or --chars is not between 20 and 80'])
    spoken, taken = [word for word in heard if is_speech(word)], []
    if not spoken:
        return refuse(['no spoken word to write as a subtitle'])
    if args.report:
        report = read_json(args.report)
        if report is None:
            return 2
        videos = report.get('videos') if isinstance(report, dict) else None
        video = next((v for v in videos if isinstance(v, dict) and v.get('id') == args.id), None) \
            if isinstance(videos, list) else None
        if video is None or not isinstance(video.get('text'), str):
            return refuse([f'the report has no video {args.id}'])
        spoken, taken = restored(tokens(video['text']), spoken)
    groups = group_cues(spoken, args.chars)
    for row in taken:
        print(f"  {stamp(row['at'])} taken from the plan: {row['words'].lower()}")
    for word in spoken:
        if LOST in str(word.get('said') or word['text']):
            print(f"  {stamp(word['start'])} a character the speech model lost is written as an apostrophe: {cue_text([word])}")
    blocks = []
    for index, group in enumerate(groups):
        last = group[-1]['end']
        end = min(groups[index + 1][0]['start'], last + CUE_SECONDS[0]) if index + 1 < len(groups) \
            else max(last, group[0]['start'] + CUE_HOLD)
        blocks.append(f"{index + 1}\n{srt_stamp(group[0]['start'])} --> {srt_stamp(end)}\n"
                      + '\n'.join(textwrap.wrap(cue_text(group), args.chars)))
    if not write_out(args.out, '\n\n'.join(blocks) + '\n'):
        return 2
    print(f'{len(groups)} cues from {sum(len(group) for group in groups)} words: {args.out}')
    return 0


def main(argv=None, runner=subprocess.run):
    """Dispatch the modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    listing = modes.add_parser('queue')
    listing.add_argument('folder')
    listing.add_argument('--project', required=True)
    listing.add_argument('--out', required=True)
    plan = modes.add_parser('plan')
    plan.add_argument('sentences')
    plan.add_argument('keep')
    plan.add_argument('--silences', required=True)
    plan.add_argument('--out-dir', required=True)
    plan.add_argument('--target', type=float, default=1200.0)
    plan.add_argument('--fps', type=float, default=30.0)
    plan.add_argument('--max-pause', type=float, default=0.6)
    plan.add_argument('--pause', type=float, default=0.3)
    plan.add_argument('--window', type=float, default=0.4)
    plan.add_argument('--pad', type=float, default=0.04)
    plan.add_argument('--audio')
    check = modes.add_parser('check')
    check.add_argument('report')
    check.add_argument('id')
    check.add_argument('words')
    check.add_argument('--near', type=float, default=1.5)
    check.add_argument('--min-share', type=float, default=0.9)
    subtitles = modes.add_parser('subtitles')
    subtitles.add_argument('words')
    subtitles.add_argument('--out', required=True)
    subtitles.add_argument('--chars', type=int, default=42)
    subtitles.add_argument('--report')
    subtitles.add_argument('--id')
    args = parser.parse_args(argv)
    if args.mode == 'subtitles':
        return run_subtitles(args)
    if args.mode == 'queue':
        return run_queue(args, runner)
    if args.mode == 'plan':
        return run_plan(args)
    return run_check(args)


if __name__ == '__main__':
    sys.exit(main())
