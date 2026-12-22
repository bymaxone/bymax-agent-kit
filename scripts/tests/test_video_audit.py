"""Gate layer for production scripts and frame-specific visual decisions.

Synthetic clips keep real footage out of the repository.
"""
import contextlib
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2] / 'plugins/bymax-video/scripts'
SCRIPT = runpy.run_path(str(SCRIPTS / 'video-script.py'))
CHECK = runpy.run_path(str(SCRIPTS / 'video-check.py'))
AUDIT = runpy.run_path(str(SCRIPTS / 'video-audit.py'))


def story():
    """A direct test of the opening promise with a change before the result."""
    return dict(promise='Which route?', anchor='Avoid the hill', change='Show profiles',
                change_frame=1, payoff='The river path', payoff_frame=3, call_frame=4)


class Retention(unittest.TestCase):
    """The production path checks promises without breaking draft readers."""

    def setUp(self):
        """The answer itself motivates another question."""
        self.beats = [dict(kind='hook', opens='Which route?', spoken='Which route?'),
                      dict(kind='proof', closes='Which route?', opens='Where?', spoken='The flat one.'),
                      dict(kind='demo', closes='Where?', spoken='Along the river.'),
                      dict(kind='call', spoken='Save the map.')]
        self.plan = dict(promise='Find the flat route', value_beats=[2, 3],
                         anchor='Avoid the hill', basis='Hypothesis about pace',
                         change='Show profiles', change_beat=2, payoff='The flat one', payoff_beat=2)
        self.script = dict(format='reel', rate=3, beats=self.beats, retention=self.plan)

    def test_requires_map_for_production_and_checks_partial_maps_even_in_drafts(self):
        self.assertTrue(SCRIPT['check'](self.script, True)['ok'])
        for key in self.plan:
            broken = {k: v for k, v in self.plan.items() if k != key}
            self.assertFalse(SCRIPT['check'](dict(self.script, retention=broken))['ok'])
        del self.script['retention']
        self.assertTrue(SCRIPT['check'](self.script)['ok'])
        self.assertFalse(SCRIPT['check'](self.script, True)['ok'])

    def test_answer_must_match_and_precede_the_call_even_when_every_question_closes(self):
        for number in [True, 0, 1, 3, 4, 5]:
            self.plan['payoff_beat'] = number
            self.assertFalse(SCRIPT['check'](self.script)['ok'])
        self.plan['payoff_beat'] = 2
        self.beats[-1]['closes'] = self.beats[2].pop('closes')
        self.assertFalse(SCRIPT['check'](self.script)['ok'])

    def test_objections_between_two_calls_carry_their_own_questions(self):
        self.beats += [dict(kind='objection', opens='Is it lit?', spoken='And at night?'),
                       dict(kind='objection', closes='Is it lit?', spoken='Lamps all the way.'),
                       dict(kind='call', spoken='Save the map.')]
        self.assertTrue(SCRIPT['check'](self.script, True)['ok'])
        self.beats[-1]['closes'] = self.beats[-2].pop('closes')
        self.assertFalse(SCRIPT['check'](self.script, True)['ok'])

    def test_three_results_need_bridges_or_a_coherent_sequence(self):
        self.beats.insert(3, dict(kind='demo', action='Trace the return'))
        self.plan.update(value_beats=[2, 3, 4])
        self.assertFalse(SCRIPT['check'](self.script, True)['ok'])
        self.plan['sequence'] = 'Trace the two legs of the same route'
        self.assertTrue(SCRIPT['check'](self.script, True)['ok'])
        del self.plan['sequence']
        self.beats[2]['opens'] = self.beats[3]['closes'] = 'How to get back?'
        self.assertTrue(SCRIPT['check'](self.script, True)['ok'])
        del self.beats[3]['action']
        self.assertFalse(SCRIPT['check'](self.script, True)['ok'])

    def test_steps_must_be_ordered_in_range_and_include_the_result(self):
        for steps in [None, [], '2', [True], [2, 2], [3, 2], [3], [2, 4]]:
            self.plan.update(value_beats=steps)
            self.assertFalse(SCRIPT['check'](self.script, True)['ok'])

    def test_only_a_reel_can_explain_a_clean_ending_without_a_call(self):
        self.beats.pop()
        self.assertFalse(SCRIPT['check'](self.script, True)['ok'])
        self.plan['ending'] = 'The map is the final answer'
        self.assertTrue(SCRIPT['check'](self.script, True)['ok'])
        self.assertFalse(SCRIPT['check'](dict(self.script, format='ugc'), True)['ok'])

    def test_single_direct_result_needs_a_reason_instead_of_an_artificial_question(self):
        self.script['beats'] = [dict(kind='hook', spoken='Here is the course.'), self.beats[-1]]
        self.plan.update(change_beat=1, payoff_beat=1, value_beats=[1])
        self.assertFalse(SCRIPT['check'](self.script)['ok'])
        self.plan['direct'] = 'One visible result in one shot.'
        self.assertTrue(SCRIPT['check'](self.script)['ok'])


class Intervals(unittest.TestCase):
    """Plan bounds, landmarks, explicit approval and enlargement decisions."""

    def test_reused_ranges_keep_independent_regions_and_clamped_neighbours(self):
        shots = [dict(source='run', frames=[0, 2], region=[1, 2, 18, 12], margin=3),
                 dict(source='run', frames=[2, 4])]
        a, b = AUDIT['occurrences']({'shots': shots}, (20, 24, 5), False)
        self.assertEqual(a[1:3], ([0, 0, 20, 17], range(4)))
        self.assertEqual(b[1:3], ([0, 0, 20, 24], range(1, 5)))

    def test_bad_bounds_or_unknown_crops_do_not_silently_select_other_frames(self):
        for change in [dict(frames=[-1, 4]), dict(frames=[1, 5]), dict(frames=[2, 0]),
                       dict(context=-2), dict(region=[1, 2, 20, 12]), dict(margin=True),
                       dict(crop=[0, 1]), dict(display=[2, 3]), dict(regoin=[1, 2, 3, 4])]:
            shot = dict(source='run', frames=[1, 4])
            shot.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                list(AUDIT['occurrences']({'shots': [shot]}, (20, 24, 5), False))

    def test_story_requires_a_benefit_and_a_result_before_any_call(self):
        for change in [dict(anchor=' '), dict(change_frame=-1), dict(call_frame=5),
                       dict(payoff_frame=4), dict(payoff_frame=3, call_frame=2)]:
            with self.assertRaises(ValueError):
                AUDIT['story_windows'](dict(story(), **change), 5)
        self.assertEqual(len(AUDIT['story_windows'](dict(story(), call_frame=None), 5)), 3)

    def test_each_distinct_value_is_visible_before_the_call(self):
        markers = AUDIT['story_windows'](dict(story(), value_frames=[1, 2, 3]), 5)
        self.assertEqual(sorted(row['frames'][0] for row in markers), list(range(5)))
        for values in [None, [], [2], [3, 4], [2, 2, 3], [3, 1], [True, 3], [3, 5]]:
            with self.assertRaises(ValueError):
                AUDIT['story_windows'](dict(story(), value_frames=values), 5)
        with self.assertRaises(ValueError):
            AUDIT['review_row']({}, dict(decision='pass', notes='clear', frames=[1, 1]))

    def test_enlargement_and_accepted_defect_have_distinct_evidence(self):
        row = AUDIT['sampling'](dict(crop=[585, 1041], display=[1080, 1920]))
        self.assertAlmostEqual(row['scale'], 1.8462)
        review = dict(decision='accepted', notes='Blur on the hand')
        self.assertEqual(AUDIT['review_row'](row, review)['decision'], 'pending')
        review.update(quality='Source motion blur persists')
        self.assertEqual(AUDIT['review_row'](row, review)['decision'], 'pending')
        review.update(user_approval='Owner explicitly accepted hand blur')
        self.assertEqual(AUDIT['review_row'](row, review)['decision'], 'accepted')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs ffmpeg and ffprobe')
class Evidence(unittest.TestCase):
    """Exercise the real decoder and the delivery entry point."""

    def setUp(self):
        """Only frame two has a white mark across the middle of the image."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.video = base / 'silent clip.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=32x32:r=5:d=1',
                        '-vf', "drawbox=x=13:y=14:w=6:h=4:color=white:t=fill:enable='eq(n,2)'",
                        '-c:v', 'ffv1', str(self.video)], check=True)
        self.folder = base / 'audit'
        self.path = self.folder / 'review.json'
        self.plan = base / 'plan.json'
        self.shot = dict(source='loop', frames=[1, 3], region=[11, 10, 9, 11], margin=1)
        self.plan.write_text(json.dumps(dict(shots=[self.shot, self.shot], story=story())))
        self.args = [str(self.video), '--visual-plan', str(self.plan), '--evidence', str(self.folder), '--json']
        self.assertEqual(self.run_check('--prepare-visual')[1]['visual']['status'], 'pending')
        self.data = json.loads(self.path.read_text())

    def run_check(self, *options):
        """Read the actual command report and exit status."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = CHECK['main'](self.args + list(options))
        return status, json.loads(out.getvalue())

    def test_single_frame_mark_survives_a_crop_across_the_centre(self):
        pictures = sorted((self.folder / '001').glob('*.png'))
        self.assertEqual([int(p.stem) for p in pictures], list(range(5)))
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(pictures[2]),
                                       '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
        self.assertEqual(len(raw), 11 * 13)
        self.assertGreater(min(raw[6 * 11 + 5], raw[7 * 11 + 5]), 240)
        self.assertEqual(pictures[1].read_bytes(), pictures[3].read_bytes())
        self.assertNotEqual(pictures[1].read_bytes(), pictures[2].read_bytes())
        self.assertEqual(self.run_check('--prepare-visual')[0], 1)

    def joined(self, *changes):
        """A white flash at decoded frame 15 of two clips joined by stream copy."""
        base = self.plan.parent
        for name, count, options in (('a', 10, []), ('b', 30, list(changes))):
            size = ['-s', '64x64'] if '-s' not in options else []
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=blue:s=64x64:r=30',
                            '-frames:v', str(count), '-vf', "drawbox=color=white:t=fill:enable='eq(n,5)'",
                            '-c:v', 'libx264', '-bf', '0', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
                            *size, *options, str(base / f'{name}.ts')], check=True)
        (base / 'list').write_text('file a.ts\nfile b.ts\n')
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'concat', '-i', str(base / 'list'), '-c', 'copy',
                        str(base / 'joined.mkv')], check=True)
        self.plan.write_text(json.dumps(dict(shots=[dict(source='x', frames=[14, 16], context=0)])))
        self.args = [str(base / 'joined.mkv'), '--visual-plan', str(self.plan), '--visual-only',
                     '--evidence', str(base / 'joined')]
        return self.run_check('--prepare-visual')[1]['visual'], base / 'joined/001'

    def brightness(self, picture):
        """The mean grey of one picture."""
        return subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(picture), '-vf', 'scale=1:1',
                                        '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])[0]

    def test_numbers_stay_with_the_decoder_when_a_join_changes_the_colour_tags(self):
        visual, folder = self.joined('-colorspace', 'smpte170m')
        self.assertEqual(visual['status'], 'pending')
        self.assertGreater(self.brightness(folder / '00000015.png'), 240)
        self.assertLess(self.brightness(folder / '00000014.png'), 100)

    def test_a_join_that_changes_the_frame_size_is_refused(self):
        visual, _ = self.joined('-s', '128x128')
        self.assertEqual(visual['status'], 'invalid')
        self.assertIn('frame size changes', visual['error'])

    def test_empty_visual_arguments_are_refused_instead_of_skipping_the_review(self):
        for options in (['--visual-plan', '', '--evidence', ''], ['--visual-plan', ''], ['--evidence', '']):
            with self.subTest(options=options), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as stop:
                    CHECK['main']([str(self.video), *options])
                self.assertEqual(stop.exception.code, 2)

    def test_unreviewed_repeat_blocks_and_visual_pass_cannot_override_technical_failure(self):
        for entry in self.data['reviews']:
            entry.update(decision='pass', notes='White mark in the centre')
        repeated = self.data['reviews'][1]
        for decision, status in [('pending', 1), ('fail', 1), ('pass', 0)]:
            repeated['decision'] = decision
            self.path.write_text(json.dumps(self.data))
            self.assertEqual(self.run_check('--visual-only')[0], status)
        status, report = self.run_check()
        self.assertEqual((status, report['visual']['status']), (1, 'reviewed'))
        self.assertTrue(any(not row['ok'] for row in report['checks']))

    def test_rejects_missing_review_and_stale_media_plan_or_images(self):
        for entry in self.data['reviews']:
            entry.update(decision='pass', notes='White mark in the centre')
        self.path.write_text(json.dumps(self.data))
        self.assertEqual(self.run_check('--visual-only')[0], 0)
        picture = self.folder / '001/00000002.png'
        altered = [(self.plan, json.dumps(dict(shots=[self.shot], story=story())).encode()),
                   (self.video, self.video.read_bytes() + b'changed'),
                   (self.path, json.dumps(dict(self.data, reviews=[])).encode()),
                   (picture, b'wrong image'), (picture, None)]
        for path, content in altered:
            original = path.read_bytes()
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
            self.assertEqual(self.run_check('--visual-only')[1]['visual']['status'], 'invalid')
            path.write_bytes(original)
