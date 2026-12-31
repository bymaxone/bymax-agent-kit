#!/usr/bin/env python3
"""Clean a recorded voice, mix narration, music and effects, and put a track on a video.

Layer: plugin helper script of /bymax-video:voice (the audio mix).
`mix` reads a plan and builds one ffmpeg filter graph: every voice clip at its
start, an EQ and a compressor on the voice bus, music trimmed to the film, ducked
under the voice by a sidechain compressor and faded out, effects at their starts,
then loudness normalisation. `mux` copies a finished track onto a rendered video
without re-encoding either, because the render engine changes the loudness of
audio it carries. `clean` takes the steady noise out of a recorded voice (rumble,
hum, a fan, hiss) and tames sharp s sounds, without changing its length, so word
times measured before still hold. It measures the room first and tells the denoiser
where the noise sits. `noise` measures how far the speech stands above
the room between words: the agent does not hear, so the number is what says
whether a recording needs cleaning and whether cleaning helped. `effects` measures the
sound effects of a plan against the voice, at the levels the mix gives both, and names
those that come too close to a spoken word.

Plan: {"duration": 35.4,
       "voices": [{"file": "v0.wav", "start": 0.35}],
       "music": {"file": "music.mp3", "volume": 0.42},        (optional)
       "effects": [{"file": "pop.wav", "start": 2.7, "volume": 0.8}]}   (optional)
File paths are relative to the plan's folder.

Usage: video-audio.py mix <plan.json> --out <mix.m4a> [--lufs -14] [--peak -1.5]
       video-audio.py mux <video> <audio> --out <final.mp4>
       video-audio.py clean <recording> --out <voice.wav> [--strength light|medium|strong] [--model <file.rnnn>]
       video-audio.py noise <audio> [--json]
       video-audio.py effects <plan.json>
`effects` exits 1 when the effects come too close to a word, 2 when nothing was measured.
"""
import argparse
import array
import json
import math
import pathlib
import subprocess
import sys

VOICE_CHAIN = ('highpass=f=80,equalizer=f=3200:t=q:w=1.2:g=2.5,'
               'acompressor=threshold=-20dB:ratio=3:attack=8:release=140:makeup=3')
MUSIC_EQ = 'equalizer=f=2600:t=q:w=1:g=-5'
DUCK = 'sidechaincompress=threshold=0.03:ratio=6:attack=15:release=320'
FADE = 1.2
# Decibels of steady noise removed. Past about 15 dB the voice turns watery and dull.
STRENGTHS = {'light': 6, 'medium': 10, 'strong': 14}
RATE = 16000
WINDOW = 0.05
QUIET, LOUD = 0.10, 0.90
NOISY_BELOW = 25.0
# The denoiser is told where the noise sits. Measured on a narration with fan noise at
# -39 dBFS: a floor 9 dB above the room took 11 dB of it out, the filter's own guess 4 dB.
FLOOR_ABOVE_ROOM = 9
FLOOR_RANGE = (-80, -20)
DEFAULT_FLOOR = -45
# Decibels the voice must keep over the effects while a word is spoken, or the effect is named.
# Measured on one film: lamps that hid a word stood over the voice, and the effects kept in it
# at least 3.6 dB under. Other films were approved with effects past this line, so a name here asks
# for a decision; it does not prove that a word is lost.
CLEAR_OF_VOICE = 3.0
# A window is speech when it is within this many decibels of the loudest window of the voice.
SPEECH_RANGE = 25
# About one short word, and how much of it must be spoken to count as one.
WORD_WINDOWS, SPOKEN_WINDOWS = 5, 3


def inputs(plan):
    """The files the graph reads, in input order: voices, then music, then effects."""
    files = [v['file'] for v in plan['voices']]
    if plan.get('music'):
        files.append(plan['music']['file'])
    return files + [e['file'] for e in plan.get('effects', [])]


def voice_bus(plan, end=',asplit=2[voice][key]'):
    """Graph lines that place each voice clip and treat the bus, by default split for the mix and the ducker."""
    count = len(plan['voices'])
    lines = [f'[{i}:a]adelay={int(round(v["start"] * 1000))}:all=1[v{i}]' for i, v in enumerate(plan['voices'])]
    labels = ''.join(f'[v{i}]' for i in range(count))
    lines.append(f'{labels}amix=inputs={count}:normalize=0,{VOICE_CHAIN}{end}')
    return lines


def music_bus(plan, index):
    """Graph lines that trim, quieten, fade and duck the music; empty without music."""
    music = plan.get('music')
    if not music:
        return []
    duration = plan['duration']
    return [
        f'[{index}:a]atrim=0:{duration},{MUSIC_EQ},volume={music.get("volume", 0.4)},'
        f'afade=t=out:st={max(duration - FADE, 0):.3f}:d={FADE}[bed]',
        f'[bed][key]{DUCK}[music]',
    ]


def effect_bus(plan, first):
    """Graph lines that place each sound effect at its start."""
    return [f'[{first + i}:a]adelay={int(round(e["start"] * 1000))}:all=1,volume={e.get("volume", 1)}[e{i}]'
            for i, e in enumerate(plan.get('effects', []))]


def graph(plan, lufs=-14.0, peak=-1.5):
    """The complete filter graph for a plan; its output label is [out]."""
    voices = len(plan['voices'])
    has_music = bool(plan.get('music'))
    effects = plan.get('effects', [])
    lines = voice_bus(plan) + music_bus(plan, voices) + effect_bus(plan, voices + int(has_music))
    if not has_music:
        lines.append('[key]anullsink')
    buses = ['[voice]'] + (['[music]'] if has_music else []) + [f'[e{i}]' for i in range(len(effects))]
    lines.append(f'{"".join(buses)}amix=inputs={len(buses)}:normalize=0,'
                 f'loudnorm=I={lufs}:TP={peak}:LRA=9,apad,atrim=0:{plan["duration"]}[out]')
    return ';'.join(lines)


def mix_command(plan, base, out, lufs, peak):
    """The ffmpeg command for a plan whose files live under `base`."""
    command = ['ffmpeg', '-v', 'error', '-y']
    for name in inputs(plan):
        command += ['-i', str(pathlib.Path(base) / name)]
    return command + ['-filter_complex', graph(plan, lufs, peak), '-map', '[out]',
                      '-ar', '48000', '-c:a', 'aac', '-b:a', '256k', str(out)]


def mux_command(video, audio, out):
    """The ffmpeg command that keeps the video stream and replaces the audio stream."""
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(audio), '-map', '0:v', '-map', '1:a',
            '-c', 'copy', '-shortest', '-movflags', '+faststart', str(out)]


def noise_floor(found):
    """The floor handed to the denoiser for a measured recording, inside the range the filter accepts."""
    if not found:
        return DEFAULT_FLOOR
    low, high = FLOOR_RANGE
    return int(min(high, max(low, round(found['room_db'] + FLOOR_ABOVE_ROOM))))


def clean_filters(strength='medium', model=None, floor=DEFAULT_FLOOR):
    """The filter chain that cleans a voice: rumble out, steady noise down, sharp s sounds tamed.

    The presence lift and the compressor are the mix's, not this chain's, so a cleaned
    clip is not processed twice. A neural model, when given, runs first and is blended
    with the untouched signal so its artefacts stay under the voice.
    """
    chain = ['highpass=f=80']
    if model:
        chain.append(f'arnndn=m={model}:mix=0.8')
    chain.append(f'afftdn=nr={STRENGTHS[strength]}:nf={floor}:tn=1')
    chain.append('deesser=i=0.3')
    return ','.join(chain)


def clean_command(source, out, strength='medium', model=None, floor=DEFAULT_FLOOR):
    """The ffmpeg command that writes the cleaned voice as 48 kHz mono PCM, the same length as the source."""
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(source), '-vn', '-ac', '1', '-ar', '48000',
            '-af', clean_filters(strength, model, floor), '-c:a', 'pcm_s16le', str(out)]


def decibels(value):
    """A linear level as dBFS; silence is reported as -120."""
    return round(20 * math.log10(value), 1) if value > 0 else -120.0


def levels(samples, rate=RATE):
    """The level of the speech, of the room between words, and the gap between the two.

    The recording is cut into short windows and each window's RMS is taken. The quiet
    tenth of them is the room, the loud tenth is the voice: no word times are needed,
    and a recording with no pauses at all reports a small gap rather than a wrong one.
    """
    size = max(1, int(rate * WINDOW))
    rms = sorted(math.sqrt(sum(s * s for s in samples[i:i + size]) / size) / 32768
                 for i in range(0, len(samples) - size + 1, size))
    if not rms:
        return None
    room = decibels(rms[int((len(rms) - 1) * QUIET)])
    speech = decibels(rms[int((len(rms) - 1) * LOUD)])
    return {'speech_db': speech, 'room_db': room, 'gap_db': round(speech - room, 1)}


def noise_command(source):
    """The ffmpeg command that decodes a file to raw 16-bit mono samples on stdout."""
    return ['ffmpeg', '-v', 'error', '-i', str(source), '-vn', '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-']


def measure_noise(source, runner=subprocess.run):
    """Decode a file and measure its levels; None when ffmpeg gives no audio."""
    done = runner(noise_command(source), capture_output=True, check=False)
    if done.returncode != 0 or not done.stdout:
        return None
    samples = array.array('h')
    samples.frombytes(done.stdout[:len(done.stdout) - len(done.stdout) % 2])
    return levels(samples)


def noise_report(found):
    """One line a person reads: the three numbers and what they mean for the film."""
    verdict = ('noisy: clean it before the mix' if found['gap_db'] < NOISY_BELOW
               else 'the room is far enough under the voice')
    return (f"speech {found['speech_db']} dBFS, room {found['room_db']} dBFS, "
            f"gap {found['gap_db']} dB: {verdict}")


def decode_command(source, channels, *options):
    """The ffmpeg command that decodes to raw float samples on stdout, so a loud bus does not clip."""
    return ['ffmpeg', '-v', 'error', *source, *options, '-ac', str(channels), '-ar', str(RATE), '-f', 'f32le', '-']


def voice_command(plan, base, channels):
    """The ffmpeg command that decodes the voice bus alone, as the mix hears it: placed, equalised, compressed.

    The bus is neither split nor padded: with the split drained by a null sink and an endless
    pad behind it, ffmpeg 9.0.2 stalled for good in 1 run out of 40.
    """
    source = [part for v in plan['voices'] for part in ('-i', str(pathlib.Path(base) / v['file']))]
    lines = voice_bus(plan, end=f',atrim=0:{plan["duration"]}[out]')
    return decode_command(source, channels, '-filter_complex', ';'.join(lines), '-map', '[out]')


def mix_channels(plan, base, runner=subprocess.run):
    """How many channels the mix of this plan has; None when ffmpeg cannot mix it.

    ffmpeg settles the layout from every input together, and folding a two-channel sound into
    one moves the voice and an effect by different amounts, so the answer is read from the mix.
    """
    command = mix_command(plan, base, '-', -14.0, -1.5)
    command = command[:command.index('-ar')] + ['-t', '0.1', '-f', 'wav', '-']
    done = runner(command, capture_output=True, check=False)
    header = done.stdout or b''
    return int.from_bytes(header[22:24], 'little') or None if done.returncode == 0 and header[:4] == b'RIFF' else None


def first_sample(start, channels):
    """Where a sound placed at `start` seconds begins among the samples, on the millisecond the mix places it."""
    return int(round(start * 1000)) * RATE // 1000 * channels


def energies(samples, start=0.0, volume=1.0, channels=1):
    """The energy of each window of the film the samples fall in, keyed by the window's number."""
    size, first = int(RATE * WINDOW) * channels, first_sample(start, channels)
    found = {}
    at = -(first % size)
    while at < len(samples):
        found[(first + at) // size] = volume * volume * sum(s * s for s in samples[max(at, 0):at + size])
        at += size
    return found


def mixed_effects(effects, sounds, duration, channels):
    """The samples of the film with only its effects in it, added as the mix adds them."""
    film = array.array('f', bytes(4 * channels * int(duration * RATE)))
    for effect, samples in zip(effects, sounds):
        first, volume = first_sample(effect['start'], channels), effect.get('volume', 1)
        for i, sample in enumerate(samples[:max(len(film) - first, 0)], first):
            film[i] += sample * volume
    return film


def closest(voice, effects, together):
    """For each effect, the least the voice stands over the effects while it is the loudest of them.

    All are window energies. `together` is measured on the effects mixed into one sound, because
    several quiet ones can hide a word that each alone would leave clear. An effect that is
    never the loudest one over speech gets None.
    """
    top = max(voice.values(), default=0)
    spoken = {w for w, e in voice.items() if e > 0 and e >= top * 10 ** (-SPEECH_RANGE / 10)}
    worst = [None] * len(effects)
    for first in range(min(spoken, default=0) - WORD_WINDOWS + 1, max(spoken, default=-1) + 1):
        word = [w for w in range(first, first + WORD_WINDOWS) if w in spoken]
        shares = [sum(e.get(w, 0.0) for w in word) for e in effects]
        heard = sum(together.get(w, 0.0) for w in word)
        if len(word) < SPOKEN_WINDOWS or not any(shares) or not heard:
            continue
        margin = 10 * math.log10(sum(voice[w] for w in word) / heard)
        loudest = shares.index(max(shares))
        if worst[loudest] is None or margin < worst[loudest][0]:
            worst[loudest] = (margin, word[0] * WINDOW)
    return worst


def measure_effects(plan, base, runner=subprocess.run):
    """What `closest` finds for the plan's effects; None when a file gives no audio or the voice is silent."""
    effects = plan.get('effects', [])
    channels = mix_channels(plan, base, runner)
    if not channels:
        return None
    commands = [voice_command(plan, base, channels)]
    commands += [decode_command(['-i', str(pathlib.Path(base) / e['file'])], channels) for e in effects]
    decoded = []
    for command in commands:
        done = runner(command, capture_output=True, check=False)
        if done.returncode != 0 or not done.stdout:
            return None
        samples = array.array('f')
        samples.frombytes(done.stdout[:len(done.stdout) - len(done.stdout) % 4])
        decoded.append(samples)
    voice = energies(decoded[0], channels=channels)
    if not any(voice.values()):
        return None
    placed = [energies(s, e['start'], e.get('volume', 1), channels) for s, e in zip(decoded[1:], effects)]
    together = energies(mixed_effects(effects, decoded[1:], plan['duration'], channels), channels=channels)
    return closest(voice, placed, together)


def effects_report(effects, worst):
    """One line per effect, the ones too close to the voice marked LOUD with how much to take off.

    Margins are rounded down and what to take off is rounded up, so that following a line clears it.
    """
    lines = []
    for effect, found in zip(effects, worst):
        name = f"{effect['file']} at {effect['start']:.2f} s"
        if found is None:
            lines.append(f'OK    {name}: never the loudest effect over a word')
        elif found[0] < CLEAR_OF_VOICE:
            lines.append(f'LOUD  {name}: the voice is {math.floor(found[0] * 10) / 10:.1f} dB over the effects at '
                         f'{found[1]:.2f} s; take {math.ceil((CLEAR_OF_VOICE - found[0]) * 10) / 10:.1f} dB off it and '
                         f'what plays with it, or move it off the word')
        else:
            lines.append(f'OK    {name}: the voice stays {math.floor(found[0] * 10) / 10:.1f} dB over it')
    return lines


def check_effects(plan_path, runner=subprocess.run):
    """Print the report of a plan's effects; 0 when all are clear, 1 when one is too close, 2 when nothing was measured."""
    try:
        plan = json.loads(plan_path.read_text())
        effects = plan.get('effects', [])
        if not plan.get('voices'):
            print('the plan names no voice clip', file=sys.stderr)
            return 2
        worst = measure_effects(plan, plan_path.parent, runner)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f'the plan cannot be measured: {type(error).__name__}: {error}', file=sys.stderr)
        return 2
    if worst is None:
        print('a file of the plan cannot be read, or gives no sound', file=sys.stderr)
        return 2
    print('\n'.join(effects_report(effects, worst)) or 'the plan has no effects')
    return int(any(found and found[0] < CLEAR_OF_VOICE for found in worst))


def main(argv=None, runner=subprocess.run):
    """Run the chosen subcommand; exit with ffmpeg's status."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    mix = commands.add_parser('mix')
    mix.add_argument('plan')
    mix.add_argument('--out', required=True)
    mix.add_argument('--lufs', type=float, default=-14.0)
    mix.add_argument('--peak', type=float, default=-1.5)
    mux = commands.add_parser('mux')
    mux.add_argument('video')
    mux.add_argument('audio')
    mux.add_argument('--out', required=True)
    clean = commands.add_parser('clean')
    clean.add_argument('source')
    clean.add_argument('--out', required=True)
    clean.add_argument('--strength', choices=sorted(STRENGTHS), default='medium')
    clean.add_argument('--model')
    noise = commands.add_parser('noise')
    noise.add_argument('source')
    noise.add_argument('--json', action='store_true')
    effects = commands.add_parser('effects')
    effects.add_argument('plan')
    args = parser.parse_args(argv)
    if args.command == 'clean':
        floor = noise_floor(measure_noise(args.source, runner))
        return runner(clean_command(args.source, args.out, args.strength, args.model, floor), check=False).returncode
    if args.command == 'noise':
        found = measure_noise(args.source, runner)
        if found is None:
            print('no audio could be read from the file', file=sys.stderr)
            return 2
        print(json.dumps(found) if args.json else noise_report(found))
        return 0
    if args.command == 'mux':
        return runner(mux_command(args.video, args.audio, args.out), check=False).returncode
    if args.command == 'effects':
        return check_effects(pathlib.Path(args.plan), runner)
    plan_path = pathlib.Path(args.plan)
    plan = json.loads(plan_path.read_text())
    if not plan.get('voices'):
        print('the plan names no voice clip', file=sys.stderr)
        return 2
    return runner(mix_command(plan, plan_path.parent, args.out, args.lufs, args.peak), check=False).returncode


if __name__ == '__main__':
    sys.exit(main())
