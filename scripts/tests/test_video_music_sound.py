"""Gate layer: the music helper calls a beat clear only where there is one, fits a track so it ends on a bar or
repeats bar-exact, and never snaps a cut into a spoken word; the effects helper thins a crowded cue sheet and
flags a loud cue over speech; the transitions helper bounds every value and refuses a J cut without
handles; the colour helper names the cast it measures and refuses a strength or a LUT out of bounds.
"""
import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'plugins/bymax-video/scripts'
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def module(name):
    """Import a hyphenated script file as a module."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), SCRIPTS / f'{name}.py')
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


music = module('video-music')
sfx = module('video-sfx')
transitions = module('video-transitions')
color = module('video-color')


def click_track(bpm, seconds, rate=None, accent=4):
    """16-bit samples of a click on every beat, louder on the first of each bar, as the decoder yields them."""
    rate = rate or music.RATE
    samples = [0.0] * int(seconds * rate)
    period = 60.0 / bpm
    beat = 0
    while beat * period < seconds:
        start = int(beat * period * rate)
        loud = 1.0 if beat % accent == 0 else 0.5
        for i in range(int(0.03 * rate)):
            if start + i < len(samples):
                samples[start + i] = 20000 * loud * math.sin(i * 0.7) * math.exp(-i / (0.006 * rate))
        beat += 1
    return samples


def quiet(function, *args, **kwargs):
    """Run a main function with its output swallowed and return its status."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def render(path, *sources, length=3.0):
    """Write a small H.264 test file from lavfi sources: a picture, and a sound when a second source is given."""
    command = ['ffmpeg', '-v', 'error', '-y']
    for source in sources:
        command += ['-f', 'lavfi', '-i', source]
    command += ['-c:v', 'libx264', '-pix_fmt', 'yuv420p']
    if len(sources) > 1:
        command += ['-c:a', 'aac']
    subprocess.run(command + [str(path)], check=True)
    return path


def stream_lengths(path):
    """The length of each stream of a file by its kind, as ffprobe reports it."""
    found = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,duration', '-of', 'json',
                            str(path)], capture_output=True, text=True, check=True)
    return {s['codec_type']: float(s['duration']) for s in json.loads(found.stdout)['streams']}


class MusicBeatTests(unittest.TestCase):
    """`beats` reads the tempo, the beats and the bar starts of a track with a beat, and no clear beat from one without."""

    def test_a_click_track_reads_its_tempo_and_bar_starts(self):
        """Scenario: clicks at 120 BPM, the first of four louder. Rule: the tempo is read within 1 BPM, the beat is
        clear, beats sit on the clicks and bar starts on the loud ones."""
        found = music.analyse(click_track(120, 8))
        self.assertAlmostEqual(found['bpm'], 120, delta=1)
        self.assertTrue(found['clear'])
        for beat in found['beats'][:8]:
            self.assertLess(abs(beat / 0.5 - round(beat / 0.5)) * 0.5, 0.04)
        for bar in found['downbeats']:
            self.assertLess(abs(bar / 2.0 - round(bar / 2.0)) * 2.0, 0.04)

    def test_a_tempo_away_from_the_prior_is_still_read(self):
        """Scenario: clicks at 97 BPM. Rule: the prior around 120 BPM leans, it does not pull a clear beat to itself."""
        found = music.analyse(click_track(97, 10))
        self.assertAlmostEqual(found['bpm'], 97, delta=1.5)

    def test_noise_is_not_called_a_clear_beat(self):
        """Scenario: random noise. Rule: a beat found by chance in noise is marked as not clear, so nothing snaps."""
        rng = random.Random(7)
        found = music.analyse([rng.uniform(-8000, 8000) for _ in range(music.RATE * 6)])
        self.assertFalse(found['clear'])

    def test_a_steady_tone_has_no_beat(self):
        """Scenario: a sine tone with no onsets. Rule: no tempo, no beats, no bar starts."""
        tone = [12000 * math.sin(2 * math.pi * 220 * i / music.RATE) for i in range(music.RATE * 4)]
        found = music.analyse(tone)
        self.assertIsNone(found['bpm'])
        self.assertEqual(found['beats'], [])

    def test_a_track_as_loud_from_start_to_end_is_called_flat(self):
        """A quiet stretch or a stop of two seconds is heard; silence before the track and the last fade are not one."""
        def tone(*levels):
            return [level * math.sin(i * 0.3) for level in levels for i in range(music.RATE)]

        cases = (
            ('even', tone(*[20000] * 12), 0, True),
            ('silence before and a fade after', tone(0, 0, *[20000] * 12, 9000, 3000, 500), 0, True),
            ('one quieter second', tone(*[20000] * 6, 9000, *[20000] * 6), 1, True),
            ('a calm stretch', tone(*[20000] * 5, 9000, 9000, 9000, *[20000] * 5), 3, False),
            ('a stop', tone(*[20000] * 5, 0, 0, 0, *[20000] * 5), 3, False),
        )
        for name, samples, seconds, flat in cases:
            with self.subTest(name):
                found = music.analyse(samples)
                self.assertAlmostEqual(found['quiet_seconds'], seconds, delta=1 if seconds > 1 else 0)
                self.assertEqual(found['flat'], flat)

    def test_a_silent_file_is_not_called_flat(self):
        """Nothing sounds in it, so there is no loud part to compare with."""
        found = music.analyse([0.0] * (music.RATE * 4))
        self.assertIsNone(found['quiet_seconds'])
        self.assertFalse(found['flat'])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_a_track_without_a_beat_can_still_be_fitted_by_length(self):
        """Scenario: a 10 s tone, then a 5 s film. Rule: beats exits 1 yet writes the track's length with no grid,
        so fit trims the track from its opening and writes a 5 s copy."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=220:d=10',
                            str(folder / 'tone.wav')], check=True)
            beats = folder / 'beats.json'
            self.assertEqual(quiet(music.main, ['beats', str(folder / 'tone.wav'), '--out', str(beats)]), 1)
            found = json.loads(beats.read_text())
            self.assertFalse(found['clear'])
            self.assertEqual(found['downbeats'], [])
            self.assertAlmostEqual(found['duration'], 10.0, delta=0.1)
            out = folder / 'music.wav'
            self.assertEqual(quiet(music.main, ['fit', str(folder / 'tone.wav'), str(beats), '--duration', '5',
                                                '--fade', '1', '--out', str(out)]), 0)
            self.assertAlmostEqual(stream_lengths(out)['audio'], 5.0, delta=0.05)


class MusicFitTests(unittest.TestCase):
    """`fit` makes the track last the film and end on a bar, or repeat from bar start to bar start."""

    def test_a_long_track_starts_where_the_film_ends_nearest_a_bar(self):
        """Scenario: bars every 2 s on a 60 s track and a 13 s film. Rule: the start chosen makes the film's end land
        within the bar grid, and no repeat is planned."""
        found = {'duration': 60.0, 'downbeats': [2.0 * i for i in range(30)]}
        plan = music.fit_plan(found, 13.0)
        self.assertEqual(plan['repeats'], 0)
        end = plan['start'] + 13.0
        self.assertLessEqual(min(abs(end - b) for b in found['downbeats']), plan['lands'] + 1e-9)
        self.assertLessEqual(plan['lands'], 1.0)

    def test_a_short_track_repeats_between_bar_starts(self):
        """Scenario: a 10 s track with bars from 0.5 s to 8.5 s and a 30 s film. Rule: the loop runs from the first
        bar start to the last, as many times as the film needs."""
        found = {'duration': 10.0, 'downbeats': [0.5, 2.5, 4.5, 6.5, 8.5]}
        plan = music.fit_plan(found, 30.0)
        self.assertEqual(plan['loop'], [0.5, 8.5])
        self.assertGreaterEqual(10.0 + plan['repeats'] * 8.0, 30.0)

    def test_a_short_track_loops_from_its_last_bar_start(self):
        """Scenario: a 10 s track with bars from 0.5 s to 8.5 s and a 30 s film. Rule: the first piece stops on the
        last bar start, so the first joint does not cut a bar 1.5 s in, and the pieces cover the film."""
        found = {'duration': 10.0, 'downbeats': [0.5, 2.5, 4.5, 6.5, 8.5]}
        plan = music.fit_plan(found, 30.0)
        self.assertGreaterEqual(8.5 + plan['repeats'] * 8.0, 30.0)
        graph = music.fit_command('t.mp3', plan, 30.0, 'o.wav')
        graph = graph[graph.index('-filter_complex') + 1]
        self.assertIn('[p0]atrim=0:8.500', graph)

    def test_the_fitted_grid_of_a_long_track_is_shifted_by_its_start(self):
        """Scenario: beats every 0.5 s from 0.2 s on a 10 s track, a 4 s film starting at 0.2 s. Rule: the grid
        snap reads is in film time, so a cut at 1.63 s goes to 1.5 s, a beat of the delivered track."""
        found = {'duration': 10.0, 'clear': True, 'beats': [0.2 + 0.5 * n for n in range(20)],
                 'downbeats': [0.2 + 2.0 * n for n in range(5)]}
        plan = {'start': 0.2, 'repeats': 0, 'loop': None, 'lands': 0.0}
        grid = music.fitted_grid(found, plan, 4.0)
        self.assertEqual(grid['downbeats'], [0.0, 2.0, 4.0])
        self.assertEqual(music.snap([1.63], grid['beats'])[0]['snapped'], 1.5)

    def test_the_fitted_grid_of_a_short_track_repeats_with_the_loop(self):
        """Scenario: a 10 s track looped from 0.5 s to 8.5 s for a 20 s film. Rule: the bar starts are laid again
        after every joint, and none past the film's end."""
        found = {'duration': 10.0, 'beats': [], 'downbeats': [0.5, 2.5, 4.5, 6.5, 8.5]}
        plan = music.fit_plan(found, 20.0)
        grid = music.fitted_grid(found, plan, 20.0)
        self.assertEqual(grid['downbeats'][:6], [0.5, 2.5, 4.5, 6.5, 8.5, 10.5])
        self.assertLessEqual(max(grid['downbeats']), 20.0)
        self.assertEqual(len(grid['downbeats']), len(set(grid['downbeats'])))

    def test_fit_writes_the_grid_beside_the_fitted_track(self):
        """Scenario: fit run with a fake ffmpeg. Rule: the grid file of the output is written, named after it."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'beats.json').write_text(json.dumps(
                {'duration': 60.0, 'clear': True, 'beats': [0.5 * n for n in range(120)],
                 'downbeats': [2.0 * n for n in range(30)]}))
            with contextlib.redirect_stdout(io.StringIO()):
                code = music.main(['fit', 'x.mp3', str(folder / 'beats.json'), '--duration', '13',
                                   '--out', str(folder / 'music.wav')], runner=lambda *a, **k: None)
            self.assertEqual(code, 0)
            grid = json.loads((folder / 'music.beats.json').read_text())
            self.assertEqual(grid['duration'], 13.0)

    def test_a_short_track_without_two_bars_is_refused(self):
        """Scenario: a short track with one bar start. Rule: there is nothing bar-exact to repeat, so it is refused."""
        with self.assertRaises(ValueError):
            music.fit_plan({'duration': 5.0, 'downbeats': [0.4]}, 20.0)

    def test_a_film_of_no_length_is_refused(self):
        """Scenario: a duration of zero. Rule: the fit refuses it rather than writing an empty file."""
        with self.assertRaises(ValueError):
            music.fit_plan({'duration': 5.0, 'downbeats': [0.0, 2.0]}, 0)

    def test_the_repeat_command_joins_the_loop_pieces_and_trims_to_the_film(self):
        """Scenario: a plan with two repeats. Rule: the graph splits the track three ways, trims the loop pieces and
        trims the joined sound to the film's length."""
        plan = {'start': 0.0, 'repeats': 2, 'loop': [0.5, 8.5], 'lands': None}
        command = music.fit_command('t.mp3', plan, 30.0, 'o.wav')
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn('asplit=3', graph)
        self.assertIn('atrim=0.500:8.500', graph)
        self.assertIn('atrim=0:30.000', graph)


class MusicSnapTests(unittest.TestCase):
    """`snap` moves a cut onto a near beat, never into a spoken word, and says why for each cut."""

    def test_a_cut_moves_onto_a_near_beat(self):
        """Scenario: a cut 0.08 s after a beat. Rule: it moves onto the beat and reports how far."""
        result = music.snap([2.08], [1.5, 2.0, 2.5])
        self.assertEqual(result[0]['snapped'], 2.0)
        self.assertEqual(result[0]['why'], 'on the beat')

    def test_a_cut_far_from_every_beat_stays(self):
        """Scenario: a cut 0.25 s from the nearest beat. Rule: beyond the tolerance it stays where the editor put it."""
        result = music.snap([2.25], [2.0, 2.5])
        self.assertEqual(result[0]['snapped'], 2.25)

    def test_a_beat_inside_a_word_does_not_take_the_cut(self):
        """Scenario: the nearest beat falls inside a spoken word. Rule: a cut never lands in the middle of a word."""
        words = [{'start': 1.9, 'end': 2.2, 'text': 'hello'}]
        result = music.snap([2.05], [2.0], words=words)
        self.assertEqual(result[0]['snapped'], 2.05)
        self.assertIn('spoken word', result[0]['why'])

    def test_a_cut_that_is_not_a_time_is_refused(self):
        """Scenario: a cut given as text. Rule: the list is refused rather than read as zero."""
        with self.assertRaises(ValueError):
            music.snap(['soon'], [1.0])

    def test_snap_refuses_when_the_beat_is_not_clear(self):
        """Scenario: a beats file marked not clear. Rule: the command exits 1 and writes nothing."""
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'cuts.json').write_text('[1.0]')
            (folder / 'beats.json').write_text(json.dumps({'clear': False, 'beats': [1.0], 'downbeats': []}))
            status = quiet(music.main, ['snap', str(folder / 'cuts.json'), str(folder / 'beats.json'),
                                        '--out', str(folder / 'out.json')])
            self.assertEqual(status, 1)
            self.assertFalse((folder / 'out.json').exists())


class SoundPlaceTests(unittest.TestCase):
    """`place` turns a cue sheet into mix effects, thins a crowded sheet and flags loud cues over speech."""

    def test_a_whoosh_peaks_on_its_cut_and_a_riser_ends_on_its_reveal(self):
        """Scenario: a whoosh at 5 s and a riser into 10 s. Rule: each is placed by its anchor, not by its start."""
        kept, _ = sfx.place([{'kind': 'whoosh', 'at': 5.0}, {'kind': 'riser', 'at': 10.0}])
        whoosh_length = sfx.KINDS['whoosh'][0]
        riser_length = sfx.KINDS['riser'][0]
        self.assertAlmostEqual(kept[0]['start'], 5.0 - whoosh_length / 2, places=3)
        self.assertAlmostEqual(kept[1]['start'], 10.0 - riser_length, places=3)

    def test_cues_too_close_together_are_thinned(self):
        """Scenario: two pops 0.3 s apart. Rule: the second is left out with the reason."""
        kept, refused = sfx.place([{'kind': 'pop', 'at': 1.0}, {'kind': 'pop', 'at': 1.3}])
        self.assertEqual(len(kept), 1)
        self.assertIn('after the cue before it', refused[0]['why'])

    def test_a_hit_on_the_end_of_a_riser_is_kept(self):
        """Scenario: a riser and a hit on the same reveal. Rule: the pair is one moment, so both are kept."""
        kept, refused = sfx.place([{'kind': 'riser', 'at': 6.0}, {'kind': 'hit', 'at': 6.0}])
        self.assertEqual(len(kept), 2)
        self.assertEqual(refused, [])

    def test_a_hit_listed_before_its_riser_is_kept_with_it(self):
        """Scenario: a hit and a riser on the same reveal, the hit written first. Rule: the pair is one moment
        whatever order the sheet lists it in, so both are kept."""
        kept, refused = sfx.place([{'kind': 'hit', 'at': 21.0}, {'kind': 'riser', 'at': 21.0}])
        self.assertEqual(len(kept), 2)
        self.assertEqual(refused, [])

    def test_a_time_that_is_not_a_number_is_refused(self):
        """Scenario: a cue timed with the text "2" beside one timed 5, and a cue timed true. Rule: the sheet is
        refused with ValueError, which the command reports as exit 1, rather than a comparison raising."""
        with self.assertRaises(ValueError):
            sfx.place([{'kind': 'pop', 'at': '2'}, {'kind': 'pop', 'at': 5}])
        with self.assertRaises(ValueError):
            sfx.place([{'kind': 'pop', 'at': True}])

    def test_a_cue_past_the_end_is_left_out(self):
        """Scenario: a hit that would ring past a 10 s film. Rule: it is left out instead of being cut off."""
        kept, refused = sfx.place([{'kind': 'hit', 'at': 9.8}], duration=10.0)
        self.assertEqual(kept, [])
        self.assertIn('past the end', refused[0]['why'])

    def test_a_loud_cue_over_speech_is_flagged_and_a_soft_one_is_not(self):
        """Scenario: a whoosh and a pop each over a spoken word. Rule: only the loud kind is flagged."""
        words = [{'start': 0.0, 'end': 20.0, 'text': 'talking'}]
        kept, _ = sfx.place([{'kind': 'whoosh', 'at': 3.0}, {'kind': 'pop', 'at': 8.0}], words=words)
        self.assertTrue(kept[0].get('over_speech'))
        self.assertNotIn('over_speech', kept[1])

    def test_a_sound_of_another_length_still_lands_on_its_cue(self):
        """Scenario: a riser made 3.2 s long, ending on a reveal at 10 s. Rule: its measured length places it, so it
        starts at 6.8 s and ends on the cue."""
        kept, _ = sfx.place([{'kind': 'riser', 'at': 10.0}], lengths={'riser': 3.2})
        self.assertAlmostEqual(kept[0]['start'], 6.8, places=3)

    def test_place_measures_the_files_in_the_folder_beside_the_output(self):
        """Scenario: a riser file in sfx/ next to effects.json, measured as 3.2 s by ffprobe. Rule: place reads that
        length, so the riser ends on its cue."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'sfx').mkdir()
            (folder / 'sfx' / 'riser.wav').write_bytes(b'')
            (folder / 'cues.json').write_text(json.dumps([{'kind': 'riser', 'at': 10.0}]))

            def runner(command, **kwargs):
                return subprocess.CompletedProcess(command, 0, stdout='3.200000\n')

            with contextlib.redirect_stdout(io.StringIO()):
                code = sfx.main(['place', str(folder / 'cues.json'), '--out', str(folder / 'effects.json')],
                                runner=runner)
            self.assertEqual(code, 0)
            self.assertAlmostEqual(json.loads((folder / 'effects.json').read_text())[0]['start'], 6.8, places=3)

    def test_an_unknown_kind_is_refused(self):
        """Scenario: a cue of a kind the helper cannot make. Rule: the sheet is refused rather than guessed."""
        with self.assertRaises(ValueError):
            sfx.place([{'kind': 'explosion', 'at': 1.0}])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_every_kind_renders_a_stereo_file(self):
        """Scenario: making all six sounds. Rule: each file exists and is two-channel 48 kHz audio for the mix."""
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(quiet(sfx.main, ['make', 'all', '--outdir', folder]), 0)
            for kind in sfx.KINDS:
                path = Path(folder) / f'{kind}.wav'
                found = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=channels,sample_rate',
                                        '-of', 'json', str(path)], capture_output=True, text=True, check=True)
                stream = json.loads(found.stdout)['streams'][0]
                self.assertEqual((stream['channels'], stream['sample_rate']), (2, '48000'))


class TransitionTests(unittest.TestCase):
    """Joins, J and L cuts, ramps and shakes refuse values out of bounds and cuts without footage to spare."""

    INFO = {'width': 640, 'height': 360, 'fps': 30.0, 'duration': 6.0, 'audio': True}

    def test_an_unknown_transition_is_refused(self):
        """Scenario: a kind the helper does not know. Rule: refused by name, not passed to ffmpeg."""
        with self.assertRaises(ValueError):
            transitions.join_command('a', 'b', self.INFO, self.INFO, 'spin', 0.4, 'o')

    def test_a_transition_longer_than_a_shot_is_refused(self):
        """Scenario: a 1.5 s dissolve into a 1 s shot. Rule: the overlap cannot exceed the shot."""
        short = dict(self.INFO, duration=1.0)
        with self.assertRaises(ValueError):
            transitions.join_command('a', 'b', self.INFO, short, 'dissolve', 1.5, 'o')

    def test_the_second_shot_is_matched_to_the_first(self):
        """Scenario: a join. Rule: both inputs are scaled and set to the first shot's size and rate before xfade."""
        command = transitions.join_command('a', 'b', self.INFO, self.INFO, 'whip', 0.3, 'o')
        graph = command[command.index('-filter_complex') + 1]
        self.assertEqual(graph.count('scale=640:360'), 2)
        self.assertIn('transition=hblur', graph)
        self.assertIn('acrossfade=d=0.3', graph)

    def test_a_j_cut_starts_the_next_sound_early(self):
        """Scenario: a J cut of 0.6 s. Rule: B's sound starts 0.6 s before its picture and A's sound ends 0.6 s early,
        so the total sound length equals the picture length."""
        plan = transitions.split_plan((10, 14), (30, 34), -0.6, 60)
        self.assertEqual(plan['sound'][1][0], 29.4)
        picture = sum(b - a for a, b in plan['picture'])
        sound = sum(b - a for a, b in plan['sound'])
        self.assertAlmostEqual(picture, sound)

    def test_an_l_cut_runs_the_last_sound_on(self):
        """Scenario: an L cut of 0.5 s. Rule: A's sound runs 0.5 s past its picture and B's sound starts 0.5 s late."""
        plan = transitions.split_plan((10, 14), (30, 34), 0.5, 60)
        self.assertEqual(plan['sound'][0][1], 14.5)
        self.assertEqual(plan['sound'][1][0], 30.5)

    def test_a_j_cut_without_handles_is_refused(self):
        """Scenario: a J cut whose B take starts 0.2 s into the source. Rule: there is not enough earlier sound
        to borrow, so it is refused."""
        with self.assertRaises(ValueError):
            transitions.split_plan((10, 14), (0.2, 4), -0.6, 60)

    def test_a_ramp_eases_up_holds_and_eases_down_without_gaps(self):
        """Scenario: a 3x ramp over 2 to 4 s in three steps. Rule: the pieces cover the shot end to end, rise to the
        speed and fall back, and the full speed is never exceeded."""
        pieces = transitions.ramp_pieces((2.0, 4.0), 3.0, 3, 6.0)
        self.assertEqual(pieces[0][0], 0.0)
        self.assertEqual(pieces[-1][1], 6.0)
        for left, right in zip(pieces, pieces[1:]):
            self.assertAlmostEqual(left[1], right[0], places=3)
        speeds = [s for _, _, s in pieces]
        self.assertEqual(max(speeds), 3.0)
        self.assertEqual(speeds, sorted(speeds[:5]) + speeds[5:])

    def test_a_speed_out_of_bounds_is_refused(self):
        """Scenario: a 20x ramp. Rule: past 8x a ramp reads as a skip, so it is refused."""
        with self.assertRaises(ValueError):
            transitions.ramp_pieces((1, 2), 20, 3, 6)

    def test_a_shake_too_strong_is_refused(self):
        """Scenario: a shake strength of 0.2. Rule: past 0.08 the crop eats the frame, so it is refused."""
        with self.assertRaises(ValueError):
            transitions.shake_command('s', self.INFO, 0.2, 0.6, 'o')

    def test_the_probe_reads_the_picture_length_and_whether_there_is_sound(self):
        """Scenario: ffprobe reports a 3.03 s picture, a 6.1 s container and a sound stream; then a Matroska picture
        whose length is only a DURATION tag; then a picture with no length at all. Rule: the shot lasts as long
        as its picture, read from the tag where that is all there is, falls back to the container, and says
        whether it has sound."""
        both = {'streams': [{'codec_type': 'audio', 'duration': '3.5'},
                            {'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '30/1',
                             'duration': '3.033333'}], 'format': {'duration': '6.100000'}}
        found = transitions.parse_probe(json.dumps(both))
        self.assertAlmostEqual(found['duration'], 3.033, places=3)
        self.assertTrue(found['audio'])
        tagged = {'streams': [{'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '30/1',
                               'tags': {'DURATION': '00:00:03.000000000'}},
                              {'codec_type': 'audio', 'tags': {'DURATION': '00:00:03.523000000'}}],
                  'format': {'duration': '3.523000'}}
        self.assertEqual(transitions.parse_probe(json.dumps(tagged))['duration'], 3.0)
        bare = {'streams': [{'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '30/1'}],
                'format': {'duration': '4.0'}}
        found = transitions.parse_probe(json.dumps(bare))
        self.assertEqual(found['duration'], 4.0)
        self.assertFalse(found['audio'])

    def test_a_probe_without_a_readable_picture_is_refused_as_unreadable(self):
        """Scenario: ffprobe lists only a sound stream, a picture whose rate is 0/0, and a picture with no length
        anywhere. Rule: each is refused with ValueError, and a mode given a file with no picture exits 2,
        never with a traceback."""
        sound_only = {'streams': [{'codec_type': 'audio', 'duration': '3.0'}], 'format': {'duration': '3.0'}}
        no_rate = {'streams': [{'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '0/0',
                                'duration': '1.0'}], 'format': {'duration': '1.0'}}
        no_length = {'streams': [{'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '30/1'}],
                     'format': {}}
        for probe in (sound_only, no_rate, no_length):
            with self.assertRaises(ValueError):
                transitions.parse_probe(json.dumps(probe))

        def runner(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps(sound_only))

        for mode in (['shake', 'tone.wav'], ['ramp', 'tone.wav', '--span', '1', '2', '--speed', '3'],
                     ['join', 'tone.wav', 'tone.wav', '--kind', 'dissolve']):
            self.assertEqual(quiet(transitions.main, [*mode, '--out', 'o.mp4'], runner=runner), 2, mode[0])

    def test_a_j_or_l_cut_of_a_source_without_sound_is_refused_before_ffmpeg(self):
        """Scenario: a J cut asked of a source whose probe shows a picture and no sound. Rule: exit 1 with the reason,
        and ffmpeg never runs."""
        probe = {'streams': [{'codec_type': 'video', 'width': 320, 'height': 240, 'r_frame_rate': '30/1',
                              'duration': '60.0'}], 'format': {'duration': '60.0'}}
        calls = []

        def runner(command, **kwargs):
            calls.append(command[0])
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps(probe))

        code = quiet(transitions.main, ['split', 's.mp4', '--a', '10', '14', '--b', '30', '34', '--shift', '-0.6',
                                        '--out', 'o.mp4'], runner=runner)
        self.assertEqual(code, 1)
        self.assertEqual(calls, ['ffprobe'])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_a_join_shows_the_second_shot_when_the_first_ones_sound_runs_long(self):
        """Scenario: shot A has 3 s of picture and 3.5 s of sound, shot B 3 s of each, joined by a 0.4 s dissolve.
        Rule: the result holds both pictures (5.6 s) and its sound is as long as its picture."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            a = render(folder / 'a.mp4', 'testsrc=s=320x240:r=30:d=3', 'sine=d=3.5')
            b = render(folder / 'b.mp4', 'testsrc2=s=320x240:r=30:d=3', 'sine=f=600:d=3')
            out = folder / 'j.mp4'
            self.assertEqual(quiet(transitions.main, ['join', str(a), str(b), '--kind', 'dissolve', '--length', '0.4',
                                                      '--out', str(out)]), 0)
            lengths = stream_lengths(out)
            self.assertAlmostEqual(lengths['video'], 5.6, delta=0.1)
            self.assertAlmostEqual(lengths['audio'], lengths['video'], delta=0.1)

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_a_join_keeps_the_second_sound_on_its_picture_when_the_first_sound_ends_early(self):
        """Scenario: shot A has 3 s of picture and 2 s of sound, shot B 3 s of each, joined by a 0.4 s dissolve.
        Rule: A's sound is padded to its picture, so the result's sound is as long as its picture and B's sound
        starts with B's picture."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            a = render(folder / 'a.mp4', 'testsrc=s=320x240:r=30:d=3', 'sine=d=2')
            b = render(folder / 'b.mp4', 'testsrc2=s=320x240:r=30:d=3', 'sine=f=600:d=3')
            out = folder / 'j.mp4'
            self.assertEqual(quiet(transitions.main, ['join', str(a), str(b), '--kind', 'dissolve', '--length', '0.4',
                                                      '--out', str(out)]), 0)
            lengths = stream_lengths(out)
            self.assertAlmostEqual(lengths['video'], 5.6, delta=0.1)
            self.assertAlmostEqual(lengths['audio'], lengths['video'], delta=0.1)

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_shots_without_sound_join_and_ramp(self):
        """Scenario: two silent shots, then a silent shot beside one with sound, then a ramp on a silent shot.
        Rule: each renders, since a composed scene or a cut-out has no sound track, and the joins keep both pictures."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            a = render(folder / 'a.mp4', 'testsrc=s=320x240:r=30:d=3')
            b = render(folder / 'b.mp4', 'testsrc2=s=320x240:r=30:d=3')
            c = render(folder / 'c.mp4', 'testsrc2=s=320x240:r=30:d=3', 'sine=d=3')
            for second, name in ((b, 'silent.mp4'), (c, 'mixed.mp4')):
                out = folder / name
                self.assertEqual(quiet(transitions.main, ['join', str(a), str(second), '--kind', 'dissolve',
                                                          '--out', str(out)]), 0)
                self.assertAlmostEqual(stream_lengths(out)['video'], 5.6, delta=0.1)
            out = folder / 'ramp.mp4'
            self.assertEqual(quiet(transitions.main, ['ramp', str(a), '--span', '1', '2', '--speed', '3',
                                                      '--out', str(out)]), 0)
            self.assertLess(stream_lengths(out)['video'], 3.0)


class ColorTests(unittest.TestCase):
    """The colour helper measures before it judges and names the cast it measured."""

    NEUTRAL = {'YAVG': 120.0, 'YLOW': 30.0, 'YHIGH': 200.0, 'UAVG': 128.0, 'VAVG': 128.0, 'SATAVG': 50.0}

    def test_signalstats_output_is_averaged_over_frames(self):
        """Scenario: two frames of signalstats lines. Rule: each key is the mean over the frames."""
        text = ('lavfi.signalstats.YAVG=100\nlavfi.signalstats.SATAVG=40\n'
                'lavfi.signalstats.YAVG=120\nlavfi.signalstats.SATAVG=60\n')
        found = color.parse_stats(text)
        self.assertEqual(found['YAVG'], 110.0)
        self.assertEqual(found['SATAVG'], 50.0)

    def test_output_with_no_frame_is_refused(self):
        """Scenario: ffmpeg printed nothing measurable. Rule: refused rather than reported as a black picture."""
        with self.assertRaises(ValueError):
            color.parse_stats('')

    def test_a_neutral_picture_passes_every_verdict(self):
        """Scenario: mid exposure, normal contrast, no cast, moderate saturation. Rule: every verdict is ok."""
        self.assertEqual({v['verdict'] for v in color.verdicts(self.NEUTRAL).values()}, {'ok'})

    def test_the_cast_is_named_by_its_stronger_axis(self):
        """Scenario: less blue (U low) and a little red, then more red (V high). Rule: the first reads warm, the second
        red, since U runs from yellow to blue and V from green to red."""
        warm = dict(self.NEUTRAL, UAVG=118.0, VAVG=130.0)
        red = dict(self.NEUTRAL, UAVG=126.0, VAVG=140.0)
        cool = dict(self.NEUTRAL, UAVG=140.0, VAVG=126.0)
        green = dict(self.NEUTRAL, UAVG=126.0, VAVG=115.0)
        self.assertEqual(color.verdicts(warm)['cast']['verdict'], 'warm')
        self.assertEqual(color.verdicts(red)['cast']['verdict'], 'red')
        self.assertEqual(color.verdicts(cool)['cast']['verdict'], 'cool')
        self.assertEqual(color.verdicts(green)['cast']['verdict'], 'green')

    def test_a_dark_flat_picture_is_named(self):
        """Scenario: low exposure and a narrow range. Rule: the verdicts say dark and flat."""
        found = dict(self.NEUTRAL, YAVG=70.0, YLOW=40.0, YHIGH=120.0)
        verdict = color.verdicts(found)
        self.assertEqual(verdict['exposure']['verdict'], 'dark')
        self.assertEqual(verdict['contrast']['verdict'], 'flat')

    def test_strengths_and_the_lut_type_are_bounded(self):
        """Scenario: a correction at 1.5, a look at 0, and a look from a non-cube file. Rule: each is refused."""
        with self.assertRaises(ValueError):
            color.correct_command('v', 1.5, 'o')
        with self.assertRaises(ValueError):
            color.look_command('v', 'brand.cube', 0.0, 'o')
        with self.assertRaises(ValueError):
            color.look_command('v', 'brand.png', 0.8, 'o')

    def test_a_match_stays_within_its_limits(self):
        """Scenario: a shot five times as saturated and far darker than its reference. Rule: the saturation factor
        stops at 0.5 and the brightness shift at 0.3."""
        shot = dict(self.NEUTRAL, YAVG=10.0, SATAVG=200.0)
        reference = dict(self.NEUTRAL, YAVG=250.0, SATAVG=40.0)
        graph = color.match_filter(shot, reference)
        self.assertIn('brightness=0.300', graph)
        self.assertIn('saturation=0.500', graph)

    def test_stabilisation_bounds_and_passes(self):
        """Scenario: stabilising with a zoom past 15 percent, then with defaults. Rule: the zoom is refused, and the
        defaults run the detect pass before the transform pass on the same transforms file."""
        with self.assertRaises(ValueError):
            color.stabilize_commands('v', 15, 20, 'o', 't.trf')
        detect, apply = color.stabilize_commands('v', 15, 4, 'o', 't.trf')
        self.assertIn('vidstabdetect', ' '.join(detect))
        self.assertIn('vidstabtransform=input=t.trf', ' '.join(apply))

    def test_a_refused_stabilisation_leaves_no_temporary_folder(self):
        """Scenario: stabilising with a smoothing of 0. Rule: the value is refused with exit 1 and nothing is left
        in the temporary folder."""
        def unused(*args, **kwargs):
            raise AssertionError('ffmpeg must not run for a refused value')
        with tempfile.TemporaryDirectory() as tmp:
            saved, tempfile.tempdir = tempfile.tempdir, tmp
            try:
                code = quiet(color.main, ['stabilize', 'v.mp4', '--out', 'o.mp4', '--smoothing', '0'], runner=unused)
            finally:
                tempfile.tempdir = saved
            self.assertEqual(code, 1)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_every_mode_that_renders_writes_4_2_0(self):
        """Scenario: a 4:4:4 shot corrected, given a look, matched to itself and stabilised. Rule: every result is
        yuv420p, the chroma layout phones and browsers decode."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shot = folder / 's.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=320x240:r=30:d=1',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv444p', str(shot)], check=True)
            lut = folder / 'id.cube'
            lut.write_text('LUT_3D_SIZE 2\n' + ''.join(f'{r} {g} {b}\n' for b in (0, 1) for g in (0, 1) for r in (0, 1)))
            runs = {'correct': [], 'look': ['--lut', str(lut)], 'match': ['--reference', str(shot)], 'stabilize': []}
            for mode, extra in runs.items():
                out = folder / f'{mode}.mp4'
                self.assertEqual(quiet(color.main, [mode, str(shot), '--out', str(out), *extra]), 0, mode)
                found = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                        'stream=pix_fmt', '-of', 'csv=p=0', str(out)],
                                       capture_output=True, text=True, check=True)
                self.assertEqual(found.stdout.strip(), 'yuv420p', mode)

    def test_an_unreadable_video_exits_2(self):
        """Scenario: measuring a file ffmpeg cannot read. Rule: exit 2 with no report."""
        def failing(*args, **kwargs):
            raise subprocess.CalledProcessError(1, args[0])
        self.assertEqual(quiet(color.main, ['measure', 'missing.mp4'], runner=failing), 2)


if __name__ == '__main__':
    unittest.main()
