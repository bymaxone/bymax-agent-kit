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
whether a recording needs cleaning and whether cleaning helped.

Plan: {"duration": 35.4,
       "voices": [{"file": "v0.wav", "start": 0.35}],
       "music": {"file": "music.mp3", "volume": 0.42},        (optional)
       "effects": [{"file": "pop.wav", "start": 2.7, "volume": 0.8}]}   (optional)
File paths are relative to the plan's folder.

Usage: video-audio.py mix <plan.json> --out <mix.m4a> [--lufs -14] [--peak -1.5]
       video-audio.py mux <video> <audio> --out <final.mp4>
       video-audio.py clean <recording> --out <voice.wav> [--strength light|medium|strong] [--model <file.rnnn>]
       video-audio.py noise <audio> [--json]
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


def inputs(plan):
    """The files the graph reads, in input order: voices, then music, then effects."""
    files = [v['file'] for v in plan['voices']]
    if plan.get('music'):
        files.append(plan['music']['file'])
    return files + [e['file'] for e in plan.get('effects', [])]


def voice_bus(plan):
    """Graph lines that place each voice clip and return the bus split for the mix and the ducker."""
    count = len(plan['voices'])
    lines = [f'[{i}:a]adelay={int(round(v["start"] * 1000))}:all=1[v{i}]' for i, v in enumerate(plan['voices'])]
    labels = ''.join(f'[v{i}]' for i in range(count))
    lines.append(f'{labels}amix=inputs={count}:normalize=0,{VOICE_CHAIN},asplit=2[voice][key]')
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
    plan_path = pathlib.Path(args.plan)
    plan = json.loads(plan_path.read_text())
    if not plan.get('voices'):
        print('the plan names no voice clip', file=sys.stderr)
        return 2
    return runner(mix_command(plan, plan_path.parent, args.out, args.lufs, args.peak), check=False).returncode


if __name__ == '__main__':
    sys.exit(main())
