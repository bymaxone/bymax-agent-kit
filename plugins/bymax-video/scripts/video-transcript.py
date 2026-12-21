#!/usr/bin/env python3
"""Time a long recording so its transcript can be trusted: silences, words, numbered sentences.

Layer: plugin helper script of /bymax-video:condense (the transcript of a long recording).
A speech model fed a long file fails in ways a reader of its text cannot see. It can
fall into a loop and write one sentence over minutes of real speech. It can write the
right words with the wrong times, a whole window of speech squeezed into a few seconds.
It can return a stretch with no punctuation at all. A plan written from such a
transcript drops what was said, or cuts somewhere else than it says.
`silences` measures where the recording is quiet. `words` cuts the sound at those
silences into chunks short enough for the model to hear in one window and times each
chunk alone, so whatever the model gets wrong stays inside one chunk: a chunk where it
looped, wrote its prompt back over music, piled its words on one instant or wrote far
fewer words than its voice holds is heard again without the prompt. `sentences` numbers the sentences so a plan names
sentences and never times: it refuses timings that hold a loop, marks a sentence whose
words come faster than speech or that sits beside speech the model skipped, counts a
sentence the model wrote twice in a row as one,
splits an unpunctuated stretch where the speaker paused, and writes into the transcript
every long stretch that has sound and no words.

Usage: video-transcript.py silences <audio> --out <silences.json> [--noise -35] [--min 0.12]
       video-transcript.py words <audio> --silences <silences.json> --model <ggml.bin>
                           --out <words.json> [--language en] [--chunk 25]
                           [--prompt-file <prompt.txt>] [--dtw <preset>]
       video-transcript.py sentences <words.json> --silences <silences.json>
                           --out <sentences.json> --text <transcript.txt> [--longest 15]
`--prompt-file` holds one or two punctuated sentences in the spoken language with the
names and terms of the recording; the model takes its punctuation and spelling from it.
`--dtw` is the alignment preset of the model (`large.v3` for ggml-large-v3.bin): each
word is then timed by where the model's attention reached it, which places cuts far
closer to the voice than the default times.
`sentences.json` is `[{"n", "start", "end", "text", "by_pause", "rushed"}]`. `by_pause` is
true for a unit of an unpunctuated stretch, split where the speaker paused;
the transcript marks its number with `~`. `rushed` is true where the times cannot place a
cut: the words come faster than speech, or the model skipped speech where this sentence
meets its neighbour (more than two seconds of voice between two words there), and then
both carry it. The mark is `!`.
Exit status: 0 on success, 1 when a list is refused or the timings hold a loop, 2 when a
file cannot be read or written, or ffmpeg or the word-timing script fails.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

MAX_SECONDS = 1_000_000.0
SILENCE = re.compile(r'silence_(start|end): (-?[\d.]+)')
MARK = re.compile(r'[\[(*].*[\])*]')
BREATH = 2.0
PAUSE = 0.3
REACH = 0.15
SHORTEST = 2.0
LOOP_CYCLES = 3
LOOP_PERIOD = 40
LOOP_WORDS = 12
RUSH_WORDS = 20
RUSH_SECONDS = 2.5
WORDLESS = 8.0
HELD = 1.0
SKIP_VOICE = 2.0
ECHO_WORDS = 5
THIN_VOICE = 5.0
CHUNK_FLOOR = 8.0
WORDS_SCRIPT = pathlib.Path(__file__).resolve().with_name('video-words.py')


def is_time(value):
    """Whether a value is a number of seconds a recording can hold; a boolean and NaN are not."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= MAX_SECONDS


def stamp(seconds):
    """mm:ss below an hour, h:mm:ss from an hour."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes:02d}:{secs:02d}'


# --- silences ----------------------------------------------------------------------------

def silence_command(audio, noise, shortest):
    """The ffmpeg command whose log names every stretch quieter than the noise level."""
    return ['ffmpeg', '-hide_banner', '-nostats', '-i', str(audio), '-vn',
            '-af', f'silencedetect=noise={noise}dB:d={shortest}', '-f', 'null', '-']


def parse_silences(log):
    """Each closed silence of a silencedetect log as start and end; one still open at the end is left out."""
    found, opened = [], None
    for kind, value in SILENCE.findall(log):
        moment = max(0.0, float(value))
        if kind == 'start':
            opened = moment
        elif opened is not None and moment > opened:
            found.append({'start': round(opened, 3), 'end': round(moment, 3)})
            opened = None
    return found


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


# --- sentences ---------------------------------------------------------------------------

def word_problems(words):
    """Reasons the word timings cannot be numbered; empty when every word has a text and its two times."""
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


def ends_sentence(word):
    """Whether a word closes a sentence: `stop` when the timings carry it, else `sentence_end`."""
    return bool(word['stop']) if 'stop' in word else bool(word.get('sentence_end'))


def pause_after(word, following, silences):
    """How long the speaker pauses between two words: the longest measured silence over the boundary."""
    low, high = word['end'] - REACH, following['start'] + REACH
    return max((quiet['end'] - quiet['start'] for quiet in silences
                if quiet['start'] < high and quiet['end'] > low), default=0.0)


def at_pauses(group, silences):
    """A stretch the model left unpunctuated, split after each word the speaker paused on."""
    near = [quiet for quiet in silences if quiet['end'] > group[0]['start'] and quiet['start'] < group[-1]['end']]
    parts, current = [], []
    for word, following in zip(group, group[1:]):
        current.append(word)
        if word['end'] - current[0]['start'] >= SHORTEST and pause_after(word, following, near) >= PAUSE:
            parts.append(current)
            current = []
    parts.append(current + [group[-1]])
    return parts


def split_sentences(words, silences=(), longest=15.0):
    """The spoken sentences in order, each with its first and last word time.

    A sentence ends at written punctuation. One longer than `longest` seconds is a stretch
    the speech model left unpunctuated: it is split where the speaker paused, and those
    units carry `by_pause`, since a pause can fall in the middle of a sentence. Speech
    the model skipped where two sentences meet marks both. It is looked for only when
    silences were measured, since with none every pause would count as voice.
    """
    groups, current = [], []
    for word in words:
        if not is_speech(word):
            continue
        current.append(word)
        if ends_sentence(word):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    fast, result, edges = rushes(words), [], []
    for group in groups:
        long = group[-1]['end'] - group[0]['start'] > longest
        for part in (at_pauses(group, silences) if long else [group]):
            start, end = part[0]['start'], part[-1]['end']
            result.append({'start': round(start, 3), 'end': round(end, 3),
                           'text': ' '.join(word['text'] for word in part), 'by_pause': long,
                           'rushed': any(begin < end and finish > start for begin, finish in fast)})
            edges.append((part[0]['start'], part[-1]['start']))
    for before, after in (skipped(words, list(silences)) if silences else []):
        for index in unsure_boundary(edges, before, after):
            result[index]['rushed'] = True
    return result


def counted(plain, index, period, cycles):
    """Whether the numbers of a repeated run stay as they are or go up by one each turn; alone, only as they are."""
    worded = any(not text.isdigit() for text in plain[index:index + period])
    for place in range(period):
        turns = [[int(digits) for digits in re.findall(r'\d+', plain[index + turn * period + place])]
                 for turn in range(cycles)]
        steps = {tuple(after - before for before, after in zip(first, second)) for first, second in zip(turns, turns[1:])}
        if len(steps) > 1 or any(step not in ((0, 1) if worded else (0,)) for each in steps for step in each):
            return False
    return True


def loop_span(words):
    """Where the speech model fell into a loop, as its first and last moment; None when it did not.

    A loop is the same run of words three or more times in a row. A model writing its
    prompt back counts up inside it ("part 2", "part 3"), so a number beside a word may
    also go up by one each turn; figures read one after another change by other steps
    and are speech. A speaker repeats a phrase for emphasis, so twelve
    repeated words are the floor (four words three times, three words four times):
    "yeah, yeah, yeah" and a sentence said twice are speech.
    """
    spoken = [word for word in words if is_speech(word)]
    plain = [re.sub(r'[^\w\']+', '', word['text'].upper()) for word in spoken]
    folded = [re.sub(r'\d+', '#', text) for text in plain]
    for index in range(len(plain)):
        for period in range(1, LOOP_PERIOD + 1):
            cycles = max(LOOP_CYCLES, -(-LOOP_WORDS // period))
            if index + cycles * period > len(plain):
                break
            cycle = folded[index:index + period]
            if all(folded[index + turn * period:index + (turn + 1) * period] == cycle for turn in range(1, cycles)) \
                    and counted(plain, index, period, cycles):
                last = index + cycles * period
                while folded[last:last + period] == cycle and counted(plain, last - period, period, 2):
                    last += period
                return spoken[index]['start'], spoken[last - 1]['end']
    return None


def rushes(words):
    """Stretches whose words come faster than anyone speaks: twenty words inside two and a half seconds.

    The speech model reads the audio in windows; when it loses the times of one, it writes
    the window's words squeezed into part of it. The text is right and the times are not.
    """
    spoken = [word for word in words if is_speech(word)]
    found, index = [], 0
    while index + RUSH_WORDS <= len(spoken):
        last = index + RUSH_WORDS - 1
        if spoken[last]['end'] - spoken[index]['start'] >= RUSH_SECONDS:
            index += 1
            continue
        while last + 1 < len(spoken) and spoken[last + 1]['end'] - spoken[last + 2 - RUSH_WORDS]['start'] < RUSH_SECONDS:
            last += 1
        found.append((spoken[index]['start'], spoken[last]['end']))
        index = last + 1
    return found


def skipped(words, silences):
    """Places where the model skipped speech: more than two seconds of voice from one word to the next.

    Nobody holds a word for two seconds. When that much sound lies between two word
    starts, something was said there that the model did not write, and the word after
    the hole is timed early, so a cut beside it would land inside speech. Measured on a
    class: "to justify [four seconds of speech] I don't know", the "I" placed at the
    start of the hole.
    """
    spoken = [word for word in words if is_speech(word)]
    found, cursor = [], 0
    for word, following in zip(spoken, spoken[1:]):
        while cursor < len(silences) and silences[cursor]['end'] <= word['start']:
            cursor += 1
        quiet, index = 0.0, cursor
        while index < len(silences) and silences[index]['start'] < following['start']:
            quiet += min(following['start'], silences[index]['end']) - max(word['start'], silences[index]['start'])
            index += 1
        if following['start'] - word['start'] - quiet > SKIP_VOICE:
            found.append((word['start'], following['start']))
    return found


def unsure_boundary(edges, before, after):
    """The two sentences whose meeting point a hole of skipped speech leaves unknown; none for a hole inside one.

    `edges` holds the start of each sentence's first and last word. A hole between the
    last word of one sentence and the first of the next hides where one ends and the
    other starts. So does a hole right after a sentence's first word, since the model
    puts that word at the start of the hole, and one right before its last word.
    """
    first = max((index for index, (start, _) in enumerate(edges) if start <= before), default=0)
    second = max((index for index, (start, _) in enumerate(edges) if start <= after), default=0)
    if first != second:
        return [first, second]
    if before == edges[first][0] and first > 0:
        return [first - 1, first]
    if after == edges[first][1] and first + 1 < len(edges):
        return [first, first + 1]
    return []


def number_sentences(sentences):
    """The sentences numbered from 1, a sentence written twice in a row counted as one.

    The speech model sometimes writes one spoken sentence twice with the times split
    between the copies, so the pair is one unit: kept whole or cut whole.
    """
    merged = []
    for sentence in sentences:
        if merged and merged[-1]['text'] == sentence['text'] and not sentence['by_pause']:
            merged[-1]['end'] = sentence['end']
            merged[-1]['rushed'] = merged[-1]['rushed'] or sentence['rushed']
        else:
            merged.append(dict(sentence))
    return [{'n': number, **sentence} for number, sentence in enumerate(merged, 1)]


def wordless(words, silences):
    """Stretches of eight seconds or more with sound in them and no word: music, noise, or speech the model lost.

    Read from the words and not from the sentences, since a hole can sit inside one. A word
    timed by alignment ends where the next one starts, which hides the hole after it, so no
    word is taken to last more than a second. Measured on one class: read from the ends as
    written, its 107 s of opening music were not reported.
    """
    spoken = [word for word in words if is_speech(word)]
    ends = [0.0] + [min(word['end'], word['start'] + HELD) for word in spoken]
    found = []
    for begin, finish in zip(ends, [word['start'] for word in spoken]):
        quiet = sum(min(finish, each['end']) - max(begin, each['start']) for each in silences
                    if each['end'] > begin and each['start'] < finish)
        if finish - begin >= WORDLESS and quiet < (finish - begin) / 2:
            found.append((begin, finish))
    return found


def transcript(sentences, unheard=()):
    """One line per sentence with its number and time; `~` marks a unit split at a pause, `!` times that cannot be trusted.

    A blank line marks a long pause, and a line opening with `[--]` a stretch that has
    sound and no words, so a reader of the transcript sees where nothing was written: it
    stands before the sentence it leads to, or after the sentence it lies inside.
    """
    notes = {round(finish, 3): begin for begin, finish in unheard}
    starts = {sentence['start'] for sentence in sentences}
    lines, previous_end = [], None
    for sentence in sentences:
        if sentence['start'] in notes:
            lines.append(f"[--] {stamp(notes[sentence['start']])} to {stamp(sentence['start'])} sound with no words: "
                         'music, noise, or speech the model lost')
        elif previous_end is not None and sentence['start'] - previous_end >= BREATH:
            lines.append('')
        mark = ('~' if sentence['by_pause'] else '') + ('!' if sentence['rushed'] else '')
        lines.append(f"[{sentence['n']}{mark}] {stamp(sentence['start'])} {sentence['text']}")
        lines += [f"[--] {stamp(begin)} to {stamp(finish)} sound with no words inside [{sentence['n']}]: "
                  'music, noise, or speech the model lost'
                  for begin, finish in unheard
                  if sentence['start'] < finish <= sentence['end'] and finish not in starts]
        previous_end = sentence['end']
    return '\n'.join(lines) + '\n'


# --- words -------------------------------------------------------------------------------

def chunk_bounds(silences, duration, longest):
    """The recording cut into chunks no longer than `longest`, each ending in the middle of a measured silence.

    The last pause of a breath or more inside the reach is preferred, then the last
    silence of any length; with none in reach (music, noise) the chunk ends at its
    longest length.
    """
    bounds, start = [], 0.0
    while duration - start > longest:
        inside = [quiet for quiet in silences
                  if start + CHUNK_FLOOR <= (quiet['start'] + quiet['end']) / 2 <= start + longest]
        pauses = [quiet for quiet in inside if quiet['end'] - quiet['start'] >= PAUSE] or inside
        end = round((pauses[-1]['start'] + pauses[-1]['end']) / 2, 3) if pauses else start + longest
        bounds.append((start, end))
        start = end
    return bounds + [(start, duration)]


def time_chunk(audio, start, end, args, runner, prompted):
    """The spoken words of one chunk timed alone, in the recording's time and inside the chunk."""
    with tempfile.TemporaryDirectory() as folder:
        piece, out = pathlib.Path(folder) / 'piece.wav', pathlib.Path(folder) / 'words.json'
        runner(['ffmpeg', '-y', '-v', 'error', '-ss', f'{start:.3f}', '-to', f'{end:.3f}', '-i', str(audio),
                '-vn', '-ar', '16000', '-ac', '1', str(piece)], check=True)
        prompt = ['--prompt-file', str(args.prompt_file)] if prompted and args.prompt_file else []
        prompt += ['--dtw', args.dtw] if args.dtw else []
        done = runner([sys.executable, str(WORDS_SCRIPT), str(piece), '--model', args.model, '--out', str(out),
                       '--language', args.language, '--offset', f'{start:.3f}'] + prompt, capture_output=True)
        if done.returncode == 1:
            return []
        if done.returncode:
            raise subprocess.CalledProcessError(done.returncode, 'video-words.py')
        found = [word for word in json.loads(out.read_text()) if is_speech(word)]
    for word in found:
        word['start'] = round(min(max(word['start'], start), end), 3)
        word['end'] = round(min(max(word['end'], word['start']), end), 3)
    return found


def echoes(words, vocabulary):
    """Whether a chunk's words are the prompt written back: five or more words, all of them the prompt's or numbers."""
    texts = [re.sub(r"[^\w']+", '', word['text'].upper()) for word in words]
    return len(texts) >= ECHO_WORDS and all(text in vocabulary or text.isdigit() for text in texts)


def voiced(start, end, silences):
    """The seconds of a stretch that are not measured silence."""
    quiet = sum(min(end, each['end']) - max(start, each['start']) for each in silences
                if each['end'] > start and each['start'] < end)
    return end - start - quiet


def thin(chunks, silences):
    """The chunks that hold far fewer words than their voice: under half the recording's usual words per second.

    A prompted model sometimes writes a few words for a chunk full of speech. Measured on
    one class: 7 words where 44 were said, the usual pace being 3.3 words per second of
    voice. A chunk with under five seconds of voice says too little to judge.
    """
    paces = [(len(found) / voiced(start, end, silences), index) for index, (start, end, found) in enumerate(chunks)
             if voiced(start, end, silences) >= THIN_VOICE]
    spoken = sorted(pace for pace, _ in paces if pace > 0)
    usual = spoken[len(spoken) // 2] if spoken else 0.0
    return [index for pace, index in paces if pace < usual / 2]


def time_recording(audio, duration, silences, args, runner):
    """Every word of the recording, timed chunk by chunk; the chunks left without words; the chunks still thin.

    A prompted model sometimes answers a chunk badly: with nothing to hear it writes the
    prompt back or loops, now and then it writes speech with no times, every word piled
    at the chunk's end, and sometimes it writes a few words for a chunk full of speech.
    Such a chunk is heard again without the prompt.
    """
    vocabulary = set()
    if args.prompt_file:
        vocabulary = set(re.sub(r"[^\w']+", ' ', pathlib.Path(args.prompt_file).read_text().upper()).split())
    chunks, unheard, replayed = [], [], set()
    for start, end in chunk_bounds(silences, duration, args.chunk):
        found = time_chunk(audio, start, end, args, runner, True)
        if args.prompt_file and (loop_span(found) or echoes(found, vocabulary) or rushes(found)):
            found = time_chunk(audio, start, end, args, runner, False)
            replayed.add(len(chunks))
        if loop_span(found):
            unheard.append((start, end))
            found = []
        chunks.append([start, end, found])
    for index in thin(chunks, silences) if args.prompt_file else []:
        start, end, found = chunks[index]
        again = [] if index in replayed else time_chunk(audio, start, end, args, runner, False)
        if len(again) > len(found) and not loop_span(again):
            chunks[index][2] = again
    sparse = [(chunks[index][0], chunks[index][1]) for index in thin(chunks, silences)]
    return [word for _, _, found in chunks for word in found], unheard, sparse


def probe_seconds(path, runner):
    """The length of a media file in seconds."""
    done = runner(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                  check=True, capture_output=True, text=True)
    return float(done.stdout.strip())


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


def run_silences(args, runner):
    """Measure the quiet stretches of the recording's sound."""
    try:
        done = runner(silence_command(args.audio, args.noise, args.min), check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        print(f'ffmpeg could not read the sound of {args.audio}', file=sys.stderr)
        return 2
    found = parse_silences(done.stderr)
    if not write_out(args.out, json.dumps(found, indent=1) + '\n'):
        return 2
    print(f"{len(found)} silences, {sum(quiet['end'] - quiet['start'] for quiet in found):.1f} s in all")
    return 0


def run_words(args, runner):
    """Time every word of a long recording, and say which chunks were left without words."""
    silences = read_json(args.silences)
    if silences is None:
        return 2
    problems = silence_problems(silences)
    if problems or not 10 <= args.chunk <= 28:
        return refuse(problems or ['a chunk lasts between 10 and 28 s, inside one window of the speech model'])
    if not re.fullmatch(r'[a-z0-9.]*', args.dtw or ''):
        return refuse(['the alignment preset is lower-case letters, digits and dots, such as large.v3'])
    try:
        duration = probe_seconds(args.audio, runner)
        words, unheard, sparse = time_recording(args.audio, duration, silences, args, runner)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'could not time {args.audio}: {error}', file=sys.stderr)
        return 2
    if not words:
        return refuse(['the speech model heard no word in this recording'])
    if not write_out(args.out, json.dumps(words, ensure_ascii=False, indent=1) + '\n'):
        return 2
    print(f"{len(words)} words, {stamp(words[0]['start'])} to {stamp(words[-1]['end'])}")
    print(f'{len(rushes(words))} stretches have words faster than speech')
    holes = skipped(words, silences)
    print(f'{len(holes)} places where the model skipped speech' + ''.join(f', {stamp(begin)}' for begin, _ in holes))
    print(f'{len(unheard)} chunks where the model wrote only a loop were left without words'
          + ''.join(f', {stamp(begin)}-{stamp(finish)}' for begin, finish in unheard))
    print(f'{len(sparse)} chunks hold far fewer words than their voice (music, noise, or speech the model lost)'
          + ''.join(f', {stamp(begin)}-{stamp(finish)}' for begin, finish in sparse))
    return 0


def run_sentences(args):
    """Number the sentences of the word timings and write the transcript the plan is read from."""
    words, silences = read_json(args.words), read_json(args.silences)
    if words is None or silences is None:
        return 2
    problems = word_problems(words) or silence_problems(silences)
    if problems or not 1 <= args.longest <= 600:
        return refuse(problems or ['the longest sentence allowed is between 1 and 600 s'])
    spoken = split_sentences(words, silences, args.longest)
    if not spoken:
        return refuse(['the word timings hold no spoken word'])
    loop = loop_span(words)
    if loop is not None:
        return refuse([f'the speech model looped from {stamp(loop[0])} to {stamp(loop[1])}: what is written there '
                       'is not what was said; time the recording again with the words mode'])
    numbered = number_sentences(spoken)
    unheard = wordless(words, silences)
    if not (write_out(args.out, json.dumps(numbered, ensure_ascii=False, indent=1) + '\n')
            and write_out(args.text, transcript(numbered, unheard))):
        return 2
    for begin, finish in unheard:
        print(f'{stamp(begin)} to {stamp(finish)}: sound with no words (music, noise, or speech the model lost)')
    paused = sum(1 for sentence in numbered if sentence['by_pause'])
    rushed = sum(1 for sentence in numbered if sentence['rushed'])
    print(f"{len(numbered)} sentences, {stamp(numbered[0]['start'])} to {stamp(numbered[-1]['end'])}; "
          f"{paused} split at a pause where the model wrote no punctuation; "
          f"{rushed} with times that cannot place a cut")
    return 0


def main(argv=None, runner=subprocess.run):
    """Dispatch the modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    silences = modes.add_parser('silences')
    silences.add_argument('audio')
    silences.add_argument('--out', required=True)
    silences.add_argument('--noise', type=float, default=-35.0)
    silences.add_argument('--min', type=float, default=0.12)
    timing = modes.add_parser('words')
    timing.add_argument('audio')
    timing.add_argument('--silences', required=True)
    timing.add_argument('--model', required=True)
    timing.add_argument('--out', required=True)
    timing.add_argument('--language', default='en')
    timing.add_argument('--chunk', type=float, default=25.0)
    timing.add_argument('--prompt-file')
    timing.add_argument('--dtw', default='')
    sentences = modes.add_parser('sentences')
    sentences.add_argument('words')
    sentences.add_argument('--silences', required=True)
    sentences.add_argument('--out', required=True)
    sentences.add_argument('--text', required=True)
    sentences.add_argument('--longest', type=float, default=15.0)
    args = parser.parse_args(argv)
    if args.mode == 'silences':
        return run_silences(args, runner)
    if args.mode == 'words':
        return run_words(args, runner)
    return run_sentences(args)


if __name__ == '__main__':
    sys.exit(main())
