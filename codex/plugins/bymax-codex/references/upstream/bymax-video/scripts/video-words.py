#!/usr/bin/env python3
"""Time every spoken word of an audio file with whisper-cli.

Layer: plugin helper script of /bymax-video:voice (word timings).
whisper-cli is asked for one token per segment; this script joins the tokens of a
word, spreads words the model stacked on one instant, keeps the starts in order,
applies a spelling table and
writes `[{"text", "said", "start", "end", "sentence_end", "stop"}]` in seconds: `sentence_end` marks
a pause in punctuation, a comma included, where a caption may break, and `stop` only a
full stop, a question or an exclamation, where a sentence ends. The spelling table
maps what the model hears to what the caption shows, for a brand name spoken in
another language. `--prompt-file` holds one or two punctuated sentences in the spoken
language, with the names and terms the recording uses: the model takes its punctuation
and its spelling from them. Measured on one five-minute stretch of a class: no sentence
end without a prompt, 92 with one. `--dtw` names the alignment preset of the model
(`large.v3` for ggml-large-v3.bin) and times each word by the moment the model's attention
reached it instead of its default guess; a word then ends where the next one starts.

Usage: video-words.py <audio> --model <ggml.bin> --out <words.json>
                      [--language pt] [--offset 0] [--fixes <fixes.json>]
                      [--prompt-file <prompt.txt>] [--dtw <preset>]
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

STACKED = 0.06
SHORTEST = 0.12
APART = 0.05
CLOSERS = '.?!:,'
STOPS = '.?!'


def join_tokens(segments):
    """Words from whisper's token segments: a token with no leading space continues a word."""
    words = []
    for segment in segments:
        raw = segment.get('text', '')
        text = raw.strip()
        if not text:
            continue
        start = segment['offsets']['from'] / 1000
        end = segment['offsets']['to'] / 1000
        if words and not raw.startswith(' '):
            words[-1]['raw'] += text
            words[-1]['end'] = end
            continue
        words.append({'raw': text, 'start': start, 'end': end})
    return words


def spread_stacked(words):
    """Give words that share one instant their own share of the time up to the next word."""
    first = 0
    while first < len(words):
        last = first
        while last + 1 < len(words) and words[last + 1]['start'] - words[first]['start'] < STACKED:
            last += 1
        if last > first:
            following = words[last + 1]['start'] if last + 1 < len(words) else words[last]['end']
            begin = words[first]['start']
            span = max(following - begin, SHORTEST * (last - first + 1))
            weights = [len(w['raw']) + 2 for w in words[first:last + 1]]
            done = 0
            for word, weight in zip(words[first:last + 1], weights):
                word['start'] = begin + span * done / sum(weights)
                done += weight
                word['end'] = begin + span * done / sum(weights)
        first = last + 1
    return words


def ordered(words):
    """Starts that never run backwards: a spread group may reach past the word that follows it."""
    for previous, word in zip(words, words[1:]):
        word['start'] = max(word['start'], previous['start'] + APART)
        previous['end'] = min(max(previous['end'], previous['start'] + APART), word['start'])
    if words:
        words[-1]['end'] = max(words[-1]['end'], words[-1]['start'] + APART)
    return words


def finish(words, fixes, offset):
    """Caption text in capitals, the spelling table applied, times moved by the offset.

    `said` keeps the word as the model wrote it, with its case and punctuation, for subtitles.
    """
    result = []
    for word in words:
        upper = re.sub(r'[,;:!]+$', '', word['raw']).upper()
        core = upper.rstrip('.?')
        if not core:
            continue
        result.append({
            'text': fixes.get(core, core) + ('?' if upper.endswith('?') else ''),
            'said': word['raw'],
            'start': round(word['start'] + offset, 3),
            'end': round(word['end'] + offset, 3),
            'sentence_end': word['raw'][-1] in CLOSERS,
            'stop': word['raw'][-1] in STOPS,
        })
    return result


def aligned(segments):
    """Segments re-timed by the model's attention alignment, where whisper-cli wrote one.

    With `-dtw`, each token carries the moment the model's attention reached it, which
    follows the voice far closer than the default times. Measured on 1,100 words of a
    class against the silences of the same sound: a word started inside a measured
    silence 6.4% of the time by the default times and 0.4% by these. A word starts at
    its first token's mark and ends where the next word starts.
    """
    timed = []
    for segment in segments:
        if not segment.get('text', '').strip():
            continue
        marks = [token.get('t_dtw', -1) for token in segment.get('tokens', [])
                 if not token.get('text', '').startswith('[_')]
        begin = marks[0] * 10 if marks and marks[0] >= 0 else segment['offsets']['from']
        timed.append({**segment, 'offsets': {'from': begin, 'to': max(begin, segment['offsets']['to'])}})
    for segment, following in zip(timed, timed[1:]):
        if following['offsets']['from'] >= segment['offsets']['from']:
            segment['offsets']['to'] = following['offsets']['from']
    return timed


def timed_words(segments, fixes=None, offset=0.0):
    """The whole pipeline on whisper's segment list."""
    table = {k.upper(): v.upper() for k, v in (fixes or {}).items()}
    return finish(ordered(spread_stacked(join_tokens(segments))), table, offset)


def transcribe(audio, model, language, runner=subprocess.run, prompt='', dtw=''):
    """Run whisper-cli on a 16 kHz copy of the audio and return its segment list.

    With an alignment preset the full JSON is asked for, since only it carries the
    alignment marks, and flash attention is turned off, since the marks need the
    attention it skips.
    """
    with tempfile.TemporaryDirectory() as folder:
        wav = pathlib.Path(folder) / 'speech.wav'
        runner(['ffmpeg', '-y', '-v', 'error', '-i', str(audio), '-ar', '16000', '-ac', '1', str(wav)], check=True)
        stem = pathlib.Path(folder) / 'speech'
        extra = (['--prompt', prompt] if prompt else []) + (['-dtw', dtw, '-nfa', '-ojf'] if dtw else [])
        runner(['whisper-cli', '-m', str(model), '-l', language, '-f', str(wav), '-ml', '1', '-sow', '-oj',
                '-of', str(stem)] + extra, check=True, capture_output=True)
        segments = json.loads(stem.with_suffix('.json').read_text())['transcription']
        return aligned(segments) if dtw else segments


def main(argv=None):
    """Write the word list; exit 1 when whisper returned no words, 2 when it or ffmpeg could not run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audio')
    parser.add_argument('--model', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--language', default='pt')
    parser.add_argument('--offset', type=float, default=0.0, help='seconds added to every time')
    parser.add_argument('--fixes', help='JSON object: heard spelling to shown spelling')
    parser.add_argument('--prompt-file', help='text file: punctuated sentences with the names and terms spoken')
    parser.add_argument('--dtw', default='', help='alignment preset of the model, such as large.v3')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[a-z0-9.]*', args.dtw):
        print('the alignment preset is lower-case letters, digits and dots, such as large.v3', file=sys.stderr)
        return 1
    fixes = json.loads(pathlib.Path(args.fixes).read_text()) if args.fixes else {}
    prompt = ' '.join(pathlib.Path(args.prompt_file).read_text().split()) if args.prompt_file else ''
    try:
        heard = transcribe(args.audio, args.model, args.language, prompt=prompt, dtw=args.dtw)
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as error:
        print(f'could not time the words of {args.audio}: {error}', file=sys.stderr)
        return 2
    words = timed_words(heard, fixes, args.offset)
    if not words:
        print('whisper returned no words for this file', file=sys.stderr)
        return 1
    pathlib.Path(args.out).write_text(json.dumps(words, ensure_ascii=False, indent=1) + '\n')
    print(' '.join(f"{w['text']}@{w['start']:.2f}" for w in words))
    return 0


if __name__ == '__main__':
    sys.exit(main())
