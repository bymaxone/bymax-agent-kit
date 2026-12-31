"""Gate layer: the helper scripts the bymax-video skills run behave as the skills say,
and the effects catalogue those skills promise from is whole.

Where a script hands a graph to ffmpeg, one test runs the real ffmpeg on generated
tones when it is installed, because a graph that reads well and does not parse is the
failure a string comparison cannot see.
"""
import argparse
import array
import contextlib
import importlib.util
import io
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'plugins/bymax-video/scripts'
EFFECTS = ROOT / 'plugins/bymax-video/skills/effects'
ROW = re.compile(r'^\| `([a-z0-9-]+)` \| ([a-z]+) \| ([a-z]+) \| ([a-z]+) \|$', re.M)
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def module(name):
    """Import a hyphenated script file as a module."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), SCRIPTS / f'{name}.py')
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


tools = module('video-tools')
words = module('video-words')
captions = module('video-captions')
audio = module('video-audio')
check = module('video-check')
cutout = module('video-cutout')
ledger = module('video-ledger')
shots = module('video-shots')
trends = module('video-trends')
browser = module('video-browser')
screenplay = module('video-script')


def token(text, start, end):
    """One whisper token segment, times in seconds."""
    return {'text': text, 'offsets': {'from': int(start * 1000), 'to': int(end * 1000)}}


def spoken(text, start, end, sentence_end=False):
    """One timed word as video-words writes it."""
    return {'text': text, 'start': start, 'end': end, 'sentence_end': sentence_end}


class ToolReportTests(unittest.TestCase):
    """The access check reports a missing tool with its fix, and never passes a partial build."""

    def test_an_ffmpeg_without_a_needed_filter_is_not_usable(self):
        """A build lacking loudnorm would fail in the mix, so the report says so first."""
        def runner(command):
            if '-encoders' in command:
                return ' V..... libx264  x\n V..... libvpx-vp9  x\n A..... aac  x\n'
            if '-filters' in command:
                return (' .. sidechaincompress A->A\n .. ebur128 A->N\n .. geq V->V\n'
                        ' .. alphamerge VV->V\n .. tile V->V\n')
            return 'ffmpeg version 7.0\n'
        row = tools.ffmpeg_report(runner, which=lambda name: '/usr/bin/' + name)
        self.assertFalse(row['ok'])
        self.assertIn('loudnorm', row['detail'])
        self.assertTrue(row['fix'])

    def test_a_missing_ffmpeg_names_how_to_install_it(self):
        """With no binary on PATH the row carries the install command."""
        row = tools.ffmpeg_report(lambda command: None, which=lambda name: None)
        self.assertFalse(row['ok'])
        self.assertIn('install ffmpeg', row['fix'])

    def test_whisper_without_a_model_is_not_usable(self):
        """The binary alone times no word; the report asks for a model."""
        row = tools.whisper_report(which=lambda name: '/usr/bin/whisper-cli', models=lambda: [])
        self.assertFalse(row['ok'])
        self.assertIn(tools.MODEL_ENV, row['fix'])

    def test_an_old_node_is_reported_with_the_floor(self):
        """Node below the floor cannot run the render engine."""
        row = tools.node_report(lambda command: 'v20.11.0\n', which=lambda name: '/usr/bin/node')
        self.assertFalse(row['ok'])
        self.assertIn('22.19', row['fix'])

    def test_hyperframes_counts_only_when_installed_in_the_project(self):
        """A project with no local install reports the engine missing, whatever is global."""
        with tempfile.TemporaryDirectory() as folder:
            row = tools.hyperframes_report(folder)
        self.assertFalse(row['ok'])
        self.assertIn('pinned', row['fix'])


class WordTimingTests(unittest.TestCase):
    """Whisper tokens become ordered caption words."""

    def test_tokens_without_a_leading_space_join_the_previous_word(self):
        """A word split into two tokens is one caption word with the outer times."""
        result = words.timed_words([token(' cor', 0.0, 0.2), token('rida', 0.2, 0.5), token(' boa.', 0.6, 0.9)])
        self.assertEqual([w['text'] for w in result], ['CORRIDA', 'BOA'])
        self.assertEqual((result[0]['start'], result[0]['end']), (0.0, 0.5))
        self.assertTrue(result[1]['sentence_end'])

    def test_words_stacked_on_one_instant_get_increasing_starts(self):
        """Three words the model put on one instant are spread, and none starts before the last."""
        segments = [token(' o', 1.0, 1.0), token(' pé', 1.02, 1.02), token(' toca', 1.04, 1.1),
                    token(' o', 1.1, 1.15), token(' chão', 1.2, 1.5)]
        starts = [w['start'] for w in words.timed_words(segments)]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(len(set(starts)), len(starts))

    def test_the_spelling_table_maps_what_was_heard_to_what_is_shown(self):
        """A brand name the model hears phonetically is shown with its real spelling."""
        result = words.timed_words([token(' Baimécs', 0, 0.4), token(' Run?', 0.5, 0.8)], {'baimécs': 'Bymax'})
        self.assertEqual([w['text'] for w in result], ['BYMAX', 'RUN?'])

    def test_the_offset_moves_every_time(self):
        """A section placed later on the timeline carries its start in every word."""
        result = words.timed_words([token(' um', 0.1, 0.3)], offset=4.0)
        self.assertEqual((result[0]['start'], result[0]['end']), (4.1, 4.3))


class CaptionSceneTests(unittest.TestCase):
    """The captions scene groups words, keeps groups apart and stays inside the fit width."""

    def options(self, **changes):
        """The script's defaults as parsed options."""
        base = dict(max_words=2, long_word=9, size=108, centre_y=1150, centre_x=540, width=1080, height=1920,
                    fit=960, active='#ffcc70', base='#ffffff', stroke='#1b1436', em=0.70, duration=6.0,
                    font_file='assets/fonts/x.ttf', font_family='X', style='pop',
                    dim='rgba(255, 255, 255, 0.62)', strong_length=5)
        return argparse.Namespace(**{**base, **changes})

    def test_a_sentence_end_and_a_long_word_each_close_a_group(self):
        """A group never runs across a full stop, nor past a long word."""
        said = [spoken('NEM', 0, 0.2), spoken('PERCEBE', 0.3, 0.6, True), spoken('SABOTANDO', 0.8, 1.4),
                spoken('A', 1.5, 1.6), spoken('SUA', 1.7, 1.9), spoken('CORRIDA', 2.0, 2.4)]
        groups = [[w['text'] for w in g] for g in captions.group_words(said, 2, 9)]
        self.assertEqual(groups, [['NEM', 'PERCEBE'], ['SABOTANDO'], ['A', 'SUA'], ['CORRIDA']])

    def test_a_group_leaves_the_screen_before_the_next_one_enters(self):
        """Two groups spoken back to back never overlap, which the layout check reports as a collision."""
        groups = captions.group_words([spoken('A', 1.0, 1.2), spoken('B', 1.25, 1.5), spoken('C', 1.55, 1.8),
                                       spoken('D', 1.9, 2.2)], 2, 9)
        first = captions.window(groups, 0, 6.0)
        second = captions.window(groups, 1, 6.0)
        self.assertLessEqual(first[1], second[0])

    def test_the_last_group_never_outlives_the_film(self):
        """A word spoken at the very end is cut at the duration."""
        groups = captions.group_words([spoken('FIM', 5.9, 6.4)], 2, 9)
        self.assertLessEqual(captions.window(groups, 0, 6.0)[1], 6.0)

    def test_a_wide_group_is_set_smaller_and_a_short_one_keeps_the_size(self):
        """The size drops only when the estimated width passes the fit width."""
        short = [spoken('O', 0, 1), spoken('PÉ', 1, 2)]
        wide = [spoken('ABSOLUTAMENTE', 0, 1), spoken('INACREDITAVEL', 1, 2)]
        self.assertEqual(captions.fitted_size(short, 108, 960, 0.70), 108)
        self.assertLess(captions.fitted_size(wide, 108, 960, 0.70), 108)

    def test_the_scene_registers_its_timeline_and_escapes_text(self):
        """The file carries the engine's contract, and a word with markup characters stays text."""
        text = captions.scene([spoken('A<B', 0.5, 0.9), spoken('C&D', 1.0, 1.4)], self.options())
        self.assertIn('window.__timelines["captions"] = tl;', text)
        self.assertIn('data-composition-id="captions"', text)
        self.assertIn('A&lt;B', text)
        self.assertIn('C&amp;D', text)
        self.assertNotIn('repeat: -1', text)

    def test_the_horizontal_centre_moves_the_whole_band(self):
        """A band centred left of the frame centre starts at a negative offset of the same size."""
        text = captions.scene([spoken('A', 0.5, 0.9)], self.options(centre_x=450))
        self.assertIn('left: -90px;', text)

    def test_the_pop_style_carries_no_frame(self):
        """Scenario: the default style. Rule: a film that never asked for the frame style gets none of its markup or its CSS."""
        text = captions.scene([spoken('A', 0.5, 0.9), spoken('B', 1.0, 1.4)], self.options())
        self.assertNotIn('class="cf"', text)
        self.assertNotIn('.cf {', text)

    def test_the_frame_style_brings_each_word_in_when_it_is_spoken(self):
        """Scenario: two words of one group in the frame style. Rule: a word enters on its own start, and the frame leaves a word when the next one is spoken and stays on the last."""
        text = captions.scene([spoken('STOP', 0.5, 0.9), spoken('GUESSING', 1.0, 1.4)], self.options(style='frame'))
        self.assertRegex(text, r'tl\.fromTo\("#cap-w0", \{ opacity: 0, y: 12 \}, \{[^}]*\}, 0\.500\);')
        self.assertRegex(text, r'tl\.fromTo\("#cap-w1", \{ opacity: 0, y: 12 \}, \{[^}]*\}, 1\.000\);')
        self.assertIn('tl.set("#cap-f0", { opacity: 1 }, 0.500);', text)
        self.assertIn('tl.set("#cap-f0", { opacity: 0 }, 1.000);', text)
        self.assertIn('tl.set("#cap-f1", { opacity: 1 }, 1.000);', text)
        self.assertNotIn('tl.set("#cap-f1", { opacity: 0 }', text)

    def test_the_frame_style_keeps_the_scene_contract(self):
        """Scenario: a frame-style scene with markup characters in a word. Rule: the timeline is registered, the word stays text and nothing repeats for ever."""
        text = captions.scene([spoken('A<B', 0.5, 0.9), spoken('C&D', 1.0, 1.4)], self.options(style='frame'))
        self.assertIn('window.__timelines["captions"] = tl;', text)
        self.assertIn('A&lt;B', text)
        self.assertIn('C&amp;D', text)
        self.assertNotIn('repeat: -1', text)
        self.assertIn('.cf {', text)

    def test_the_strong_words_are_the_marked_ones_or_failing_that_the_long_ones(self):
        """Scenario: a list with a mark, and one with none. Rule: one mark anywhere means the marks decide; with no mark, a word of the given length without its punctuation is strong."""
        marked = [spoken('every', 0, 1), {**spoken('night', 1, 2), 'strong': True}, spoken('it', 2, 3)]
        plain = [spoken('it', 0, 1), spoken('scans,', 1, 2), spoken('feed.', 2, 3)]
        self.assertEqual(captions.strong_words(marked, 5), [False, True, False])
        self.assertEqual(captions.strong_words(plain, 5), [False, True, False])

    def test_a_strong_word_is_marked_in_the_frame_scene(self):
        """Scenario: a short word and a long one. Rule: only the strong word carries the class that gives it the full colour."""
        text = captions.scene([spoken('it', 0.5, 0.9), spoken('scans', 1.0, 1.4)], self.options(style='frame'))
        self.assertIn('<span id="cap-w0" class="cw">it', text)
        self.assertIn('<span id="cap-w1" class="cw cs">scans', text)


class AudioMixTests(unittest.TestCase):
    """The mix graph places, ducks and normalises; the mux copies both streams."""

    PLAN = {'duration': 3.0, 'voices': [{'file': 'a.wav', 'start': 0.35}, {'file': 'b.wav', 'start': 1.5}],
            'music': {'file': 'm.mp3', 'volume': 0.42}, 'effects': [{'file': 'pop.wav', 'start': 2.0, 'volume': 0.8}]}

    def test_inputs_are_ordered_voices_then_music_then_effects(self):
        """The graph addresses inputs by position, so the order is part of the contract."""
        self.assertEqual(audio.inputs(self.PLAN), ['a.wav', 'b.wav', 'm.mp3', 'pop.wav'])

    def test_each_voice_starts_at_its_time_and_the_music_is_ducked_by_the_voice(self):
        """Delays are in milliseconds, and the sidechain key is the voice bus."""
        graph = audio.graph(self.PLAN)
        self.assertIn('[0:a]adelay=350:all=1[v0]', graph)
        self.assertIn('[1:a]adelay=1500:all=1[v1]', graph)
        self.assertIn('[bed][key]sidechaincompress', graph)
        self.assertIn('[3:a]adelay=2000:all=1,volume=0.8[e0]', graph)
        self.assertIn('loudnorm=I=-14.0:TP=-1.5', graph)

    def test_without_music_the_key_is_discarded_and_only_the_voice_is_mixed(self):
        """An unused split output would stall ffmpeg, so it is sent to a null sink."""
        graph = audio.graph({'duration': 2.0, 'voices': [{'file': 'a.wav', 'start': 0}]})
        self.assertIn('[key]anullsink', graph)
        self.assertIn('[voice]amix=inputs=1', graph)

    def test_cleaning_keeps_the_length_and_leaves_the_tone_to_the_mix(self):
        """A cleaned clip keeps its word times, and is not equalised or compressed twice."""
        command = audio.clean_command('take.mp4', 'voice.wav', 'strong', floor=-30)
        chain = command[command.index('-af') + 1]
        self.assertEqual(chain, 'highpass=f=80,afftdn=nr=14:nf=-30:tn=1,deesser=i=0.3')
        self.assertNotIn('atempo', chain)
        self.assertNotIn('acompressor', chain)
        self.assertEqual(command[-3:], ['-c:a', 'pcm_s16le', 'voice.wav'])

    def test_a_neural_model_runs_first_and_is_blended_with_the_untouched_voice(self):
        """A model's artefacts stay under the voice only when part of the dry signal is kept."""
        chain = audio.clean_filters('light', 'std.rnnn')
        self.assertTrue(chain.startswith('highpass=f=80,arnndn=m=std.rnnn:mix=0.8,afftdn=nr=6'))

    def test_the_denoiser_floor_follows_the_measured_room_inside_the_filters_range(self):
        """A floor far from the real noise removes almost nothing; one outside the range is refused by ffmpeg."""
        self.assertEqual(audio.noise_floor({'room_db': -39.1}), -30)
        self.assertEqual(audio.noise_floor({'room_db': -10.0}), -20)
        self.assertEqual(audio.noise_floor({'room_db': -120.0}), -80)
        self.assertEqual(audio.noise_floor(None), audio.DEFAULT_FLOOR)

    def test_levels_tell_a_quiet_room_from_a_noisy_one(self):
        """Scenario: half the windows are speech, half are the room; the gap is their distance in decibels."""
        speech = [8000, -8000] * 4000
        quiet = array.array('h', ([20, -20] * 4000) + speech)
        noisy = array.array('h', ([2000, -2000] * 4000) + speech)
        self.assertGreater(audio.levels(quiet)['gap_db'], 45)
        self.assertLess(audio.levels(noisy)['gap_db'], audio.NOISY_BELOW)
        self.assertIn('clean it', audio.noise_report(audio.levels(noisy)))
        self.assertIsNone(audio.levels(array.array('h')))

    def test_cleaning_measures_the_room_then_runs_one_filter_pass(self):
        """Scenario: ffmpeg decodes a noisy take, then the clean command carries the floor derived from it."""
        raw = array.array('h', ([2000, -2000] * 4000) + ([8000, -8000] * 4000)).tobytes()
        calls = []

        def runner(command, **kwargs):
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, stdout=raw if '-f' in command else b'')

        self.assertEqual(audio.main(['clean', 'take.mov', '--out', 'voice.wav'], runner=runner), 0)
        self.assertEqual(len(calls), 2)
        # The room sits at -24 dBFS, so the floor is held at the filter's upper limit.
        self.assertIn('afftdn=nr=10:nf=-20:tn=1', calls[1][calls[1].index('-af') + 1])

    def test_a_file_without_audio_is_reported_not_measured(self):
        """ffmpeg failing or returning nothing exits 2 instead of printing levels of silence."""
        runner = lambda command, **kwargs: subprocess.CompletedProcess(command, 1, stdout=b'')
        self.assertEqual(audio.main(['noise', 'missing.wav'], runner=runner), 2)

    def test_a_plan_without_a_voice_is_refused(self):
        """The mix is built around the voice bus; an empty plan exits 2 and runs nothing."""
        calls = []
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / 'plan.json'
            plan.write_text(json.dumps({'duration': 2, 'voices': []}))
            status = audio.main(['mix', str(plan), '--out', str(Path(folder) / 'o.m4a')],
                                runner=lambda *a, **k: calls.append(a))
        self.assertEqual(status, 2)
        self.assertEqual(calls, [])

    def test_the_mux_copies_the_picture_and_takes_the_audio_from_the_mix(self):
        """Neither stream is re-encoded, and the audio comes from the second input."""
        command = audio.mux_command('render.mp4', 'mix.m4a', 'final.mp4')
        self.assertEqual(command[command.index('-c') + 1], 'copy')
        self.assertEqual([command[i + 1] for i, part in enumerate(command) if part == '-map'], ['0:v', '1:a'])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_ffmpeg_accepts_the_graph_and_the_result_passes_the_delivery_loudness(self):
        """Generated tones go through the real mix, and the measured loudness lands on target."""
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            for name, frequency in (('a.wav', 220), ('b.wav', 330), ('m.mp3', 110), ('pop.wav', 880)):
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency={frequency}:duration=1.2', str(base / name)], check=True)
            (base / 'plan.json').write_text(json.dumps(self.PLAN))
            self.assertEqual(audio.main(['mix', str(base / 'plan.json'), '--out', str(base / 'mix.m4a')]), 0)
            heard = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(base / 'mix.m4a'),
                                    '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-'],
                                   capture_output=True, text=True, check=True)
        measured = check.parse_loudness(heard.stderr)
        self.assertAlmostEqual(measured['lufs'], -14.0, delta=2.0)


class EffectsOverVoiceTests(unittest.TestCase):
    """The effects of a plan are measured against the voice a word at a time, and the ones too close are named."""

    WINDOW = int(audio.RATE * audio.WINDOW)
    # The start of a WAV file of one channel, as ffmpeg writes it.
    HEADER = b'RIFF\xff\xff\xff\xffWAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00'

    def tone(self, seconds, level):
        """A square wave of one level, whose energy in every window is known."""
        return array.array('f', [level, -level] * int(audio.RATE * seconds / 2))

    def speech(self, *spans, level=0.5):
        """Window energies of a voice that speaks only inside the given spans, in seconds."""
        found = {}
        for start, end in spans:
            found.update(audio.energies(self.tone(end - start, level), start))
        return found

    def run_plan(self, sounds, effects, voices=1):
        """Run the command on a plan whose files decode to `sounds`, the voice first; return status, output and errors."""
        queue = list(sounds)

        def runner(command, **kwargs):
            if 'wav' in command:
                return subprocess.CompletedProcess(command, 0, stdout=self.HEADER)
            sound = queue.pop(0)
            return subprocess.CompletedProcess(command, 1 if sound is None else 0, stdout=sound.tobytes() if sound else b'')

        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / 'plan.json'
            plan.write_text(json.dumps({'duration': 3, 'voices': [{'file': 'v.wav', 'start': 0}] * voices, 'effects': effects}))
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = audio.main(['effects', str(plan)], runner=runner)
        return status, out.getvalue(), err.getvalue()

    def test_a_sound_falls_in_the_windows_of_the_film_it_is_heard_in(self):
        """Scenario: a sound starts half way through a window. Rule: its energy is split where it plays, at the plan's volume."""
        found = audio.energies(self.tone(0.05, 1.0), start=1.025, volume=0.5)
        self.assertEqual(sorted(found), [20, 21])
        self.assertAlmostEqual(found[20], self.WINDOW / 2 * 0.25)
        self.assertAlmostEqual(found[21], self.WINDOW / 2 * 0.25)

    def test_a_loud_effect_is_caught_on_the_word_it_covers_however_long_the_voice_is(self):
        """Scenario: a quarter of a second of tone in ten seconds of speech. Rule: the measure is the word, not the film."""
        effect = audio.energies(self.tone(0.25, 0.5), start=4.0)
        (margin, moment), = audio.closest(self.speech((0, 10)), [effect], effect)
        self.assertAlmostEqual(margin, 0.0, delta=0.1)
        self.assertAlmostEqual(moment, 4.0, delta=0.05)

    def test_an_effect_in_a_pause_is_clear_of_the_voice(self):
        """Scenario: a hit at full level between two sentences. Rule: only spoken windows count against an effect."""
        effect = audio.energies(self.tone(0.4, 1.0), start=1.3)
        self.assertEqual(audio.closest(self.speech((0, 1), (2, 3)), [effect], effect), [None])

    def test_the_room_between_words_is_not_speech(self):
        """Scenario: a hit over the noise of the room. Rule: a window far under the voice is a pause, not a word."""
        voice = {**self.speech((0, 3), level=0.005), **self.speech((0, 1), (2, 3))}
        effect = audio.energies(self.tone(0.4, 1.0), start=1.3)
        self.assertEqual(audio.closest(voice, [effect], effect), [None])

    def test_quiet_effects_that_overlap_are_added_up(self):
        """Scenario: four different effects each 8 dB under the voice, at once. Rule: together they are too close."""
        level = 0.5 * 10 ** (-8 / 20)
        one = audio.energies(self.tone(0.5, level), start=1.0)
        together = {window: 4 * energy for window, energy in one.items()}
        voice = self.speech((0, 3))
        self.assertGreater(audio.closest(voice, [one], one)[0][0], audio.CLEAR_OF_VOICE)
        self.assertLess(audio.closest(voice, [one] * 4, together)[0][0], audio.CLEAR_OF_VOICE)

    def test_a_silent_voice_or_no_effect_gives_nothing_to_compare(self):
        """Rule: silence is not speech, and an empty list of effects is an empty answer, not an error."""
        silence, sound = dict.fromkeys(range(5), 0.0), dict.fromkeys(range(5), 1.0)
        self.assertEqual(audio.closest(silence, [sound], sound), [None])
        self.assertEqual(audio.closest(self.speech((0, 1)), [], {}), [])

    def test_the_command_names_the_loud_effect_and_says_how_much_to_take_off(self):
        """Scenario: one effect level with the voice, one 12 dB under it. Rule: exit 1, and only the first is LOUD."""
        effects = [{'file': 'lamp.wav', 'start': 0.5}, {'file': 'tick.wav', 'start': 2.0, 'volume': 0.25}]
        status, out, _ = self.run_plan([self.tone(3, 0.5), self.tone(0.5, 0.5), self.tone(0.5, 0.5)], effects)
        self.assertEqual(status, 1)
        loud, clear = out.splitlines()
        self.assertTrue(loud.startswith('LOUD  lamp.wav at 0.50 s'), loud)
        self.assertIn('take 3.0 dB off', loud)
        self.assertTrue(clear.startswith('OK    tick.wav at 2.00 s'), clear)

    def test_taking_off_what_the_line_says_clears_the_effect(self):
        """Scenario: the same lamp, 3.1 dB lower. Rule: the advice, followed, ends in exit 0."""
        effects = [{'file': 'lamp.wav', 'start': 0.5, 'volume': 10 ** (-3.1 / 20)}]
        status, out, _ = self.run_plan([self.tone(3, 0.5), self.tone(0.5, 0.5)], effects)
        self.assertEqual((status, out[:4]), (0, 'OK  '))

    def test_a_file_that_cannot_be_read_is_not_a_pass(self):
        """Scenario: the voice, then an effect, gives no audio. Rule: exit 2 and no verdict on any effect."""
        effects = [{'file': 'lamp.wav', 'start': 0.5}]
        for sounds in ([None, self.tone(0.5, 0.5)], [self.tone(3, 0.5), None]):
            status, out, err = self.run_plan(sounds, effects)
            self.assertEqual((status, out), (2, ''))
            self.assertIn('no sound', err)

    def test_the_voice_is_decoded_through_a_graph_that_cannot_stall(self):
        """A split drained by a null sink with an endless pad behind it stalled ffmpeg now and then."""
        plan = {'duration': 3.0, 'voices': [{'file': 'a.wav', 'start': 0}]}
        command = audio.voice_command(plan, 'film', 1)
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn(audio.VOICE_CHAIN, graph)
        self.assertTrue(graph.endswith('atrim=0:3.0[out]'), graph)
        for part in ('asplit', 'anullsink', 'apad'):
            self.assertNotIn(part, graph)

    def test_a_silent_voice_file_is_not_a_pass(self):
        """Scenario: the plan names a take with no sound in it. Rule: with no speech to compare, exit 2."""
        status, out, err = self.run_plan([self.tone(3, 0.0), self.tone(0.5, 0.5)], [{'file': 'lamp.wav', 'start': 0.5}])
        self.assertEqual((status, out), (2, ''))
        self.assertIn('no sound', err)

    def test_a_plan_that_cannot_be_used_is_not_reported_as_a_loud_effect(self):
        """Scenario: no plan, broken JSON, a list, a clip with no start. Rule: exit 2 with the reason, never 1."""
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / 'plan.json'
            for text in (None, '{', '[]', '{"duration": 3, "voices": [{"file": "v.wav"}]}'):
                if text is not None:
                    plan.write_text(text)
                err = io.StringIO()
                with self.subTest(text=text), contextlib.redirect_stderr(err):
                    self.assertEqual(audio.main(['effects', str(plan)], runner=lambda *a, **k: self.fail('it ran')), 2)
                    self.assertIn('cannot be measured', err.getvalue())

    def test_a_missing_ffmpeg_is_not_reported_as_a_loud_effect(self):
        """Scenario: the program is not installed. Rule: exit 2, because nothing was measured."""
        def runner(command, **kwargs):
            raise FileNotFoundError(command[0])

        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / 'plan.json'
            plan.write_text('{"duration": 3, "voices": [{"file": "v.wav", "start": 0}]}')
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(audio.main(['effects', str(plan)], runner=runner), 2)

    def test_two_effects_at_one_moment_are_added_as_sounds(self):
        """Scenario: one sound placed twice, each 8 dB under the voice. Rule: the mix doubles its level, so 2 dB are left."""
        quiet = {'file': 'tick.wav', 'start': 1.0, 'volume': 10 ** (-8 / 20)}
        sounds = [self.tone(3, 0.5)] + [self.tone(0.5, 0.5)] * 2
        self.assertEqual(self.run_plan(sounds[:2], [quiet])[0], 0)
        status, out, _ = self.run_plan(sounds, [quiet, quiet])
        self.assertEqual(status, 1)
        self.assertIn('the voice is 1.9 dB over the effects', out)

    def test_the_advice_clears_an_effect_just_past_the_line(self):
        """Scenario: margins that fall between tenths. Rule: what is asked for is never 0.0 and is always enough."""
        for margin in (2.999, 2.96, 1.86, -2.04):
            with self.subTest(margin=margin):
                line, = audio.effects_report([{'file': 'x.wav', 'start': 0}], [(margin, 0.0)])
                self.assertTrue(line.startswith('LOUD'), line)
                shown = float(re.search(r'voice is (-?[\d.]+) dB', line)[1])
                asked = float(re.search(r'([\d.]+) dB off', line)[1])
                self.assertLess(shown, audio.CLEAR_OF_VOICE)
                self.assertGreaterEqual(margin + asked, audio.CLEAR_OF_VOICE)

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_the_margin_is_the_one_the_mix_has_in_every_channel_layout(self):
        """Scenario: a voice and an effect in one or two channels, with and without music. Rule: the real mix decides."""
        def sound(path, *channels):
            shape = '|'.join(f'0.4*sin(2*PI*{frequency}*t)' for frequency in channels)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'aevalsrc={shape}:d=1:s=44100',
                            '-c:a', 'pcm_f32le', str(path)], check=True)

        def level(samples):
            return 10 * audio.math.log10(sum(s * s for s in samples) / len(samples))

        def mixed(base, plan):
            """The margin in the mix itself, before its loudness is normalised: the voice at 0 s, the effect at 2 s."""
            bare = re.sub(r'loudnorm=[^,]*,apad,', '', audio.graph(plan))
            source = [part for name in audio.inputs(plan) for part in ('-i', str(base / name))]
            subprocess.run(['ffmpeg', '-v', 'error', '-y', *source, '-filter_complex', bare, '-map', '[out]',
                            '-ar', '16000', '-c:a', 'pcm_f32le', str(base / 'mix.wav')], check=True)
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(base / 'mix.wav'), '-f', 'f32le', '-'],
                                 capture_output=True, check=True).stdout
            samples = array.array('f', raw)
            second = len(samples) // 3
            return level(samples[second // 5:second * 4 // 5]) - level(samples[second * 11 // 5:second * 14 // 5])

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            sound(base / 'voice1.wav', 400)
            sound(base / 'voice2.wav', 400, 400)
            sound(base / 'effect1.wav', 900)
            sound(base / 'effect2.wav', 900, 1300)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=cl=stereo:d=3',
                            str(base / 'music.wav')], check=True)
            for voice, effect, music in itertools.product((1, 2), (1, 2), (False, True)):
                plan = {'duration': 3, 'voices': [{'file': f'voice{voice}.wav', 'start': 0}],
                        'effects': [{'file': f'effect{effect}.wav', 'start': 2, 'volume': 0.5}]}
                if music:
                    plan['music'] = {'file': 'music.wav'}
                with self.subTest(voice=voice, effect=effect, music=music):
                    real = mixed(base, plan)
                    plan['effects'][0].update(start=0.2)
                    (margin, _), = audio.measure_effects(plan, base)
                    self.assertAlmostEqual(margin, real, delta=0.4)

    def test_a_plan_without_effects_says_so(self):
        """Rule: nothing to measure is said in words, never printed as an empty pass."""
        self.assertEqual(self.run_plan([self.tone(3, 0.5)], [])[:2], (0, 'the plan has no effects\n'))

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_ffmpeg_decodes_the_voice_bus_and_the_effects_of_a_real_plan(self):
        """Generated tones: an effect over the second clip is named, and the same effect in the pause is not."""
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            for name, frequency, seconds in (('a.wav', 300, 1), ('b.wav', 400, 1), ('hit.wav', 900, 0.3)):
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                                f'sine=frequency={frequency}:duration={seconds}', str(base / name)], check=True)
            found = {}
            for start in (1.3, 2.4):
                (base / 'plan.json').write_text(json.dumps({
                    'duration': 3.0, 'voices': [{'file': 'a.wav', 'start': 0}, {'file': 'b.wav', 'start': 2}],
                    'effects': [{'file': 'hit.wav', 'start': start, 'volume': 4}]}))
                with contextlib.redirect_stdout(io.StringIO()):
                    found[start] = audio.main(['effects', str(base / 'plan.json')])
        self.assertEqual(found, {1.3: 0, 2.4: 1})


class DeliveryCheckTests(unittest.TestCase):
    """The delivery check reads ffmpeg's reports and fails on what misses the target."""

    FACTS = {'has_picture': True, 'width': 1080, 'height': 1920, 'fps': 30.0, 'duration': 35.4, 'video_codec': 'h264',
             'pixel_format': 'yuv420p', 'audio_codec': 'aac', 'sample_rate': 48000, 'lufs': -14.5,
             'true_peak': -1.5, 'black': []}

    def want(self, **changes):
        """The script's default target."""
        base = dict(width=1080, height=1920, fps=30, lufs=-14.0, tolerance=1.0, peak=-1.0,
                    min_duration=None, max_duration=None, audio_only=False)
        return argparse.Namespace(**{**base, **changes})

    def failed(self, facts, **changes):
        """Names of the checks that fail for these facts."""
        return [row['check'] for row in check.verdicts(facts, self.want(**changes)) if not row['ok']]

    def test_silent_reel_requires_explicit_opt_in_and_no_track(self):
        silent = {**self.FACTS, 'audio_codec': None, 'lufs': None}
        self.assertEqual(self.failed(silent, silent=True), [])
        self.assertEqual(self.failed(self.FACTS, silent=True), ['audio stream'])
        self.assertEqual(self.failed({**silent, 'width': 720}, silent=True), ['frame size'])
        self.assertEqual(self.failed(silent), ['audio stream', 'loudness'])

    def test_a_film_on_target_passes_every_check(self):
        """The delivered reel's own numbers pass."""
        self.assertEqual(self.failed(self.FACTS), [])

    def test_loud_audio_a_wrong_size_and_a_black_opening_each_fail_by_name(self):
        """Three separate misses are three separate failed rows."""
        facts = {**self.FACTS, 'lufs': -11.5, 'width': 720, 'height': 1280, 'black': [[0.0, 0.4]]}
        self.assertEqual(self.failed(facts), ['frame size', 'loudness', 'first frame'])

    def test_a_film_without_audio_fails_the_audio_and_loudness_rows(self):
        """Silence is a failure to report, never a pass by omission."""
        facts = {**self.FACTS, 'audio_codec': None, 'lufs': None, 'true_peak': None}
        self.assertEqual(self.failed(facts), ['audio stream', 'loudness'])

    def test_the_duration_is_checked_only_when_a_range_is_given(self):
        """A film longer than the asked range fails; with no range the row is absent."""
        self.assertEqual(self.failed(self.FACTS, max_duration=30.0), ['duration'])
        self.assertNotIn('duration', [row['check'] for row in check.verdicts(self.FACTS, self.want())])

    def test_the_loudness_summary_is_read_and_not_the_running_values(self):
        """ebur128 prints a value per frame; only the summary after them is the measurement."""
        text = ('[Parsed_ebur128_0] t: 1.0 I: -30.2 LUFS\n[Parsed_ebur128_0] Summary:\n\n  Integrated loudness:\n'
                '    I:         -14.5 LUFS\n    Threshold: -25.0 LUFS\n\n  True peak:\n    Peak:       -1.5 dBFS\n')
        self.assertEqual(check.parse_loudness(text), {'lufs': -14.5, 'true_peak': -1.5})

    def test_the_probe_reads_a_rational_frame_rate(self):
        """29.97 arrives as 30000/1001 and is not mistaken for 30."""
        data = {'streams': [{'codec_type': 'video', 'width': 1080, 'height': 1920, 'avg_frame_rate': '30000/1001',
                             'codec_name': 'h264', 'pix_fmt': 'yuv420p'}], 'format': {'duration': '10.0'}}
        facts = check.parse_probe(data)
        self.assertEqual(facts['fps'], 29.97)
        self.assertIsNone(facts['audio_codec'])

    def test_a_mix_alone_is_checked_on_its_audio_rows_only(self):
        """A mix has no picture: with the audio-only switch only loudness, peak and codec are judged."""
        facts = {**self.FACTS, 'has_picture': False, 'width': None, 'height': None, 'fps': 0.0, 'video_codec': None,
                 'pixel_format': None}
        rows = check.verdicts(facts, self.want(audio_only=True))
        self.assertEqual([row['check'] for row in rows], ['audio stream', 'loudness', 'true peak'])
        self.assertTrue(all(row['ok'] for row in rows))

    def test_a_file_with_no_video_stream_exits_two(self):
        """An audio file handed to the check is unreadable as a film, not a failed film."""
        def runner(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout='{"streams": [{"codec_type": "audio"}]}',
                                               stderr='')
        self.assertEqual(check.main(['x.m4a'], runner=runner), 2)

    @staticmethod
    def frame(lower):
        """A 6 by 9 grey frame: detail in the upper two thirds, `lower` rows in the last third."""
        busy = bytes([10, 200, 40, 160, 90, 250])
        return [busy] * 6 + list(lower)

    def test_a_flat_lower_third_fails_the_frame_use_check(self):
        """A film that leaves the lower third as a plain gradient in most frames is not using the frame."""
        gradient = [bytes([60] * 6), bytes([58] * 6), bytes([56] * 6)]
        shares = check.empty_thirds([self.frame(gradient)] * 3 + [self.frame([bytes([1, 99, 3, 80, 5, 60])] * 3)])
        self.assertEqual(shares, {'upper': 0.0, 'middle': 0.0, 'lower': 0.75})
        self.assertEqual(self.failed({**self.FACTS, 'empty': shares}), ['frame use'])

    def test_footage_behind_the_lower_third_passes_the_frame_use_check(self):
        """Dim footage still varies along a row, so a backdrop with picture in it is not flat."""
        dim = [bytes([20, 26, 31, 24, 29, 35])] * 3
        shares = check.empty_thirds([self.frame(dim)] * 4)
        self.assertEqual(shares['lower'], 0.0)
        self.assertEqual(self.failed({**self.FACTS, 'empty': shares}), [])

    def test_a_flat_third_left_on_purpose_is_accepted_when_asked(self):
        """--allow-empty drops the frame use row: a minimal design is the user's call, not a defect."""
        rows = check.verdicts({**self.FACTS, 'empty': {'upper': 0.0, 'middle': 0.0, 'lower': 1.0}},
                              self.want(allow_empty=True))
        self.assertNotIn('frame use', [row['check'] for row in rows])

    def test_a_picture_whose_frames_could_not_be_sampled_fails_the_frame_use_check(self):
        """A row that vanishes when the sample is empty would pass a film nobody looked at."""
        unread = {**self.FACTS, 'empty': None}
        self.assertEqual(self.failed(unread), ['frame use'])
        self.assertEqual(self.failed(unread, allow_empty=True), [])
        self.assertNotIn('frame use', self.failed(unread, audio_only=True))

    def test_raw_grey_bytes_split_into_frames_of_rows(self):
        """Two 2 by 3 frames come back as two lists of three two-byte rows; a short tail is dropped."""
        frames = check.split_grey(bytes(range(13)), 2, 3)
        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[1][2], bytes([10, 11]))

    def test_the_sheet_holds_every_sampled_frame(self):
        """Thirty-five seconds at one frame every two seconds is seventeen frames on three rows of six."""
        command = check.sheet_command('f.mp4', 's.jpg', 2.0, 35.4)
        self.assertIn('fps=1/2.0,scale=270:-1,tile=6x3', command)


class CutoutTests(unittest.TestCase):
    """The landing finder reads ground contact from the alpha frames."""

    def frame(self, feet):
        """A 12x8 alpha frame: a body in the upper rows, and feet on the bottom row at the given columns."""
        rows = [bytes(12) for _ in range(8)]
        rows[2] = bytes([0] * 4 + [255] * 4 + [0] * 4)
        if feet:
            rows[7] = bytes(255 if x in feet else 0 for x in range(12))
        return rows

    def test_a_landing_is_the_frame_where_contact_begins(self):
        """Flight, contact, flight, contact gives two landings at the frames contact starts."""
        frames = [self.frame(()), self.frame((8, 9, 10)), self.frame((8, 9, 10)), self.frame(()),
                  self.frame(()), self.frame((2, 3, 4))]
        found = cutout.landings(frames, band=0.125, fps=30)
        self.assertEqual([hit['frame'] for hit in found], [1, 5])
        self.assertEqual(found[0]['time'], round(1 / 30, 3))
        self.assertGreater(found[0]['x'], found[1]['x'])

    def test_a_subject_that_never_leaves_the_ground_reports_no_landing(self):
        """Constant contact has no rising edge, so nothing is claimed."""
        self.assertEqual(cutout.landings([self.frame((5, 6))] * 4, band=0.125, fps=30), [])

    def test_an_empty_alpha_reports_no_landing(self):
        """A file keyed to nothing has no ground to find."""
        self.assertEqual(cutout.landings([[bytes(12)] * 8] * 3, band=0.125, fps=30), [])

    def test_raw_bytes_split_into_whole_frames_only(self):
        """A truncated last frame is dropped, never read short."""
        frames = cutout.split_frames(bytes(range(20)), 3, 2)
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[1], [bytes([6, 7, 8]), bytes([9, 10, 11])])

    def test_the_key_command_keeps_the_alpha_channel(self):
        """The output pixel format carries alpha, and alt-ref frames are off because they drop it."""
        command = cutout.key_command('g.mp4', 's.webm', '0x00ff00', 0.16, 0.08, end=4)
        self.assertEqual(command[command.index('-pix_fmt') + 1], 'yuva420p')
        self.assertEqual(command[command.index('-auto-alt-ref') + 1], '0')
        self.assertEqual(command[command.index('-to') + 1], '4')

    def test_the_spill_removed_follows_the_key_colour(self):
        """A blue key removes blue spill, so a subject wearing green keeps its green; a green key removes green."""
        blue = cutout.key_command('b.mp4', 's.webm', '0x0540fb', 0.16, 0.08)
        green = cutout.key_command('g.mp4', 's.webm', '0x04b044', 0.16, 0.08)
        self.assertIn('despill=type=blue', blue[blue.index('-vf') + 1])
        self.assertIn('despill=type=green', green[green.index('-vf') + 1])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_a_keyed_green_clip_has_alpha_and_its_landing_is_found(self):
        """A box that drops onto the bottom edge of a green frame is keyed, and its landing is timed."""
        with tempfile.TemporaryDirectory() as folder:
            green, subject, out = (Path(folder) / name for name in ('g.mp4', 's.webm', 'hits.json'))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x00ff00:s=192x320:r=10:d=1',
                            '-vf', "drawbox=x=80:y=100:w=40:h=60:color=red:t=fill:enable='lt(t,0.5)',"
                                   "drawbox=x=80:y=260:w=40:h=60:color=red:t=fill:enable='gte(t,0.5)'",
                            '-pix_fmt', 'yuv420p', str(green)], check=True)
            self.assertEqual(cutout.main(['key', str(green), '--out', str(subject)]), 0)
            self.assertEqual(cutout.main(['strikes', str(subject), '--out', str(out)]), 0)
            found = json.loads(out.read_text())
        self.assertEqual(len(found), 1)
        self.assertAlmostEqual(found[0]['time'], 0.5, delta=0.11)


class CloseUpTests(unittest.TestCase):
    """The delivery check writes what its small sheet cannot show."""

    def test_a_close_up_is_half_the_frame_beside_the_next_frame(self):
        """Rule: full size, never scaled, and two neighbouring frames so a flicker shows."""
        command = check.closeup_command('f.mp4', 'c.jpg', 4.5, 'lower', 1920)
        self.assertEqual(command[command.index('-ss') + 1], '4.500')
        self.assertEqual(command[command.index('-vf') + 1], 'crop=iw:960:0:960,tile=2x1')
        self.assertNotIn('scale', ' '.join(command))

    def test_the_close_ups_cover_the_film_and_stay_inside_it(self):
        """Scenario: a 7.2 s film read every 3 s, and one shorter than a single stretch."""
        self.assertEqual(check.closeup_times(7.2, 3.0), [1.5, 4.5])
        self.assertEqual(check.closeup_times(0.5, 3.0), [0.4])

    def test_both_halves_are_written_for_every_moment(self):
        """Rule: a hand is in the upper half and a foot in the lower; neither half is skipped."""
        seen = []

        def run(command, **_):
            seen.append(Path(command[-1]).name)
            Path(command[-1]).write_bytes(b'picture')
            return subprocess.CompletedProcess(command, 0, b'', b'')
        with tempfile.TemporaryDirectory() as folder:
            written = check.write_closeups('f.mp4', folder, {'duration': 6.0, 'height': 1920}, 3.0, run)[0]
        self.assertEqual(seen, ['closeup-001.500-upper.jpg', 'closeup-001.500-lower.jpg',
                                'closeup-004.500-upper.jpg', 'closeup-004.500-lower.jpg'])
        self.assertEqual(len(written), 4)

    def run_check(self, fails, *options):
        """Exit status, JSON report and plain text of a check whose numbers all pass; `fails(name)` gives a picture's exit status when it is not written."""
        def run(command, **_):
            status = fails(Path(command[-1]).name)
            if status is None:
                Path(command[-1]).write_bytes(b'picture')
            return subprocess.CompletedProcess(command, status or 0, b'', b'')
        facts = {**DeliveryCheckTests.FACTS, 'duration': 6.0, 'empty': {}}
        found = []
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(check, 'measure', lambda video, runner: facts):
            asked = ['f.mp4', '--sheet', str(Path(folder) / 'sheet.jpg'), '--closeups', str(Path(folder) / 'near')]
            for more in (['--json'], []):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    found.append(check.main(asked + list(options) + more, runner=run))
                found.append(out.getvalue())
        return found[0], json.loads(found[1]), found[2], found[3]

    def test_a_check_with_every_picture_written_passes_and_names_them(self):
        """Scenario: the numbers pass, the sheet and four close-ups exist. Exit 0 and a line that says to read them."""
        status, report, plain_status, text = self.run_check(lambda name: None)
        self.assertEqual((status, plain_status, len(report['closeups']), report['unwritten']), (0, 0, 4, []))
        self.assertIn('LOOK  4 close-up(s)', text)
        self.assertNotIn('FAIL', text)

    def test_a_close_up_that_was_not_written_fails_the_check(self):
        """Scenario: one close-up fails, with exit 1 or with exit 0 and no file. Rule: a picture to read that is missing is no pass."""
        for exit_status in (1, 0):
            with self.subTest(exit_status):
                status, report, plain_status, text = self.run_check(
                    lambda name: exit_status if name == 'closeup-004.500-lower.jpg' else None)
                self.assertEqual((status, plain_status), (1, 1))
                self.assertEqual([Path(path).name for path in report['unwritten']], ['closeup-004.500-lower.jpg'])
                self.assertEqual(len(report['closeups']), 3)
                self.assertNotIn('closeup-004.500-lower.jpg', ' '.join(report['closeups']))
                self.assertIn('FAIL  pictures to read', text)
                self.assertIn('closeup-004.500-lower.jpg', text)

    def test_no_close_up_at_all_does_not_look_like_a_clean_check(self):
        """Scenario: every close-up fails. The text still says what is missing instead of dropping the line."""
        status, report, plain_status, text = self.run_check(lambda name: 1 if name.startswith('closeup') else None)
        self.assertEqual((status, plain_status, report['closeups'], len(report['unwritten'])), (1, 1, [], 4))
        self.assertIn('FAIL  pictures to read', text)

    def test_a_frame_sheet_that_was_not_written_fails_the_check(self):
        """Scenario: the sheet is asked for and ffmpeg does not write it. The film is not passed unseen."""
        status, report, plain_status, text = self.run_check(lambda name: 1 if name == 'sheet.jpg' else None)
        self.assertEqual((status, plain_status), (1, 1))
        self.assertEqual([Path(path).name for path in report['unwritten']], ['sheet.jpg'])
        self.assertIn('sheet.jpg', text)


class EffectTemplateTests(unittest.TestCase):
    """Every stored effect scene keeps the contract the render engine needs."""

    TEMPLATES = sorted((ROOT / 'plugins' / 'bymax-video' / 'skills' / 'compose' / 'starter' / 'effects').glob('*.html'))

    def test_every_catalogue_template_exists(self):
        """A `**Template:**` line that names a missing file sends the next film to nothing."""
        named = set()
        for page in (ROOT / 'plugins' / 'bymax-video' / 'skills' / 'effects' / 'references').glob('*.md'):
            named.update(re.findall(r'starter/effects/([a-z0-9-]+\.html)', page.read_text()))
        self.assertTrue(named)
        self.assertEqual(named - {path.name for path in self.TEMPLATES}, set())

    def test_a_template_registers_one_paused_timeline_under_its_own_id(self):
        """Rule: the engine seeks a paused timeline registered under the composition id of the root."""
        self.assertTrue(self.TEMPLATES)
        for path in self.TEMPLATES:
            text = path.read_text()
            with self.subTest(path.name):
                ids = re.findall(r'data-composition-id="([^"]+)"', text)
                self.assertEqual(len(ids), 1)
                self.assertIn('<template', text)
                self.assertIn('gsap.timeline({ paused: true })'.replace(' ', ''), text.replace(' ', ''))
                self.assertIn(f'window.__timelines["{ids[0]}"]', text)

    def test_a_template_renders_the_same_frame_every_time(self):
        """Rule 4 of the scene contract: no clock, no chance, no timer, no endless repeat."""
        for path in self.TEMPLATES:
            text = path.read_text()
            with self.subTest(path.name):
                for banned in ('Math.random', 'Date.now', 'performance.now', 'setTimeout', 'setInterval', 'repeat: -1'):
                    self.assertNotIn(banned, text)
                self.assertIsNone(re.search(r'(?m)^\s*animation(?:-name)?\s*:', text))

    def test_a_template_reads_only_the_colours_the_starter_or_the_scene_sets(self):
        """Scenario: every `var(--name)` a stored scene reads, against the starter's root and the scene's own rules. Rule: a name nothing sets draws nothing, so a stored scene reads none."""
        named = re.compile(r'"?(--[a-z0-9-]+)"?\s*:')
        root = set(named.findall((self.TEMPLATES[0].parent.parent / 'index.html').read_text()))
        self.assertTrue(root)
        for path in self.TEMPLATES:
            text = path.read_text()
            with self.subTest(path.name):
                self.assertEqual(set(re.findall(r'var\((--[a-z0-9-]+)', text)) - root - set(named.findall(text)), set())

    def test_a_template_leaves_showing_and_hiding_to_the_engine(self):
        """Rule 2 of the scene contract: `display` and `visibility` are never tweened."""
        for path in self.TEMPLATES:
            text = path.read_text()
            with self.subTest(path.name):
                self.assertIsNone(re.search(r'\btl\.\w+\([^;]*?\b(?:display|visibility)\s*:', text))


class PersonCutoutTests(unittest.TestCase):
    """A real person is cut out and tracked with the system's own models, on a Mac only."""

    def test_the_person_tools_say_why_they_cannot_run_elsewhere(self):
        """Another system, or a Mac without the compiler, gets a reason instead of a crash."""
        self.assertIn('macOS', cutout.vision_missing(lambda: 'Linux', lambda name: '/usr/bin/swift'))
        self.assertIn('xcode-select', cutout.vision_missing(lambda: 'Darwin', lambda name: None))
        self.assertIsNone(cutout.vision_missing(lambda: 'Darwin', lambda name: '/usr/bin/swift'))

    def test_the_frames_are_encoded_at_the_footage_size_and_rate(self):
        """The frames carry no header: a wrong size or rate would shear or drift the cut-out."""
        frames, encode = cutout.person_command('take.mp4', 'person.webm', 'person', 1080, 1920, '30/1')
        self.assertEqual(frames[-3:], ['take.mp4', 'person', 'fingers'])
        self.assertTrue(frames[-4].endswith('video-matte.swift'))
        self.assertEqual(encode[encode.index('-pix_fmt') + 1], 'bgra')
        self.assertEqual(encode[encode.index('-s') + 1], '1080x1920')
        self.assertEqual(encode[encode.index('-r') + 1], '30/1')
        self.assertEqual(encode[-1], 'person.webm')

    def test_the_cut_out_keeps_the_colours_of_its_footage(self):
        """Rule: RGB frames are encoded with the bt709 matrix and range, or the body shifts in colour."""
        _, encode = cutout.person_command('take.mp4', 'person.webm', 'person', 1080, 1920, '30/1')
        self.assertIn('out_color_matrix=bt709:out_range=tv', encode[encode.index('-vf') + 1])
        self.assertEqual(encode[encode.index('-colorspace') + 1], 'bt709')
        self.assertEqual(encode[encode.index('-color_range') + 1], 'tv')
        self.assertEqual(encode[encode.index('-auto-alt-ref') + 1], '0')

    def test_an_object_and_a_whole_hand_are_asked_of_the_program(self):
        """Scenario: --subject any --hands whole. Both words reach the program, which must know them."""
        seen = []

        def popen(command, **_):
            seen.append(command)
            return mock.Mock(stdout=io.BytesIO(), wait=lambda: 0)

        def run(command, **_):
            if command[0] == 'ffprobe':
                return subprocess.CompletedProcess(command, 0, '1080,1920,30/1\n', '')
            return subprocess.CompletedProcess(command, 0, b'', b'')
        self.assertEqual(cutout.cut_person('cup.mp4', 'cup.webm', 'any', 'whole', run, popen), 0)
        self.assertEqual(seen[0][-2:], ['any', 'whole'])
        usage = (SCRIPTS / 'video-matte.swift').read_text()
        self.assertIn('[person|any] [fingers|whole]', usage)

    def body(self, extra=()):
        """A 12x10 alpha frame: a solid block with a soft rim that touches it, plus extra (x, y, value) pixels."""
        rows = [bytearray(12) for _ in range(10)]
        for y in range(2, 6):
            for x in range(3, 7):
                rows[y][x] = 255
        for y in range(2, 6):
            rows[y][7] = 120
        for x, y, value in extra:
            rows[y][x] = value
        return [bytes(row) for row in rows]

    def test_a_soft_rim_that_touches_the_body_is_not_haze(self):
        """A clean outline has half-transparent pixels beside solid ones: they are not counted."""
        self.assertEqual(cutout.haze([self.body()]), [0.0])

    def test_transparency_away_from_the_body_is_counted_against_it(self):
        """Scenario: a smear two pixels from the body, as under a moving foot. Four pixels over sixteen solid."""
        smear = [(9, 8, 90), (10, 8, 90), (9, 9, 60), (10, 9, 60)]
        self.assertEqual(cutout.haze([self.body(smear)]), [0.25])

    def test_a_frame_with_no_subject_is_reported_blank_and_fails(self):
        """A cut-out that loses the subject for a frame would blink: it never passes."""
        found = cutout.edge_report(cutout.haze([self.body(), [bytes(12)] * 10]))
        self.assertEqual((found['blank'], found['ok']), (1, False))

    def test_a_steady_clean_cut_out_passes_and_one_that_flickers_fails(self):
        """Rule: both the worst haze and the worst change between two frames stay under their limits."""
        smear = [(x, y, 90) for x in (9, 10, 11) for y in (7, 8, 9)]
        steady = cutout.edge_report(cutout.haze([self.body()] * 3))
        self.assertEqual((steady['haze'], steady['jump'], steady['ok']), (0.0, 0.0, True))
        flicker = cutout.edge_report(cutout.haze([self.body(), self.body(smear), self.body()]))
        self.assertEqual((flicker['haze'], flicker['jump'], flicker['ok']), (0.5625, 0.5625, False))
        self.assertIn('flickers or carries haze', cutout.edge_lines(flicker)[-1])
        self.assertEqual(cutout.edge_lines(steady)[-1], 'the outline is steady')

    def test_an_empty_cut_out_is_said_plainly(self):
        """No frame with a subject: one line, and the verdict is a failure."""
        found = cutout.edge_report(cutout.haze([[bytes(12)] * 10]))
        self.assertFalse(found['ok'])
        self.assertEqual(cutout.edge_lines(found), ['no frame shows a subject: the cut-out is empty'])

    def test_edges_exits_with_the_verdict(self):
        """The command is a gate: exit 0 for a steady cut-out, 1 for one with haze."""
        def runner(frames):
            def run(command, **_):
                if command[0] == 'ffprobe':
                    return subprocess.CompletedProcess(command, 0, '12,10,30/1\n', '')
                return subprocess.CompletedProcess(command, 0, b''.join(b''.join(frame) for frame in frames), b'')
            return run
        smear = [(x, y, 90) for x in (9, 10, 11) for y in (7, 8, 9)]
        with mock.patch.object(cutout, 'EDGE_WIDTH', 12), contextlib.redirect_stdout(io.StringIO()) as out:
            clean = cutout.main(['edges', 'p.webm', '--json'], runner([self.body()] * 2))
            hazy = cutout.main(['edges', 'p.webm'], runner([self.body(smear)] * 2))
        self.assertEqual((clean, hazy), (0, 1))
        self.assertTrue(json.loads(out.getvalue().splitlines()[0])['ok'])

    def laid(self, pixels, width=4, height=2):
        """One laid-out audit frame: per pixel (footage, body, back, alpha, body trust, back trust)."""
        blank = ((0, 0, 0), (0, 0, 0), (0, 0, 0), 0, 0, 0)
        rows = []
        for y in range(height):
            cells = [pixels.get((x, y), blank) for x in range(width)]
            row = bytearray()
            for plane in range(6):
                for cell in cells:
                    value = cell[plane]
                    row += bytes(value) if isinstance(value, tuple) else bytes([value] * 3)
            rows.append(bytes(row))
        return b''.join(rows)

    def test_a_solid_pixel_with_the_backgrounds_colour_is_a_leak(self):
        """Scenario: sky between two dark fingers was kept. Rule: solid, background-coloured, body beside it differs."""
        sky, hand = (240, 230, 200), (40, 30, 20)
        frame = self.laid({(0, 0): (hand, hand, sky, 255, 255, 200), (1, 0): (sky, hand, sky, 255, 255, 200)})
        self.assertEqual(cutout.leaks(frame, 4, 2), (2, 1))

    def test_a_body_part_that_resembles_the_background_is_not_a_leak(self):
        """Scenario: a white sock on a bright road. The body beside the pixel has the same colour, so colour cannot tell."""
        pale = (236, 228, 204)
        frame = self.laid({(1, 0): (pale, pale, (240, 230, 200), 255, 255, 200)})
        self.assertEqual(cutout.leaks(frame, 4, 2), (1, 0))

    def test_only_solid_pixels_near_the_outline_are_judged(self):
        """Deep inside the body no background colour is known; a half-transparent pixel is the rim, not a leak."""
        sky, hand = (240, 230, 200), (40, 30, 20)
        frame = self.laid({(0, 0): (sky, hand, sky, 255, 255, 2), (1, 0): (sky, hand, sky, 120, 255, 200)})
        self.assertEqual(cutout.leaks(frame, 4, 2), (1, 0))

    def test_the_leak_row_reports_the_worst_frame_and_fails_past_the_limit(self):
        """Rule: one frame with a rim of old background fails the cut-out, whatever the mean."""
        clean = cutout.leak_report([(1000, 1), (1000, 2)])
        self.assertEqual((clean['leak'], clean['leak_mean'], clean['leak_ok']), (0.002, 0.0015, True))
        self.assertFalse(cutout.leak_report([(1000, 1), (1000, 30)])['leak_ok'])
        self.assertFalse(cutout.leak_report([(0, 0)])['leak_ok'])

    def test_the_audit_reads_the_footage_and_the_cut_out_at_the_same_frames(self):
        """The colours are compared pixel for pixel, so both inputs are thinned and halved the same way."""
        graph = cutout.leak_graph(30)
        self.assertEqual(graph.count("select='not(mod(n,30))',scale=iw/2:ih/2"), 2)
        self.assertIn('alphaextract', graph)
        self.assertTrue(graph.endswith('hstack=6,format=rgb24'))

    def test_the_sheets_follow_the_tracked_hands_feet_and_head(self):
        """Scenario: a track file. Each crop is centred on its joint and kept inside the frame."""
        track = {'frames': [{'t': 0.0, 'joints': {'head_joint': [0.5, 0.1], 'left_hand_joint': [0.98, 0.5]}}]}
        found = cutout.boxes(track, [0.0], 1080, 1920)
        self.assertEqual(found['head'], [(0.0, (200, 200, 440, 92))])
        self.assertEqual(found['hands'], [(0.0, (540, 640, 270, 640)), (0.0, (190, 160, 890, 880))])
        self.assertEqual(found['feet'], [(0.0, (540, 640, 270, 1280))])

    def test_one_hand_of_the_pair_lost_shows_the_fixed_third_beside_the_other(self):
        """Scenario: both hands, then the left alone, then the right alone. Rule: a hand the pose lost is still looked for."""
        track = {'frames': [{'t': 0.0, 'joints': {'left_hand_joint': [0.5, 0.5], 'right_hand_joint': [0.6, 0.5]}},
                            {'t': 1.0, 'joints': {'left_hand_joint': [0.5, 0.5]}},
                            {'t': 2.0, 'joints': {'right_hand_joint': [0.6, 0.5], 'left_hand_joint': None}}]}
        third = (540, 640, 270, 640)
        hands = cutout.boxes(track, [0.0, 1.0, 2.0], 1080, 1920)['hands']
        self.assertEqual([(time, crop == third) for time, crop in hands],
                         [(0.0, False), (0.0, False), (1.0, True), (1.0, False), (2.0, True), (2.0, False)])

    def test_a_moment_the_track_lost_a_part_in_shows_its_fixed_third(self):
        """Scenario: a hand tracked at one moment and lost at the next. Rule: every sampled moment is shown for every part."""
        track = {'frames': [{'t': 0.0, 'joints': {'left_hand_joint': [0.5, 0.5], 'right_hand_joint': [0.6, 0.5]}},
                            {'t': 1.0, 'joints': {'head_joint': [0.5, 0.1]}}, {'t': 2.0}]}
        found = cutout.boxes(track, [0.0, 1.0, 2.0], 1080, 1920)
        self.assertEqual([time for time, _ in found['hands']], [0.0, 0.0, 1.0, 2.0])
        self.assertEqual(found['hands'][2:], [(1.0, (540, 640, 270, 640)), (2.0, (540, 640, 270, 640))])
        self.assertEqual([time for time, _ in found['head']], [0.0, 1.0, 2.0])
        self.assertEqual(cutout.boxes(track, [], 1080, 1920), {'head': [], 'hands': [], 'feet': []})

    def test_without_a_track_the_sheets_show_fixed_thirds(self):
        """Scenario: no track file. Three regions are still written, one row per moment."""
        found = cutout.boxes(None, [0.0, 2.0], 1080, 1920)
        self.assertEqual(sorted(found), ['feet', 'hands', 'head'])
        self.assertEqual(found['feet'][1], (2.0, (540, 640, 270, 1280)))

    def test_a_sheet_row_shows_the_footage_beside_the_cut_out_on_two_backdrops(self):
        """Rule: both inputs are sought to the same moment and cropped alike, and the command ends on its own."""
        command = cutout.sheet_command('take.mp4', 'p.webm', 1.5, (190, 160, 20, 40), 'row.png')
        self.assertEqual([command[at + 1] for at, part in enumerate(command) if part == '-ss'], ['1.500', '1.500'])
        graph = command[command.index('-filter_complex') + 1]
        self.assertEqual(graph.count('crop=190:160:20:40,scale=540:454:flags=neighbor'), 2)
        self.assertIn('color=c=0x1040c0:s=540x454:d=1', graph)
        self.assertIn('color=c=0xf4f4f4:s=540x454:d=1', graph)
        self.assertTrue(graph.endswith('hstack=3:shortest=1'))

    def test_every_row_of_a_sheet_is_one_width_whatever_its_crop(self):
        """Rule: a tracked crop and a fixed third are stacked in one sheet, so no row may be wider than another."""
        for width, height in ((1080, 1920), (2160, 3840), (480, 854)):
            track = {'frames': [{'t': 0.0, 'joints': {'left_hand_joint': [0.5, 0.5]}}]}
            pane = cutout.pane_width(width)
            sizes = set()
            for cells in cutout.boxes(track, [0.0], width, height).values():
                for time, crop in cells:
                    command = cutout.sheet_command('take.mp4', 'p.webm', time, crop, 'row.png', pane)
                    graph = command[command.index('-filter_complex') + 1]
                    sizes.add(graph.split(':d=1')[0].rsplit('s=', 1)[1].split('x')[0])
                    self.assertGreaterEqual(pane, crop[0])
            self.assertEqual(sizes, {str(pane)})

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_the_real_audit_writes_every_sheet_for_a_track_that_loses_a_hand_now_and_then(self):
        """Scenario: ffmpeg itself stacks the rows of a track with both hands, one hand and none at the sampled moments."""
        joints = [{'head_joint': [0.5, 0.2], 'left_hand_joint': [0.4, 0.5], 'right_hand_joint': [0.6, 0.5]},
                  {'head_joint': [0.5, 0.2], 'left_hand_joint': [0.4, 0.5]}, {'head_joint': [0.5, 0.2]}]
        track = {'frames': [{'t': index / 10, 'joints': joints[index // 2 % 3]} for index in range(10)]}
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            green, subject, file = (Path(folder) / name for name in ('g.mp4', 's.webm', 'track.json'))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x00ff00:s=192x320:r=10:d=1',
                            '-vf', 'drawbox=x=60:y=40:w=70:h=240:color=red:t=fill', '-pix_fmt', 'yuv420p', str(green)],
                           check=True)
            self.assertEqual(cutout.main(['key', str(green), '--out', str(subject)]), 0)
            file.write_text(json.dumps(track))
            cutout.main(['audit', str(green), str(subject), '--out', str(Path(folder) / 'audit'), '--track', str(file)])
            saved = json.loads((Path(folder) / 'audit' / 'audit.json').read_text())
            written = sorted(sheet.name for sheet in (Path(folder) / 'audit').glob('audit-*.jpg') if sheet.stat().st_size)
        self.assertEqual(saved['unwritten'], [])
        self.assertEqual(written, ['audit-feet.jpg', 'audit-hands-all-1.jpg', 'audit-hands.jpg', 'audit-head.jpg'])
        self.assertEqual([(row['from'], row['to']) for row in saved['hand_sheets']], [(0.0, 0.9)])

    def test_the_audit_fails_a_steady_cut_out_that_kept_old_background(self):
        """Scenario: no haze, no flicker, a rim of the old scene. The audit exits 1 and still names the sheets."""
        sky, hand = (240, 230, 200), (40, 30, 20)
        rim = self.laid({(x, y): (sky if x else hand, hand, sky, 255, 255, 200) for x in range(4) for y in range(2)},
                        6, 5)

        def run(command, **_):
            if command[0] == 'ffprobe':
                return subprocess.CompletedProcess(command, 0, '12,10,30/1\n', '')
            if 'hstack=6,format=rgb24' in command[command.index('-filter_complex') + 1 if '-filter_complex' in command else 0]:
                return subprocess.CompletedProcess(command, 0, rim, b'')
            if command[-1] == '-':
                return subprocess.CompletedProcess(command, 0, b''.join(self.body()) * 2, b'')
            Path(command[-1]).write_bytes(b'jpg')
            return subprocess.CompletedProcess(command, 0, b'', b'')
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'EDGE_WIDTH', 12), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            status = cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder], run)
            saved = json.loads((Path(folder) / 'audit.json').read_text())
            sheets = sorted(path.name for path in Path(folder).glob('audit-*.jpg'))
        self.assertEqual(status, 1)
        self.assertTrue(saved['leak'] > cutout.LEAK_LIMIT and saved['haze'] == 0)
        self.assertEqual(sheets, ['audit-feet.jpg', 'audit-hands.jpg', 'audit-head.jpg'])
        self.assertIn('the numbers fail', out.getvalue())
        self.assertEqual(out.getvalue().count('look at '), 3)

    def audit_runner(self, fails, rate='30/1'):
        """A stand-in for ffmpeg during an audit of a two-frame cut-out at `rate`; `fails(command)` gives the exit status of a command that writes nothing."""
        sky, hand = (240, 230, 200), (40, 30, 20)
        clean = self.laid({(x, y): (hand, hand, sky, 255, 255, 200) for x in range(4) for y in range(2)}, 6, 5)

        def run(command, **_):
            if command[0] == 'ffprobe':
                return subprocess.CompletedProcess(command, 0, f'12,10,{rate}\n', '')
            if '-filter_complex' in command and command[command.index('-filter_complex') + 1].endswith('format=rgb24'):
                return subprocess.CompletedProcess(command, 0, clean, b'')
            if command[-1] == '-':
                return subprocess.CompletedProcess(command, 0, b''.join(self.body()) * 2, b'')
            status = fails(command)
            if status is not None:
                return subprocess.CompletedProcess(command, status, b'', b'')
            Path(command[-1]).write_bytes(b'picture')
            return subprocess.CompletedProcess(command, 0, b'', b'')
        return run

    def run_audit(self, fails, track=None):
        """Exit status, saved report and printed text of an audit whose numbers all pass."""
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'EDGE_WIDTH', 12), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            extra = []
            if track is not None:
                (Path(folder) / 'track.json').write_text(json.dumps(track))
                extra = ['--track', str(Path(folder) / 'track.json')]
            status = cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder, *extra], self.audit_runner(fails))
            saved = json.loads((Path(folder) / 'audit.json').read_text())
        return status, saved, out.getvalue()

    BOTH_HANDS = {'frames': [{'t': 0, 'joints': {
        'head_joint': [0.5, 0.2], 'left_hand_joint': [0.3, 0.5], 'right_hand_joint': [0.7, 0.5],
        'left_foot_joint': [0.4, 0.9], 'right_foot_joint': [0.6, 0.9]}}]}

    def audit_in_folder(self, runner, before=lambda folder: None):
        """Exit status, saved report and the sheets left in the folder, for an audit run after `before(folder)`."""
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'EDGE_WIDTH', 12), \
                contextlib.redirect_stdout(io.StringIO()):
            before(Path(folder))
            (Path(folder) / 'track.json').write_text(json.dumps(self.BOTH_HANDS))
            status = cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder,
                                  '--track', str(Path(folder) / 'track.json')], runner)
            saved = json.loads((Path(folder) / 'audit.json').read_text())
            left = sorted(path.name for path in Path(folder).glob('audit-*.jpg'))
        return status, saved, left

    def test_a_crop_that_could_not_be_cut_leaves_its_sheet_unwritten(self):
        """Scenario: both hands are tracked and the crop of one fails. Rule: a sheet lacking a crop it was asked for is no pass."""
        for exit_status in (1, 0):
            with self.subTest(exit_status):
                status, saved, text = self.run_audit(
                    lambda command: exit_status if command[-1].endswith('.hands-0.png') else None, self.BOTH_HANDS)
                self.assertEqual(status, 1)
                self.assertEqual(saved['unwritten'], ['hands'])
                self.assertEqual(sorted(Path(sheet).name for sheet in saved['sheets']),
                                 ['audit-feet.jpg', 'audit-head.jpg'])
                self.assertNotIn('audit-hands.jpg', text)
                self.assertIn('the hands sheet could not be written', text)

    def test_a_sheet_left_by_an_earlier_audit_is_not_taken_for_this_one(self):
        """Scenario: the folder holds an old hands sheet and this run writes none. Rule: only a sheet this audit wrote is named or left to read."""
        status, saved, left = self.audit_in_folder(
            self.audit_runner(lambda command: 0 if command[-1].endswith('audit-hands.jpg') else None),
            lambda folder: (folder / 'audit-hands.jpg').write_bytes(b'old'))
        self.assertEqual((status, saved['unwritten']), (1, ['hands']))
        self.assertEqual(left, ['audit-feet.jpg', 'audit-hands-all-1.jpg', 'audit-head.jpg'])

    def test_a_sheet_a_failed_stack_left_behind_is_removed(self):
        """Scenario: stacking the hands sheet fails after writing part of it. Rule: no file is left for a sheet reported as unwritten."""
        written = self.audit_runner(lambda command: None)

        def run(command, **keywords):
            done = written(command, **keywords)
            if command[-1].endswith('audit-hands.jpg'):
                return subprocess.CompletedProcess(command, 1, b'', b'')
            return done
        status, saved, left = self.audit_in_folder(run)
        self.assertEqual((status, saved['unwritten']), (1, ['hands']))
        self.assertEqual(left, ['audit-feet.jpg', 'audit-hands-all-1.jpg', 'audit-head.jpg'])

    def test_a_crop_file_left_by_an_interrupted_audit_is_not_taken_for_this_one(self):
        """Scenario: the folder holds a crop an interrupted audit left, and this run's crop of that name writes nothing. Rule: only a crop this audit cut goes into a sheet."""
        for exit_status in (0, 1):
            with self.subTest(exit_status):
                status, saved, left = self.audit_in_folder(
                    self.audit_runner(lambda command: exit_status if command[-1].endswith('.hands-0.png') else None),
                    lambda folder: (folder / '.hands-0.png').write_bytes(b'stale'))
                self.assertEqual((status, saved['unwritten']), (1, ['hands']))
                self.assertEqual(left, ['audit-feet.jpg', 'audit-hands-all-1.jpg', 'audit-head.jpg'])

    def test_an_audit_that_cannot_measure_leaves_no_earlier_verdict(self):
        """Scenario: the folder holds a passed audit and this run stops while measuring. Rule: no report and no sheet of an earlier audit stays to be read as this one's."""
        def run(command, **_):
            if command[0] == 'ffprobe':
                return subprocess.CompletedProcess(command, 0, '12,10,30/1\n', '')
            raise subprocess.CalledProcessError(1, command)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'EDGE_WIDTH', 12):
            (Path(folder) / 'audit.json').write_text('{"ok": true, "unwritten": []}')
            for name in cutout.REGIONS:
                (Path(folder) / f'audit-{name}.jpg').write_bytes(b'old')
            with self.assertRaises(subprocess.CalledProcessError):
                cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder], run)
            self.assertEqual(sorted(path.name for path in Path(folder).iterdir()), [])

    def test_an_audit_leaves_only_its_report_and_its_sheets(self):
        """Scenario: a clean audit, and one whose hands crop fails. Rule: the pictures a sheet is made from are gone when the audit ends, whatever its result."""
        for failing in (None, '.hands-0.png'):
            with self.subTest(failing), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(cutout, 'EDGE_WIDTH', 12), contextlib.redirect_stdout(io.StringIO()):
                cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder], self.audit_runner(
                    lambda command: 1 if failing and command[-1].endswith(failing) else None))
                left = sorted(path.name for path in Path(folder).iterdir())
                self.assertEqual([name for name in left if not name.startswith('audit')], [])
                self.assertIn('audit.json', left)

    def hands_track(self, count, rate=10):
        """A track of `count` samples at `rate` a second, both hands in every one."""
        return {'frames': [{'t': index / rate, 'joints': {
            'head_joint': [0.5, 0.2], 'left_hand_joint': [0.3, 0.5], 'right_hand_joint': [0.7, 0.5],
            'left_foot_joint': [0.4, 0.9], 'right_foot_joint': [0.6, 0.9]}} for index in range(count)]}

    def test_a_hand_moment_is_a_sample_that_holds_a_hand_inside_the_cut_out(self):
        """Scenario: samples with both hands, one hand, none, and one after the cut-out's last frame. Rule: a moment is shown for every hand the track holds while the cut-out lasts, and for nothing else."""
        both = {'left_hand_joint': [0.5, 0.5], 'right_hand_joint': [0.0, 1.0]}
        track = {'frames': [{'t': 0.0, 'joints': both}, {'t': 0.1, 'joints': {'left_hand_joint': [0.5, 0.5]}},
                            {'t': 0.2, 'joints': {'head_joint': [0.5, 0.1]}}, {'t': 0.3, 'joints': both}]}
        found = cutout.hand_moments(track, 1080, 1920, 0.25)
        self.assertEqual([(time, len(crops)) for time, crops in found], [(0.0, 2), (0.1, 1)])
        self.assertEqual(found[0][1], [(220, 220, 430, 850), (220, 220, 0, 1700)])
        self.assertEqual(cutout.hand_moments(None, 1080, 1920, 9), [])

    def test_more_moments_than_the_sheets_hold_are_thinned_across_the_whole_clip(self):
        """Scenario: a track of 200 samples with both hands. Rule: the kept moments fit the sheets and run from the first sample to the last tenth of the clip."""
        found = cutout.hand_moments(self.hands_track(200), 1080, 1920, 60)
        most = cutout.HAND_GRID[0] * cutout.HAND_GRID[1] * cutout.HAND_SHEETS
        self.assertLessEqual(sum(len(crops) for _, crops in found), most)
        self.assertEqual(found[0][0], 0.0)
        self.assertGreater(found[-1][0], 19.9 * 0.9)

    def test_a_hand_cell_shows_the_footage_beside_the_cut_out_at_one_moment(self):
        """Scenario: the command of one cell. Rule: both files are read at the same time and cropped alike, the cut-out over the saturated backdrop."""
        command = cutout.cell_command('take.mp4', 'p.webm', 1.5, (220, 220, 430, 850), 'cell.jpg')
        graph = command[command.index('-filter_complex') + 1]
        self.assertEqual([command[index + 1] for index, part in enumerate(command) if part == '-ss'], ['1.500', '1.500'])
        self.assertEqual(graph.count('crop=220:220:430:850'), 2)
        self.assertIn(f'color=c={cutout.BACKDROPS[0]}:s=220x220', graph)
        self.assertTrue(graph.endswith('hstack=shortest=1'))
        self.assertEqual(command[-1], 'cell.jpg')

    def test_the_hand_sheets_cover_every_moment_and_say_the_times_they_hold(self):
        """Scenario: thirty samples with both hands, every command succeeding. Rule: sixty cells make three sheets, each named with the first and the last time it shows, and the audit passes."""
        status, saved, text, _ = self.hand_audit(lambda command: None, self.hands_track(30))
        self.assertEqual((status, saved['unwritten']), (0, []))
        self.assertEqual([(Path(row['sheet']).name, row['from'], row['to']) for row in saved['hand_sheets']],
                         [('audit-hands-all-1.jpg', 0.0, 1.1), ('audit-hands-all-2.jpg', 1.2, 2.3),
                          ('audit-hands-all-3.jpg', 2.4, 2.9)])
        self.assertIn('audit-hands-all-3.jpg: the tracked hands from 2.4 s to 2.9 s', text)
        self.assertNotIn('no track was given', text)

    def hand_audit(self, fails, track, before=lambda folder: None):
        """Exit status, saved report, printed text and the files left, for an audit of `track` after `before(folder)`.

        The stand-in cut-out is two frames at one frame every hundred seconds, so every sample of a short track lies inside it.
        """
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'EDGE_WIDTH', 12), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            before(Path(folder))
            extra = []
            if track is not None:
                (Path(folder) / 'track.json').write_text(json.dumps(track))
                extra = ['--track', str(Path(folder) / 'track.json')]
            status = cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder, *extra],
                                 self.audit_runner(fails, rate='1/100'))
            saved = json.loads((Path(folder) / 'audit.json').read_text())
            left = sorted(path.name for path in Path(folder).iterdir() if path.name != 'track.json')
        return status, saved, out.getvalue(), left

    REGION_SHEETS = ['audit-feet.jpg', 'audit-hands.jpg', 'audit-head.jpg']

    def test_a_hand_cell_that_could_not_be_cut_leaves_no_hand_sheet(self):
        """Scenario: one cell of sixty fails, with exit 1 and with exit 0 and no file. Rule: the hand sheets are whole or absent, the audit is incomplete, and the other sheets are still written."""
        for exit_status in (1, 0):
            with self.subTest(exit_status):
                status, saved, text, left = self.hand_audit(
                    lambda command: exit_status if command[-1].endswith('cell-00030.jpg') else None, self.hands_track(30))
                self.assertEqual((status, saved['unwritten'], saved['hand_sheets']), (1, ['hand moments'], []))
                self.assertEqual(left, [*self.REGION_SHEETS, 'audit.json'])
                self.assertIn('the hand moments sheet could not be written', text)

    def test_a_hand_sheet_that_could_not_be_laid_out_leaves_none_of_them(self):
        """Scenario: the second of three sheets fails, after writing part of itself and without writing. Rule: no hand sheet stays, the first one included."""
        for writes in (True, False):
            written = self.audit_runner(lambda command: None, rate='1/100')

            def run(command, **keywords):
                if command[-1].endswith('audit-hands-all-2.jpg'):
                    if writes:
                        written(command, **keywords)
                    return subprocess.CompletedProcess(command, 1 if writes else 0, b'', b'')
                return written(command, **keywords)
            with self.subTest(writes=writes), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(cutout, 'EDGE_WIDTH', 12), contextlib.redirect_stdout(io.StringIO()):
                (Path(folder) / 'track.json').write_text(json.dumps(self.hands_track(30)))
                status = cutout.main(['audit', 'take.mp4', 'p.webm', '--out', folder,
                                      '--track', str(Path(folder) / 'track.json')], run)
                saved = json.loads((Path(folder) / 'audit.json').read_text())
                left = sorted(path.name for path in Path(folder).iterdir() if path.name != 'track.json')
                self.assertEqual((status, saved['unwritten'], saved['hand_sheets']), (1, ['hand moments'], []))
                self.assertEqual(left, [*self.REGION_SHEETS, 'audit.json'])

    def test_hand_sheets_of_an_earlier_audit_do_not_outlive_it(self):
        """Scenario: the folder holds five hand sheets of an earlier audit; this one has no track, then a track that makes one sheet. Rule: only the hand sheets this audit wrote are left to read."""
        def before(folder):
            for number in range(1, 6):
                (folder / f'audit-hands-all-{number}.jpg').write_bytes(b'old')
        _, saved, _, left = self.hand_audit(lambda command: None, None, before)
        self.assertEqual((saved['hand_sheets'], left), ([], [*self.REGION_SHEETS, 'audit.json']))
        _, saved, _, left = self.hand_audit(lambda command: None, self.hands_track(3), before)
        self.assertEqual(left, ['audit-feet.jpg', 'audit-hands-all-1.jpg', 'audit-hands.jpg', 'audit-head.jpg', 'audit.json'])

    def test_without_a_track_the_audit_says_the_hands_are_shown_at_a_few_moments_only(self):
        """Scenario: an audit with no track file. Rule: no hand sheet is owed, the audit can pass, and the report says what a track would add."""
        status, saved, text, _ = self.hand_audit(lambda command: None, None)
        self.assertEqual((status, saved['hand_sheets'], saved['unwritten'], saved['tracked']), (0, [], [], False))
        self.assertIn('no track was given', text)

    def test_a_track_that_never_holds_a_hand_owes_no_hand_sheet(self):
        """Scenario: a track with a head in every sample and no hand. Rule: nothing to show is not a sheet that failed, and the note about a missing track is not printed."""
        track = {'frames': [{'t': index / 10, 'joints': {'head_joint': [0.5, 0.2]}} for index in range(5)]}
        status, saved, text, left = self.hand_audit(lambda command: None, track)
        self.assertEqual((status, saved['hand_sheets'], saved['unwritten']), (0, [], []))
        self.assertEqual(left, [*self.REGION_SHEETS, 'audit.json'])
        self.assertNotIn('no track was given', text)

    def test_a_clean_cut_out_with_every_sheet_written_passes(self):
        """Scenario: the numbers pass and the sheets exist. Exit 0, each sheet named once."""
        status, saved, text = self.run_audit(lambda command: None)
        self.assertEqual((status, len(saved['sheets']), saved['unwritten']), (0, 3, []))
        self.assertEqual(text.count('look at '), 3)

    def test_a_sheet_that_was_not_written_is_not_named_and_fails_the_audit(self):
        """Scenario: stacking the hands sheet fails. Rule: only a file that exists is named, and a missing sheet is no pass."""
        for exit_status in (1, 0):
            with self.subTest(exit_status):
                status, saved, text = self.run_audit(
                    lambda command: exit_status if command[-1].endswith('audit-hands.jpg') else None)
                self.assertEqual(status, 1)
                self.assertEqual(saved['unwritten'], ['hands'])
                self.assertEqual(sorted(Path(sheet).name for sheet in saved['sheets']),
                                 ['audit-feet.jpg', 'audit-head.jpg'])
                self.assertNotIn('audit-hands.jpg', text)
                self.assertIn('the hands sheet could not be written', text)

    def test_an_audit_with_no_sheet_at_all_does_not_look_like_a_clean_one(self):
        """Scenario: every crop fails, so no region has a row. The numbers pass and the audit still exits 1."""
        status, saved, text = self.run_audit(lambda command: 1 if command[-1].endswith('.png') else None)
        self.assertEqual((status, saved['sheets']), (1, []))
        self.assertEqual(saved['unwritten'], ['head', 'hands', 'feet'])
        self.assertNotIn('look at ', text)

    def test_a_track_that_holds_no_joint_is_audited_on_the_fixed_thirds(self):
        """Scenario: a track of an object, or of a pose that was not found. Rule: no audit passes with nothing to look at."""
        for track in ({'frames': [{'t': 0.0, 'joints': {}}]}, {'frames': []}):
            with self.subTest(track):
                status, saved, text = self.run_audit(lambda command: None, track)
                self.assertEqual((status, saved['unwritten']), (0, []))
                self.assertEqual(sorted(Path(sheet).name for sheet in saved['sheets']),
                                 ['audit-feet.jpg', 'audit-hands.jpg', 'audit-head.jpg'])
                self.assertEqual(text.count('look at '), 3)
                self.assertEqual(cutout.boxes(track, [0.0, 0.5], 1080, 1920), cutout.boxes(None, [0.0, 0.5], 1080, 1920))

    def test_a_part_with_no_moment_to_show_is_reported_and_not_skipped(self):
        """Scenario: a part comes back with no crop at all. Rule: the audit says so and fails, whatever the numbers."""
        thirds = cutout.boxes(None, [0.0], 12, 10)
        with mock.patch.object(cutout, 'boxes', lambda *_: {**thirds, 'hands': []}):
            status, saved, text = self.run_audit(lambda command: None)
        self.assertEqual((status, saved['unwritten']), (1, ['hands']))
        self.assertIn('the hands sheet could not be written', text)

    def test_a_part_the_track_lost_is_looked_at_on_its_fixed_third(self):
        """Scenario: a track with a head and no hand or foot. Rule: a pose that lost a hand must not take its sheet with it."""
        track = {'frames': [{'t': 0.0, 'joints': {'head_joint': [0.5, 0.3]}}]}
        status, saved, _ = self.run_audit(lambda command: None, track)
        self.assertEqual((status, saved['unwritten']), (0, []))
        self.assertEqual(sorted(Path(sheet).name for sheet in saved['sheets']),
                         ['audit-feet.jpg', 'audit-hands.jpg', 'audit-head.jpg'])
        found, fixed = cutout.boxes(track, [0.0], 1080, 1920), cutout.boxes(None, [0.0], 1080, 1920)
        self.assertEqual((found['hands'], found['feet']), (fixed['hands'], fixed['feet']))
        self.assertNotEqual(found['head'], fixed['head'])

    def test_a_sampling_rate_that_is_not_above_zero_is_refused_before_anything_runs(self):
        """Scenario: track --fps -1, 0, nan, inf. A negative rate would step backwards through the footage forever."""
        ran = []

        def run(command, **_):
            ran.append(command)
            return subprocess.CompletedProcess(command, 0, '{"frames": []}', '')
        for rate in ('-1', '0', 'nan', 'inf'):
            with self.subTest(rate), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(cutout, 'vision_missing', lambda: None), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                out = str(Path(folder) / 'track.json')
                self.assertEqual(cutout.main(['track', 'take.mp4', '--out', out, f'--fps={rate}'], run), 2)
                self.assertIn('--fps', err.getvalue())
        self.assertEqual(ran, [])
        program = (SCRIPTS / 'video-track.swift').read_text()
        self.assertIn('guard rate.isFinite, rate > 0', program)

    def test_a_scene_size_that_cannot_be_read_is_refused_before_anything_runs(self):
        """Scenario: track --scene is not a size. The footage is not tracked for a form that cannot be printed."""
        ran = []

        def run(command, **_):
            ran.append(command)
            return subprocess.CompletedProcess(command, 0, '{"frames": []}', '')
        for scene in ('1080', '0x1920', 'widexhigh'):
            with self.subTest(scene), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(cutout, 'vision_missing', lambda: None), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                out = str(Path(folder) / 'track.json')
                self.assertEqual(cutout.main(['track', 'take.mp4', '--out', out, '--scene', scene], run), 2)
                self.assertIn('--scene', err.getvalue())
        self.assertEqual(ran, [])

    def test_a_joint_lost_for_a_frame_keeps_its_last_place(self):
        """Scenario: the hand is seen, lost, seen again. The scene form never sends it to a corner."""
        found = {'fps': 10, 'frames': [
            {'t': 0.0, 'joints': {'right_hand_joint': [0.5, 0.25, 0.9]}, 'face': [0.4, 0.1, 0.1, 0.05]},
            {'t': 0.1, 'joints': {}},
            {'t': 0.2, 'joints': {'right_hand_joint': [0.6, 0.5, 0.9]}}]}
        scene = cutout.for_scene(found, 1080, 1920)
        self.assertEqual(scene['j']['rh'], [[540, 480], [540, 480], [648, 960]])
        self.assertEqual(scene['j']['lh'], [[540, 960]] * 3)
        self.assertEqual(scene['face'], [[432, 192, 108, 96]] * 3)
        self.assertEqual(sorted(scene['j']), sorted(cutout.JOINTS))

    def test_tracking_writes_the_file_and_prints_the_scene_form(self):
        """The tracker's answer is kept whole in the file; the scene form is printed only when asked."""
        answer = json.dumps({'fps': 10, 'frames': [{'t': 0, 'joints': {'root': [0.5, 0.5, 1]}}, {'t': 0.1}]})
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(cutout, 'vision_missing', lambda: None):
            path = Path(folder) / 'track.json'
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cutout.main(['track', 'take.mp4', '--out', str(path), '--scene', '100x200'],
                                   lambda command, **_: subprocess.CompletedProcess(command, 0, answer, ''))
            self.assertEqual(code, 0)
            self.assertEqual(len(json.loads(path.read_text())['frames']), 2)
            lines = out.getvalue().splitlines()
            self.assertEqual(lines[0], '2 frame(s) sampled, a body in 1')
            self.assertEqual(json.loads(lines[1])['j']['root'], [[50, 100], [50, 100]])

    def test_a_system_without_the_person_tools_runs_nothing(self):
        """The refusal comes before any program starts, with exit 2."""
        calls = []
        err = io.StringIO()
        with mock.patch.object(cutout, 'vision_missing', lambda: 'not here'), contextlib.redirect_stderr(err):
            code = cutout.main(['person', 'take.mp4', '--out', 'p.webm'], lambda *a, **k: calls.append(a))
        self.assertEqual((code, calls, err.getvalue().strip()), (2, [], 'not here'))


class LedgerTests(unittest.TestCase):
    """No paid call is recorded without an approval, and none past what was approved."""

    def test_a_spend_without_an_approval_line_is_refused(self):
        """Spending against a line that does not exist exits 1 and writes nothing."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ledger.json'
            self.assertEqual(ledger.main(['spend', str(path), '--id', '1', '--actual', '10']), 1)
            self.assertFalse(path.exists())

    def test_an_approval_needs_the_users_words(self):
        """A blank answer is not an approval."""
        with self.assertRaises(ValueError):
            ledger.approve([], 'runway', 'mascot clip', 40, 'credits', '  ')

    def test_spending_past_the_approved_estimate_is_refused_and_asks_again(self):
        """Forty approved, thirty spent: a call of twenty is refused, a call of ten is recorded."""
        lines = []
        ident = ledger.approve(lines, 'runway', 'mascot clip', 40, 'credits', 'yes, go ahead')
        ledger.spend(lines, ident, 30, task='t1')
        with self.assertRaises(ValueError) as refusal:
            ledger.spend(lines, ident, 20)
        self.assertIn('ask again', str(refusal.exception))
        ledger.spend(lines, ident, 10, failed=True)
        row = ledger.status(lines)[0]
        self.assertEqual((row['spent'], row['left'], row['failed_calls']), (40, 0, 1))

    def test_a_negative_or_unreal_amount_never_gives_budget_back(self):
        """Scenario: forty approved. A spend of -100 or NaN is refused, so a call of 140 cannot follow it."""
        for bad in (-100.0, float('nan'), float('inf')):
            lines = []
            ident = ledger.approve(lines, 'runway', 'clip', 40, 'credits', 'yes')
            with self.assertRaises(ValueError, msg=str(bad)):
                ledger.spend(lines, ident, bad)
            with self.assertRaises(ValueError, msg=str(bad)):
                ledger.spend(lines, ident, 140)
            self.assertEqual(ledger.status(lines)[0]['spent'], 0, str(bad))

    def test_an_estimate_that_is_not_a_real_number_is_not_an_approval(self):
        """An approval for NaN or infinity would cap nothing: every later comparison against it is false."""
        for bad in (float('nan'), float('inf')):
            with self.assertRaises(ValueError, msg=str(bad)):
                ledger.approve([], 'runway', 'clip', bad, 'credits', 'yes')

    def test_a_call_that_cost_nothing_is_still_recorded(self):
        """A failed call the provider did not bill is a spend of zero, and it stays in the ledger."""
        lines = []
        ident = ledger.approve(lines, 'runway', 'clip', 40, 'credits', 'yes')
        ledger.spend(lines, ident, 0, failed=True)
        row = ledger.status(lines)[0]
        self.assertEqual((row['spent'], row['failed_calls']), (0, 1))

    def test_an_approval_file_missing_a_field_is_refused(self):
        """An approval with no estimate exits 1 and leaves no ledger behind."""
        with tempfile.TemporaryDirectory() as folder:
            request = Path(folder) / 'approval.json'
            request.write_text(json.dumps({'tool': 'runway', 'purpose': 'voice', 'unit': 'credits', 'answer': 'ok'}))
            path = Path(folder) / 'ledger.json'
            self.assertEqual(ledger.main(['approve', str(path), '--request', str(request)]), 1)
            self.assertFalse(path.exists())

    def test_the_ledger_file_round_trips(self):
        """An approval written by one run is the line a later run spends against."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'video/ledger.json'
            request = Path(folder) / 'approval.json'
            request.write_text(json.dumps({'tool': 'runway', 'purpose': 'voice', 'estimate': 5,
                                           'unit': 'credits', 'answer': 'ok, "go" $(ahead)'}))
            self.assertEqual(ledger.main(['approve', str(path), '--request', str(request)]), 0)
            self.assertEqual(ledger.load(path)[0]['answer'], 'ok, "go" $(ahead)')
            self.assertEqual(ledger.main(['spend', str(path), '--id', '1', '--actual', '4']), 0)
            self.assertEqual(ledger.status(ledger.load(path))[0]['left'], 1)


class ShotTests(unittest.TestCase):
    """A reference video is split at its cuts, and what changes inside a shot is listed apart."""

    def test_cuts_become_shots_that_cover_the_whole_film(self):
        """Two cuts in a six-second film make three shots with no gap and no overlap."""
        found = shots.shots([2.0, 4.5], 6.0, 0.25)
        self.assertEqual([(shot['start'], shot['end']) for shot in found], [(0.0, 2.0), (2.0, 4.5), (4.5, 6.0)])

    def test_a_cut_that_would_leave_a_sliver_is_dropped(self):
        """A flash frame scores as two cuts a few frames apart; the second is not a shot of its own."""
        found = shots.shots([2.0, 2.1, 5.95], 6.0, 0.25)
        self.assertEqual([shot['start'] for shot in found], [0.0, 2.0])

    def test_pacing_reports_the_first_shot_and_the_cut_rate(self):
        """The opening shot's length and the cuts per minute are what a new film's rhythm is set from."""
        report = shots.pacing(shots.shots([1.0, 2.0, 3.0], 4.0, 0.25))
        self.assertEqual((report['shots'], report['first_shot'], report['cuts_per_minute']), (4, 1.0, 45.0))

    def test_a_change_is_below_the_cut_threshold_and_away_from_a_cut(self):
        """A card entering is listed; the frames of a cut and a second frame of the same move are not."""
        scores = [(1.0, 0.12), (1.1, 0.10), (2.0, 0.60), (2.05, 0.15), (3.5, 0.09)]
        self.assertEqual(shots.changes(scores, 0.30, [2.0], 0.4), [1.0, 3.5])

    def test_scores_are_read_with_their_times(self):
        """The metadata filter prints the time on one line and the score on the next."""
        text = ('frame:0    pts:100    pts_time:1.5\nlavfi.scene_score=0.412000\n'
                'frame:1 pts:200 pts_time:3\nlavfi.scene_score=0.09\n')
        self.assertEqual(shots.parse_scores(text), [(1.5, 0.412), (3.0, 0.09)])

    def test_a_shot_sheet_that_was_not_written_fails_the_report(self):
        """Scenario: the sheet is asked for and is not written, with exit 1 or with exit 0 and no file. The shots are still saved."""
        for exit_status in (1, 0, None):
            def run(command, **_):
                if command[-1].endswith('.jpg') and exit_status is None:
                    Path(command[-1]).write_bytes(b'picture')
                return subprocess.CompletedProcess(command, exit_status or 0, '', '')
            with self.subTest(exit_status), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(shots, 'probe', lambda video, runner: (3.0, 10.0)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                out, sheet = Path(folder) / 'shots.json', Path(folder) / 'sheet.jpg'
                status = shots.main(['c.mp4', '--out', str(out), '--sheet', str(sheet)], run)
                self.assertEqual(status, 0 if exit_status is None else 1)
                self.assertEqual('sheet.jpg' in err.getvalue(), exit_status is not None)
                self.assertTrue(out.is_file())

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_a_clip_of_three_plain_frames_has_two_cuts(self):
        """Black, then white, then black, one second each: the cuts are found at one and two seconds."""
        with tempfile.TemporaryDirectory() as folder:
            clip, out, sheet = (Path(folder) / name for name in ('c.mp4', 'shots.json', 'sheet.jpg'))
            parts = ''.join(f'color=c={colour}:s=160x284:r=10:d=1[v{i}];'
                            for i, colour in enumerate(('black', 'white', 'black')))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-filter_complex',
                            parts + '[v0][v1][v2]concat=n=3:v=1[out]', '-map', '[out]', '-pix_fmt', 'yuv420p',
                            str(clip)], check=True)
            self.assertEqual(shots.main([str(clip), '--out', str(out), '--sheet', str(sheet)]), 0)
            report = json.loads(out.read_text())
            self.assertTrue(sheet.is_file())
        self.assertEqual([shot['start'] for shot in report['shots']], [0.0, 1.0, 2.0])

    def test_colours_are_grouped_and_reported_by_share(self):
        """Scenario: three near-red pixels and one blue. Rule: close pixels are one colour reported as their mean, and the shares add up to the whole."""
        raw = bytes([250, 10, 10, 252, 12, 8, 248, 8, 12, 0, 0, 255])
        self.assertEqual(shots.colours(raw, 5), [{'hex': '#fa0a0a', 'share': 0.75}, {'hex': '#0000ff', 'share': 0.25}])

    def test_only_as_many_colours_as_asked_are_reported(self):
        """Scenario: two colours read, one asked for. Rule: the list is cut at the count and keeps the shares of the whole sample."""
        raw = bytes([250, 10, 10, 252, 12, 8, 0, 0, 255])
        self.assertEqual(shots.colours(raw, 1), [{'hex': '#fb0b09', 'share': 0.667}])

    def test_a_cut_off_pixel_and_an_empty_read_are_not_colours(self):
        """Scenario: output that ends inside a pixel, and no output. Rule: only whole pixels count, and nothing read is an empty list, not an error."""
        self.assertEqual(shots.colours(bytes([0, 0, 0, 9]), 3), [{'hex': '#000000', 'share': 1.0}])
        self.assertEqual(shots.colours(b'', 3), [])
        self.assertEqual(shots.colours(None, 3), [])

    def colour_run(self, arguments, read):
        """Run the reporter with a stand-in ffmpeg whose colour read is `read(command)`; returns status, report, commands, stderr."""
        commands = []

        def run(command, **_):
            commands.append(command)
            if 'rawvideo' in command:
                return read(command)
            return subprocess.CompletedProcess(command, 0, '', '')
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(shots, 'probe', lambda video, runner: (3.0, 10.0)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            out = Path(folder) / 'shots.json'
            status = shots.main(['c.mp4', '--out', str(out), *arguments], run)
            return status, json.loads(out.read_text()), commands, err.getvalue()

    def test_colours_are_read_only_when_asked_for(self):
        """Scenario: the report without `--colours`. Rule: no frame is decoded for colour and the report has no colours key."""
        status, report, commands, _ = self.colour_run([], lambda command: self.fail('colours were read'))
        self.assertEqual(status, 0)
        self.assertNotIn('colours', report)
        self.assertFalse([command for command in commands if 'rawvideo' in command])

    def test_colours_that_were_read_are_in_the_report(self):
        """Scenario: `--colours 2` and a read of two black pixels. Rule: the report carries the colours and the command passes."""
        status, report, _, _ = self.colour_run(
            ['--colours', '2'], lambda command: subprocess.CompletedProcess(command, 0, bytes(6), b''))
        self.assertEqual(status, 0)
        self.assertEqual(report['colours'], [{'hex': '#000000', 'share': 1.0}])

    def test_colours_asked_for_and_not_read_fail_the_report(self):
        """Scenario: the colour read exits 1, or exits 0 with no pixel. Rule: the command fails and says so, and the shots are still saved with an empty colour list."""
        for exit_status, printed in ((1, bytes(6)), (0, b''), (0, None)):
            with self.subTest(exit_status=exit_status, printed=printed):
                status, report, _, err = self.colour_run(
                    ['--colours', '2'], lambda command: subprocess.CompletedProcess(command, exit_status, printed, b''))
                self.assertEqual(status, 1)
                self.assertEqual(report['colours'], [])
                self.assertTrue(report['shots'])
                self.assertIn('colours could not be read', err)

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_the_colours_of_a_black_white_black_clip_are_two_thirds_black(self):
        """Scenario: three one-second shots, black, white, black, read by the real ffmpeg. Rule: the colour graph parses and the shares follow the shots."""
        with tempfile.TemporaryDirectory() as folder:
            clip, out = Path(folder) / 'c.mp4', Path(folder) / 'shots.json'
            parts = ''.join(f'color=c={colour}:s=160x284:r=10:d=1[v{i}];'
                            for i, colour in enumerate(('black', 'white', 'black')))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-filter_complex',
                            parts + '[v0][v1][v2]concat=n=3:v=1[out]', '-map', '[out]', '-pix_fmt', 'yuv420p',
                            str(clip)], check=True)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(shots.main([str(clip), '--out', str(out), '--colours', '2']), 0)
            found = json.loads(out.read_text())['colours']
        self.assertEqual([colour['share'] for colour in found], [0.667, 0.333])
        self.assertLess(int(found[0]['hex'][1:3], 16), 0x20)
        self.assertGreater(int(found[1]['hex'][1:3], 16), 0xe0)


def trend_video(link, likes, account='a', **more):
    """One row of a research sample, as the agent records it from a page."""
    return {'link': link, 'account': account, 'platform': 'tiktok', 'likes': likes, **more}


class TrendRankingTests(unittest.TestCase):
    """The shortlist of a research run is decided by the numbers the pages showed, with its reasons."""

    def test_counts_are_read_as_the_page_prints_them(self):
        """A page shows 32.6K, 15,8 mil or 9,188 by its language; a hidden count is no number, never a zero."""
        shown = ['32.6K', '2.7m', '9,188', '9.188', 140, '290 mil', '15,8 mil', '1,2 mi', None, '', 'hidden']
        self.assertEqual([trends.count(value) for value in shown],
                         [32600, 2700000, 9188, 9188, 140, 290000, 15800, 1200000, None, None, None])

    def test_the_video_far_above_the_sample_ranks_first_and_says_why(self):
        """Ten times the median likes is the reason given, in numbers, for the first place."""
        sample = {'read_on': '2026-12-09', 'videos': [trend_video(f'v{n}', 1000, f'acc{n}') for n in range(5)]
                  + [trend_video('big', '10K', 'star')]}
        report = trends.rank(sample, top=2, floor=3, per_account=2)
        first = report['ranking'][0]
        self.assertEqual((first['link'], first['shortlisted']), ('big', True))
        self.assertIn('likes 10.0x the sample median', first['reasons'])

    def test_a_small_account_that_outperforms_its_size_is_noticed(self):
        """Likes per follower lifts a video a raw count would bury."""
        sample = {'read_on': '2026-12-09', 'videos': [
            trend_video('giant', 5000, 'giant', followers='2M'), trend_video('mid', 4000, 'mid', followers='400K'),
            trend_video('small', 3800, 'small', followers=1500), trend_video('other', 3500, 'other', followers='90K')]}
        ranked = {row['link']: row for row in trends.rank(sample, 4, 2, 2)['ranking']}
        self.assertGreater(ranked['small']['score'], ranked['mid']['score'])
        self.assertTrue(any('per follower' in reason for reason in ranked['small']['reasons']))

    def test_one_account_cannot_fill_the_shortlist(self):
        """A pattern is what several creators share; three videos of one creator are one opinion."""
        videos = [trend_video(f's{n}', 9000 - n, 'star') for n in range(3)] + [trend_video('x', 100, 'x')]
        report = trends.rank({'read_on': '2026-12-09', 'videos': videos}, top=3, floor=1, per_account=2)
        picked = [row['link'] for row in report['ranking'] if row['shortlisted']]
        self.assertEqual(picked, ['s0', 's1', 'x'])

    def test_off_subject_and_uncounted_videos_are_scanned_but_not_ranked(self):
        """The report says how many were seen, how many were on the subject and how many had a number."""
        videos = [trend_video('a', 500), trend_video('b', None), trend_video('c', 900, on_subject=False)]
        report = trends.rank({'read_on': '2026-12-09', 'videos': videos}, 5, 30, 2)
        sample = report['sample']
        self.assertEqual((sample['scanned'], sample['on_subject'], sample['measured']), (3, 2, 1))
        self.assertEqual([row['link'] for row in report['ranking']], ['a'])

    def test_a_sample_under_the_floor_is_called_thin_and_fails(self):
        """Six videos are examples, not a sample: the verdict says so and the command exits non-zero."""
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder) / 'sample.json', Path(folder) / 'ranked.json'
            source.write_text(json.dumps({'read_on': '2026-12-09',
                                          'videos': [trend_video(f'v{n}', 100 + n, f'a{n}') for n in range(6)]}))
            with contextlib.redirect_stdout(io.StringIO()):
                thin = trends.main(['rank', str(source), '--out', str(out)])
                enough = trends.main(['rank', str(source), '--out', str(out), '--floor', '5'])
            verdict = json.loads(out.read_text())['sample']['verdict']
        self.assertEqual((thin, enough, verdict), (1, 0, 'enough'))

    def test_opened_videos_are_ranked_apart_from_cards_only_seen(self):
        """A card count alone cannot be weighed against a page with its date: once pages are opened, they rank."""
        videos = [trend_video('seen', '9M'), trend_video('old', '5M', 'o', posted='2023-07-07'),
                  trend_video('new', '1M', 'n', posted='2026-11-29')]
        cards = trends.rank({'read_on': '2026-12-09', 'videos': videos[:1]}, 5, 1, 2)
        pages = trends.rank({'read_on': '2026-12-09', 'videos': videos}, 5, 1, 2)
        self.assertEqual((cards['ranked_on'], pages['ranked_on'], pages['sample']['measured']), ('cards', 'pages', 2))
        self.assertEqual(sorted(row['link'] for row in pages['ranking']), ['new', 'old'])

    def test_candidates_to_open_are_the_highest_cards_a_few_an_account(self):
        """What gets opened next is decided by the card counts, skipping what is opened or off the subject."""
        videos = [trend_video('a1', '9K', 'a'), trend_video('a2', '8K', 'a'), trend_video('a3', '7K', 'a'),
                  trend_video('b1', 500, 'b'), trend_video('done', '1M', 'c', posted='2026-12-01'),
                  trend_video('off', '2M', 'd', on_subject=False)]
        self.assertEqual(trends.candidates({'videos': videos}, 3, 2), ['a1', 'a2', 'b1'])

    def test_likes_per_play_counts_when_plays_are_the_measure(self):
        """Two reels with the same plays are told apart by how many of the viewers liked them."""
        found = trends.signals(trend_video('a', '50K', plays='1M'), 'plays', 500000, trends.datetime.date(2026, 12, 9))
        self.assertEqual((found['lift'], found['likes_rate']), (2.0, 0.05))
        self.assertNotIn('likes_rate', trends.signals(trend_video('a', '50K'), 'likes', 1, trends.datetime.date(2026, 12, 9)))

    def test_plays_are_the_measure_only_when_every_video_shows_them(self):
        """Mixing plays of one video with likes of another would compare two different things."""
        both = [trend_video('a', 10, plays=900), trend_video('b', 20, plays='1.2K')]
        mixed = both + [trend_video('c', 30)]
        self.assertEqual((trends.base_name(both), trends.base_name(mixed)), ('plays', 'likes'))

    def test_daily_reach_counts_from_the_day_it_was_posted(self):
        """A video posted ten days before it was read with a thousand likes earns a hundred a day."""
        found = trends.signals(trend_video('a', 1000, posted='2026-11-29', shares=50, saves=None),
                               'likes', 500, trends.datetime.date(2026, 12, 9))
        self.assertEqual((found['per_day'], found['lift'], found['shares_rate']), (100.0, 2.0, 0.05))
        self.assertNotIn('saves_rate', found)


    def test_a_date_is_read_the_way_each_page_prints_it(self):
        """TikTok prints 4-28 or 2024-7-18, Instagram January 28 or July 18, 2024, in English or Portuguese."""
        read_on = trends.datetime.date(2026, 12, 9)
        shown = ['2026-04-28', '4-28', '2024-7-18', 'January 28', 'July 18, 2024', '28 de janeiro',
                 '18 de julho de 2024']
        self.assertEqual([trends.posted_on(text, read_on).isoformat() for text in shown],
                         ['2026-04-28', '2026-04-28', '2024-07-18', '2026-01-28', '2024-07-18', '2026-01-28',
                          '2024-07-18'])

    def test_a_printed_date_counts_the_days_like_an_iso_one(self):
        """Scenario: read on 9 December; a video the page dates "11-29" earned its thousand likes in ten days."""
        found = trends.signals(trend_video('a', 1000, posted='11-29'), 'likes', 500,
                               trends.datetime.date(2026, 12, 9))
        self.assertEqual(found['per_day'], 100.0)

    def test_a_date_that_cannot_be_read_stops_the_ranking_and_names_the_video(self):
        """A traceback after the whole sample was read told nobody which entry to fix; exit 2 with the link does."""
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / 'sample.json'
            ranked = Path(folder) / 'ranked.json'
            sample.write_text(json.dumps({'subject': 'x', 'read_on': '2026-12-09', 'videos': [
                {'link': 'https://www.tiktok.com/@a/video/1', 'account': 'a', 'platform': 'tiktok',
                 'posted': 'yesterday', 'likes': '32.6K', 'followers': '1K'}]}))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = trends.main(['rank', str(sample), '--out', str(ranked)])
            self.assertEqual(code, 2)
            self.assertIn('https://www.tiktok.com/@a/video/1', err.getvalue())
            self.assertFalse(ranked.exists())


class BrowserReaderTests(unittest.TestCase):
    """The reader of the user's own browser opens platform pages only and runs fixed, read-only moves."""

    def test_only_readable_pages_of_the_listed_platforms_open(self):
        """A sign-in, message or settings path, another site, or a look-alike host is refused."""
        yes = ['https://www.instagram.com/explore/tags/corrida/', 'https://www.tiktok.com/@a/video/1',
               'https://www.youtube.com/shorts/abc', 'https://instagram.com/a/reels/']
        no = ['https://www.instagram.com/accounts/login/', 'https://www.instagram.com/direct/inbox/',
              'https://www.tiktok.com/login', 'https://www.tiktok.com/setting', 'http://www.tiktok.com/tag/a',
              'https://evil.example/instagram.com/reel/x', 'https://notinstagram.com/reel/x', 'file:///etc/hosts']
        self.assertEqual(([browser.allowed(url) for url in yes], [browser.allowed(url) for url in no]),
                         ([True] * len(yes), [False] * len(no)))

    def test_the_moves_never_touch_a_secret_or_the_network(self):
        """What runs in the page is three fixed snippets: none reads a cookie, storage or a field, none sends."""
        banned = ('cookie', 'storage', 'fetch', 'xmlhttp', 'password', '.value', '.click', 'submit', 'eval')
        text = ' '.join(browser.SNIPPETS.values()).lower()
        self.assertEqual((sorted(browser.SNIPPETS), [word for word in banned if word in text]),
                         (['links', 'read', 'scroll'], []))

    def test_a_browser_outside_the_list_is_refused(self):
        """The application name is written into the AppleScript, so it comes from the fixed list only."""
        self.assertIn('tell application "Brave Browser"', browser.script('open', 'Brave Browser'))
        with self.assertRaises(ValueError):
            browser.script('open', 'Finder" to delete every item --')

    def test_a_sign_in_wall_and_a_challenge_are_told_apart(self):
        """A sign-in page is for the user to pass; a challenge or a rate limit ends the reading."""
        states = [browser.condition('https://www.instagram.com/accounts/login/?next=x'),
                  browser.condition('https://www.instagram.com/challenge/123/'),
                  browser.condition('https://www.tiktok.com/tag/a', 'Please try again later'),
                  browser.condition('https://www.tiktok.com/tag/a', 'Ten running drills')]
        self.assertEqual(states, ['signed_out', 'challenge', 'challenge', 'open'])

    def test_video_links_are_listed_once_without_their_tracking(self):
        """The same reel linked twice with different query strings is one video; a link off the platform is dropped."""
        raw = json.dumps([['https://www.instagram.com/a/reel/X1/?igsh=abc', '290K'],
                          ['https://www.instagram.com/a/reel/X1/', ''], ['https://evil.example/video/1', 'x'],
                          ['https://www.tiktok.com/@b/video/9?lang=en', 'Hook  line\nhere']])
        self.assertEqual(browser.video_links(raw), [
            {'link': 'https://www.instagram.com/a/reel/X1/', 'card': '290K'},
            {'link': 'https://www.tiktok.com/@b/video/9', 'card': 'Hook line here'}])

    def test_reading_reports_the_switch_the_user_must_turn_on(self):
        """With JavaScript from Apple Events off, the answer names that state instead of failing blind."""
        def runner(command, **_):
            if 'execute t javascript' in command[2]:
                return subprocess.CompletedProcess(command, 1, '', 'Executing JavaScript through AppleScript is '
                                                   'turned off. Allow JavaScript from Apple Events.')
            return subprocess.CompletedProcess(command, 0, 'https://www.tiktok.com/tag/a\nA\nfalse\n', '')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = browser.main(['read', '--browser', 'Brave Browser', '--tab', '7'], runner, lambda: 'Darwin')
        self.assertEqual((code, json.loads(out.getvalue())['state']), (1, 'javascript_off'))

    def test_a_page_behind_a_sign_in_is_reported_and_not_read(self):
        """On a sign-in wall nothing is run in the page: the state goes back for the user to act on."""
        calls = []

        def runner(command, **_):
            calls.append(command[2])
            return subprocess.CompletedProcess(command, 0,
                                               'https://www.instagram.com/accounts/login/\nLogin\nfalse\n', '')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = browser.main(['links', '--browser', 'Brave Browser', '--tab', '7'], runner, lambda: 'Darwin')
        self.assertEqual((code, json.loads(out.getvalue())['state'], len(calls)), (0, 'signed_out', 1))

    def test_a_tab_that_left_the_listed_platforms_is_not_read(self):
        """Scenario: the tab now shows another site, or a message area of a platform. No script runs in it."""
        for url in ('https://example.com/reel/1', 'https://www.instagram.com/direct/inbox/'):
            for move in ('read', 'links', 'scroll'):
                calls = []

                def runner(command, **_):
                    calls.append(command[2])
                    return subprocess.CompletedProcess(command, 0, url + '\nA page\nfalse\n', '')
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = browser.main([move, '--browser', 'Brave Browser', '--tab', '7'], runner, lambda: 'Darwin')
                answer = json.loads(out.getvalue())
                self.assertEqual((code, answer['state'], len(calls)), (0, 'elsewhere', 1), (url, move))
                self.assertNotIn('text', answer)

    def test_another_system_is_told_the_reader_is_macos_only(self):
        """AppleScript does not exist elsewhere; the caller falls back to the session's own browser tools."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = browser.main(['list'], subprocess.run, lambda: 'Linux')
        self.assertEqual((code, json.loads(out.getvalue())['state']), (1, 'unsupported'))


def beat(kind, said='', shown=''):
    """One beat of a script file."""
    return {'kind': kind, 'spoken': said, 'on_screen': shown}


def ugc_script(**changes):
    """A UGC script that holds: its beats in order, its figure sourced, 22 seconds at 2.5 words a second."""
    base = {'format': 'ugc', 'rate': 2.5, 'length': 22, 'beats': [
        beat('hook', 'I stopped guessing my pace.', 'I stopped guessing my pace'),
        beat('problem', 'Every long run I went out too fast and paid for it near the end.'),
        beat('solution', 'Now the app tells me the pace for today before I leave the door.'),
        beat('proof', 'Four weeks in, my long run is 38 seconds a kilometre steadier.'),
        beat('call', 'It is free to try. Link below.', 'Free to try')],
        'claims': [{'says': '38 seconds a kilometre steadier', 'source': 'the run log, weeks one and four'}]}
    return {**base, **changes}


class ScriptCheckTests(unittest.TestCase):
    """A script is refused when a beat it needs is missing or misplaced, or a claim has nothing behind it."""

    def run_main(self, content):
        """Run the command on a file holding `content` (None for a file that does not exist); returns status, stdout, stderr."""
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            path = Path(folder) / 'script.json'
            if content is not None:
                path.write_text(content)
            status = screenplay.main(['check', str(path)])
            return status, out.getvalue(), err.getvalue()

    def test_a_script_in_order_with_its_figure_sourced_holds(self):
        """Scenario: a UGC script with every required beat in order and one sourced figure. Rule: it holds, with no failure and no warning."""
        found = screenplay.check(ugc_script())
        self.assertEqual((found['ok'], found['failures'], found['warnings']), (True, [], []))

    def test_every_required_beat_is_missed_when_it_is_gone(self):
        """Scenario: each format with each of its required beats removed in turn. Rule: the missing beat is named and the script fails."""
        order = ('hook', 'problem', 'mechanism', 'solution', 'proof', 'offer', 'call')
        for form, required in screenplay.REQUIRED.items():
            for gone in required:
                with self.subTest(form=form, gone=gone):
                    beats = [beat(kind, 'Words.') for kind in order if kind not in gone]
                    found = screenplay.check({'format': form, 'rate': 2.5, 'beats': beats, 'claims': []})
                    self.assertFalse(found['ok'])
                    self.assertTrue([failure for failure in found['failures']
                                     if f'no {screenplay.either(gone)} beat' in failure])

    def test_a_required_beat_before_the_one_it_follows_fails(self):
        """Scenario: a UGC script whose only call comes before the solution. Rule: the order is part of the format."""
        script = ugc_script()
        script['beats'].insert(1, script['beats'].pop())
        found = screenplay.check(script)
        self.assertIn('the call beat comes too early: in a ugc script it follows solution, demo or value', found['failures'])

    def test_a_call_said_early_and_again_at_the_end_holds(self):
        """Scenario: a sales letter that asks once in the middle and again at the end. Rule: a beat may be repeated; what counts is that one stands where the order needs it."""
        kinds = ('hook', 'problem', 'call', 'mechanism', 'proof', 'offer', 'objection', 'call')
        found = screenplay.check({'format': 'vsl', 'rate': 2.5, 'beats': [beat(kind, 'Words.') for kind in kinds]})
        self.assertEqual(found['failures'], [])

    def test_the_first_beat_is_the_hook(self):
        """Scenario: a script that opens on the problem and has its hook second. Rule: nothing comes before the hook."""
        script = ugc_script()
        script['beats'][0], script['beats'][1] = script['beats'][1], script['beats'][0]
        self.assertIn('the first beat is not the hook', screenplay.check(script)['failures'])

    def test_a_kind_the_check_does_not_know_fails(self):
        """Scenario: a beat named with a word outside the list. Rule: a misspelt beat is not silently skipped by the order check."""
        script = ugc_script()
        script['beats'][3]['kind'] = 'prof'
        self.assertIn('beat 4: "prof" is not a kind of beat', screenplay.check(script)['failures'])

    def test_a_figure_said_or_shown_needs_a_claim_with_a_source(self):
        """Scenario: a figure with no claim, with a claim that has no source, and with a claim for another figure; said and shown. Rule: every figure of the script is backed by a sourced claim that states it."""
        cases = {
            'no claim': [],
            'no source': [{'says': '38 seconds a kilometre steadier', 'source': ' '}],
            'another figure': [{'says': '380 seconds', 'source': 'the run log'}],
        }
        for name, claims in cases.items():
            with self.subTest(name):
                found = screenplay.check(ugc_script(claims=claims))
                self.assertIn('beat 4: the figure 38 has no claim with a source', found['failures'])
        shown = ugc_script()
        shown['beats'][4]['on_screen'] = 'Free for 7 days'
        self.assertIn('beat 5: the figure 7 has no claim with a source', screenplay.check(shown)['failures'])

    def test_a_claim_without_a_source_fails_on_its_own(self):
        """Scenario: a claim with words and no figure, and no source. Rule: the claims list holds nothing unsourced, whether or not the check can match it to a beat."""
        script = ugc_script()
        script['claims'].append({'says': 'the steadiest pace coach', 'source': ''})
        self.assertIn('the claim "the steadiest pace coach" has no source', screenplay.check(script)['failures'])

    def test_a_testimonial_needs_permission(self):
        """Scenario: a sourced testimonial with no permission, then with one. Rule: a person's words are used only with that person's agreement on file."""
        script = ugc_script()
        script['claims'].append({'says': 'It changed my long runs', 'source': 'an e-mail from the customer', 'kind': 'testimonial'})
        self.assertIn('the testimonial "It changed my long runs" has no permission on file',
                      screenplay.check(script)['failures'])
        script['claims'][-1]['permission'] = 'the customer, by e-mail, 2026-12-01'
        self.assertEqual(screenplay.check(script)['failures'], [])

    def test_a_spoken_guarantee_needs_its_written_terms(self):
        """Scenario: a guarantee beat with no guarantee claim, with one that has no source, then with a sourced one. Rule: a guarantee is said only from its written terms."""
        script = ugc_script()
        script['beats'].insert(4, beat('guarantee', 'Money back if it does not help.'))
        failure = 'a guarantee is spoken and no guarantee claim names the written terms'
        self.assertIn(failure, screenplay.check(script)['failures'])
        script['claims'].append({'says': 'money back', 'source': '', 'kind': 'guarantee'})
        self.assertIn(failure, screenplay.check(script)['failures'])
        script['claims'][-1]['source'] = 'the refund policy page, read 2026-12-09'
        self.assertEqual(screenplay.check(script)['failures'], [])

    def test_a_beat_runs_for_its_words_at_the_voice_rate(self):
        """Scenario: beats of five and fifteen words at 2.5 words a second. Rule: the seconds are the words over the rate and the shares are of the spoken whole."""
        found = screenplay.check({'format': 'reel', 'rate': 2.5, 'beats': [
            beat('hook', 'one two three four five'), beat('call', ' '.join(['word'] * 15))]})
        self.assertEqual([(row['words'], row['seconds'], row['share']) for row in found['beats']],
                         [(5, 2.0, 0.25), (15, 6.0, 0.75)])
        self.assertEqual(found['seconds'], 8.0)

    def test_what_a_person_should_look_at_again_is_flagged_and_does_not_fail(self):
        """Scenario: a hook of ten words shown in full, in a script far shorter than its length. Rule: the hook's time, its words on screen and the length are warnings; the script still holds."""
        long_hook = 'This is the one thing nobody tells you about pace.'
        script = ugc_script(length=60)
        script['beats'][0] = beat('hook', long_hook, long_hook)
        found = screenplay.check(script)
        self.assertTrue(found['ok'])
        self.assertEqual(len(found['warnings']), 3)
        self.assertIn('the hook takes 4.0 s to say; over 3 s for a ugc', found['warnings'])
        self.assertIn('the hook shows 10 words; over 6 is not read at a glance', found['warnings'])

    def test_a_format_or_a_rate_that_cannot_be_used_fails_before_anything_is_timed(self):
        """Scenario: an unknown format, a rate that is missing, zero, true or text, and no beats. Rule: each is one named failure and nothing is divided by it."""
        cases = [({'format': 'ad'}, 'format must be'), ({'rate': None}, 'rate must be'), ({'rate': 0}, 'rate must be'),
                 ({'rate': True}, 'rate must be'), ({'rate': '2.5'}, 'rate must be'), ({'beats': []}, 'no beats')]
        for change, said in cases:
            with self.subTest(change):
                found = screenplay.check(ugc_script(**change))
                self.assertFalse(found['ok'])
                self.assertEqual(len(found['failures']), 1)
                self.assertIn(said, found['failures'][0])

    def test_a_format_that_is_not_text_fails_as_an_unknown_one(self):
        """Scenario: a format that is a list, an object, a number and nothing, in the check and in the command. Rule: a format of the wrong type is refused by name like an unknown one, never a crash."""
        for form in (['ugc'], {'ugc': 1}, 7, None):
            script = {'format': form, 'rate': 2.5, 'beats': [beat('hook', 'Start here.')]}
            with self.subTest(form=form):
                self.assertEqual(screenplay.check(script)['failures'], ['format must be one of reel, ugc, vsl'])
                status, out, _ = self.run_main(json.dumps(script))
                self.assertEqual(status, 1)
                self.assertIn('format must be one of reel, ugc, vsl', out)

    def test_fields_of_another_type_fail_as_empty_ones(self):
        """Scenario: a kind that is a list, spoken words that are a number, a claim whose words and source are not text. Rule: a field of the wrong type reads as empty and is reported, never a crash."""
        script = {'format': 'reel', 'rate': 2.5, 'beats': [{'kind': ['hook'], 'spoken': 7}, beat('call', 'Save this.')],
                  'claims': [{'says': 5, 'source': None, 'kind': 'testimonial'}]}
        found = screenplay.check(script)
        self.assertIn('beat 1: "" is not a kind of beat', found['failures'])
        self.assertIn('the claim "" has no source', found['failures'])
        self.assertEqual(found['beats'][0]['words'], 0)

    def test_the_command_exits_0_when_the_script_holds_and_1_when_it_does_not(self):
        """Scenario: the command on a script that holds and on one with an unsourced figure. Rule: exit 1 is what stops the brief, and the failure is printed."""
        status, out, _ = self.run_main(json.dumps(ugc_script()))
        self.assertEqual(status, 0)
        self.assertIn('the script holds', out)
        status, out, _ = self.run_main(json.dumps(ugc_script(claims=[])))
        self.assertEqual(status, 1)
        self.assertIn('FAIL  beat 4: the figure 38 has no claim with a source', out)

    def test_a_file_that_is_not_a_script_exits_2(self):
        """Scenario: no file, text that is not JSON, a number, a list, beats that are not a list, a beat that is not an object, claims that are not a list. Rule: exit 2 with one line, apart from a script that fails a rule."""
        cases = [None, 'not json', '5', '[]', '{"beats": 5}', '{"beats": ["hook"]}', '{"beats": [], "claims": {}}']
        for content in cases:
            with self.subTest(content):
                status, out, err = self.run_main(content)
                self.assertEqual(status, 2)
                self.assertEqual(out, '')
                self.assertEqual(len(err.strip().splitlines()), 1)


class ScriptModelTests(unittest.TestCase):
    """The film models a script is written from name only beats the check knows and effects the catalogue holds."""

    PAGES = ROOT / 'plugins/bymax-video/skills/script/references'

    def test_the_sales_letter_lists_every_beat_its_check_requires(self):
        """Scenario: the beats table of the sales letter model. Rule: each beat it names is a kind of the check, and each beat the check requires of a sales letter is in the table."""
        named = re.findall(r'^\| `([a-z]+)`', (self.PAGES / 'vsl.md').read_text(), re.M)
        self.assertTrue(named)
        self.assertEqual(set(named) - set(screenplay.KINDS), set())
        self.assertEqual({kind for slot in screenplay.REQUIRED['vsl'] for kind in slot} - set(named), set())

    def test_every_beat_order_of_an_ad_is_made_of_known_kinds(self):
        """Scenario: the beat orders of the UGC model, one row per kind of ad. Rule: every beat of every order is a kind of the check, every order starts on the hook and ends on the call, and the check holds every order the model teaches."""
        rows = re.findall(r'^\| \*\*[^|]+\*\* \| ([^|]+) \|', (self.PAGES / 'ugc.md').read_text(), re.M)
        self.assertGreaterEqual(len(rows), 5)
        for row in rows:
            kinds = [re.match(r'[a-z]+', part.strip()).group(0) for part in row.split(' · ')]
            with self.subTest(row):
                self.assertEqual(set(kinds) - set(screenplay.KINDS), set())
                self.assertEqual((kinds[0], kinds[-1]), ('hook', 'call'))
                self.assertEqual(screenplay.order_failures(kinds, 'ugc'), [])

    def test_every_effect_a_model_names_is_in_the_catalogue(self):
        """Scenario: the effect names the script references put in backticks. Rule: a model never points a film at an effect the catalogue does not describe."""
        catalogue = {name for name, _, _, _ in ROW.findall((EFFECTS / 'SKILL.md').read_text())}
        single = {'counter', 'receipt', 'gears', 'stamp', 'mascot'}
        seen = set()
        for page in self.PAGES.glob('*.md'):
            text = page.read_text()
            seen |= set(re.findall(r'`([a-z]+(?:-[a-z0-9]+)+)`', text)) | (set(re.findall(r'`([a-z]+)`', text)) & single)
        self.assertGreater(len(seen), 10)
        self.assertEqual(seen - catalogue, set())


class EffectsCatalogueTests(unittest.TestCase):
    """An effect can be promised only from a row that says what it needs and where it is described."""

    def setUp(self):
        """The index rows of the catalogue, and the headings of each family reference."""
        self.rows = ROW.findall((EFFECTS / 'SKILL.md').read_text())
        self.headings = {path.stem: re.findall(r'^### ([a-z0-9-]+)$', path.read_text(), re.M)
                         for path in (EFFECTS / 'references').glob('*.md')}

    def test_the_index_is_found_and_names_each_effect_once(self):
        """A pattern that matched nothing would make the rules below vacuous."""
        names = [name for name, _, _, _ in self.rows]
        self.assertGreater(len(names), 40)
        self.assertEqual(len(names), len(set(names)))

    def test_every_indexed_effect_is_described_in_its_family_reference(self):
        """A row whose family file has no heading of that name sends the reader nowhere."""
        missing = [name for name, family, _, _ in self.rows if name not in self.headings.get(family, [])]
        self.assertEqual(missing, [])

    def test_every_described_effect_is_in_the_index(self):
        """An entry outside the index has no stated need, so it could be promised unasked."""
        indexed = {(family, name) for name, family, _, _ in self.rows}
        described = {(family, name) for family, names in self.headings.items() for name in names}
        self.assertEqual(described - indexed, set())

    def test_every_row_states_a_known_need_and_state(self):
        """The need decides whether the user is asked first; an unknown word decides nothing."""
        for name, _, needs, state in self.rows:
            self.assertIn(needs, {'local', 'matte', 'generated', 'choice'}, name)
            self.assertIn(state, {'proven', 'recipe'}, name)

    def test_every_entry_says_what_it_needs(self):
        """Each described effect carries its own Needs line, agreeing with the index on the class."""
        for path in (EFFECTS / 'references').glob('*.md'):
            for entry in re.split(r'^### ', path.read_text(), flags=re.M)[1:]:
                name = entry.split('\n', 1)[0]
                stated = re.search(r'^- \*\*Needs:\*\* ([a-z]+)', entry, re.M)
                self.assertIsNotNone(stated, f'{path.name}: {name} has no Needs line')
                indexed = next(needs for row, _, needs, _ in self.rows if row == name)
                self.assertEqual(stated.group(1), indexed, f'{path.name}: {name}')


if __name__ == '__main__':
    unittest.main()
