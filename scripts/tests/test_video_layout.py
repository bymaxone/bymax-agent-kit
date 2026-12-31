"""Gate layer: the layout helper of the bymax-video skills places a cut-out by what it shows
and refuses a scene whose elements of different kinds overlap or crowd, and the script check refuses a list on
screen that the voice skips.
"""
import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'plugins/bymax-video/scripts'
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))
PANEL = {'name': 'card', 'kind': 'panel', 'box': [70, 412, 940, 560]}


def module(name):
    """Import a hyphenated script file as a module."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), SCRIPTS / f'{name}.py')
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


layout = module('video-layout')
screenplay = module('video-script')


def item(name, kind, box, rotate=0):
    """One element of a scene as the layout file holds it."""
    return {'name': name, 'kind': kind, 'box': box, 'rotate': rotate}


def film(*boxes, band=(269, 1248)):
    """A layout file with one scene."""
    return {'band': list(band), 'scenes': [{'name': 'week', 'boxes': list(boxes)}]}


def answers(size, report, code=0):
    """A runner that answers ffprobe with a size and ffmpeg with a bbox report."""
    def runner(command, **_):
        if command[0] == 'ffprobe':
            return types.SimpleNamespace(returncode=code, stdout=size, stderr='')
        return types.SimpleNamespace(returncode=0, stdout='', stderr=report)
    return runner


class GroundTests(unittest.TestCase):
    """A subject may touch the one panel it names as its ground, and only with its feet."""

    PHONE = {'name': 'phone', 'kind': 'panel', 'box': [164, 774, 752, 400]}

    def standing(self, bottom, **extra):
        """A mascot 300 px tall whose feet are at `bottom`."""
        return {**item('turtle', 'subject', [690, bottom - 300, 245, 300]), **extra}

    def test_a_subject_stands_on_the_panel_it_names(self):
        """Scenario: a mascot on the top edge of a phone. Rule: the contact with its named ground is allowed."""
        self.assertTrue(layout.check(film(self.PHONE, self.standing(780, stands_on='phone')))['ok'])

    def test_the_contact_needs_to_be_named(self):
        """Scenario: the same picture without `stands_on`. Rule: an unexplained contact is still refused."""
        self.assertFalse(layout.check(film(self.PHONE, self.standing(780)))['ok'])

    def test_a_named_ground_does_not_excuse_covering_it(self):
        """Scenario: the mascot sunk 120 px into the phone. Rule: only the feet may meet the ground."""
        self.assertFalse(layout.check(film(self.PHONE, self.standing(894, stands_on='phone')))['ok'])

    def test_a_subject_beside_the_panel_does_not_stand_on_it(self):
        """Scenario: the feet level with the edge, wholly beside the phone or with only a corner over it. Rule: the middle of the subject is over its ground."""
        for left in (921, 906, -86, -71):
            with self.subTest(left=left):
                beside = {**self.standing(780, stands_on='phone'), 'box': [left, 480, 245, 300]}
                self.assertFalse(layout.check(film(self.PHONE, beside))['ok'])

    def test_only_a_panel_is_a_ground(self):
        """Scenario: the mascot names the captions as its ground. Rule: captions keep their gap from every subject."""
        captions = item('words', 'captions', [164, 774, 752, 200])
        self.assertFalse(layout.check(film(captions, self.standing(780, stands_on='words')))['ok'])

    def test_feet_on_a_panel_it_did_not_name_are_refused(self):
        """Scenario: the mascot names a title and its feet meet the phone. Rule: the contact is allowed with the named panel only."""
        title = item('title', 'panel', [76, 200, 900, 100])
        self.assertFalse(layout.check(film(self.PHONE, title, self.standing(780, stands_on='title')))['ok'])

    def test_another_panel_is_not_the_ground(self):
        """Scenario: the mascot names the phone and crowds a title. Rule: every other element keeps its gap."""
        title = item('title', 'panel', [76, 300, 900, 176])
        self.assertFalse(layout.check(film(self.PHONE, title, self.standing(780, stands_on='phone')))['ok'])


class VisibleBoxTests(unittest.TestCase):
    """`box` reports what a cut-out shows over all its frames, not the size of its file."""

    def test_the_box_holds_every_frame_of_a_moving_subject(self):
        """Scenario: a runner whose arm reaches further in one frame. Rule: the box is the union of the frames."""
        report = 'x1:100 x2:500 y1:340 y2:950 w:401\nx1:57 x2:592 y1:337 y2:953 w:536\n'
        found = layout.measure('cat.webm', answers('720,1280\n', report))
        self.assertEqual(found, {'size': [720, 1280], 'box': [57, 337, 592, 953]})

    def test_a_webm_is_decoded_with_the_decoder_that_keeps_its_alpha(self):
        """Scenario: a VP9 clip with alpha. Rule: the native decoder drops the alpha plane, so libvpx is asked for."""
        self.assertIn('libvpx-vp9', layout.box_command('cat.webm'))
        self.assertNotIn('libvpx-vp9', layout.box_command('cat.png'))

    def test_a_picture_with_nothing_visible_is_refused(self):
        """Scenario: a file with no alpha plane. Rule: no box is invented for it."""
        with self.assertRaises(ValueError):
            layout.measure('flat.png', answers('720,1280\n', 'no box here'))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(layout.main(['box', 'flat.png'], runner=answers('720,1280\n', '')), 2)

    @unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
    def test_ffmpeg_reports_the_box_of_a_real_transparent_image(self):
        """Scenario: a 200 px square drawn at (60, 40) of a transparent 400 by 300 image. Rule: the box is that square."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'square.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black@0:s=400x300,format=rgba',
                            '-vf', 'drawbox=x=60:y=40:w=200:h=200:color=red@1:t=fill:replace=1', '-frames:v', '1', str(path)],
                           check=True)
            found = layout.measure(path)
        self.assertEqual(found['size'], [400, 300])
        left, top, right, bottom = found['box']
        self.assertTrue(abs(left - 60) <= 2 and abs(top - 40) <= 2 and abs(right - 260) <= 2 and abs(bottom - 240) <= 2,
                        found)


class FitTests(unittest.TestCase):
    """`fit` puts the visible part in the lane; the file's own box goes wherever that takes it."""

    def test_the_visible_part_fills_the_lane_and_stands_on_its_floor(self):
        """Scenario: a mascot of 535 by 616 px inside a 720 by 1280 clip, lane 830 to 1420. Rule: the mascot, not the clip, spans the lane."""
        found = layout.fit([720, 1280], [57, 337, 592, 953], [830, 1420], 810)
        left, top, width, height = found['visible']
        self.assertEqual((top, top + height), (830, 1420))
        self.assertAlmostEqual(left + width / 2, 810, delta=1)
        self.assertLess(found['element'][1], 830)

    def test_a_width_limit_makes_the_subject_smaller_and_keeps_it_on_the_floor(self):
        """Scenario: half a split screen is 500 px wide. Rule: the subject shrinks to fit and still stands on the lane's floor."""
        found = layout.fit([780, 810], [39, 61, 725, 756], [830, 1420], 270, max_width=500)
        left, top, width, height = found['visible']
        self.assertLessEqual(width, 500)
        self.assertEqual(top + height, 1420)
        self.assertGreater(top, 830)

    def test_an_empty_lane_is_refused(self):
        """Scenario: the lane's bottom is above its top. Rule: no placement is printed."""
        with contextlib.redirect_stderr(io.StringIO()):
            status = layout.main(['fit', '--size', '720x1280', '--box', '57,337,592,953', '--lane', '900,800',
                                  '--centre-x', '540'])
        self.assertEqual(status, 2)


class LayoutCheckTests(unittest.TestCase):
    """`check` refuses what a person had to ask to be fixed: a covered mascot, a crowded mark, a mark above the band."""

    def test_a_scene_with_room_between_everything_holds(self):
        """Scenario: mark, progress bar, panel, mascot and captions each in its own lane. Rule: the layout passes."""
        found = layout.check(film(item('mark', 'chrome', [375, 270, 330, 76]), item('progress', 'chrome', [120, 362, 840, 9]),
                                  item('panel', 'panel', [70, 412, 940, 560]), item('cat', 'subject', [595, 985, 378, 435]),
                                  item('captions', 'captions', [190, 1435, 700, 110])))
        self.assertEqual(found, {'ok': True, 'scenes': 1, 'failures': []})

    def test_a_panel_over_a_mascot_fails_by_name(self):
        """Scenario: a glass panel ends 60 px below the mascot's ears. Rule: a subject is never covered."""
        found = layout.check(film(item('panel', 'panel', [70, 290, 940, 700]), item('cat', 'subject', [600, 930, 400, 460])))
        self.assertFalse(found['ok'])
        self.assertIn('week: panel and cat overlap by 60 px', found['failures'])

    def test_a_caption_on_a_mascots_feet_fails(self):
        """Scenario: the captions start above the mascot's shoes. Rule: captions and a subject keep apart."""
        found = layout.check(film(item('cat', 'subject', [600, 900, 400, 560]), item('captions', 'captions', [190, 1435, 700, 110])))
        self.assertTrue(any('cat and captions overlap' in failure for failure in found['failures']))

    def test_a_panel_close_to_the_progress_bar_fails_and_names_the_room_to_leave(self):
        """Scenario: a panel starts 21 px under the progress bar. Rule: the standing marks keep 40 px clear."""
        found = layout.check(film(item('progress', 'chrome', [120, 362, 840, 9]), item('panel', 'panel', [70, 392, 940, 560])))
        self.assertEqual(found['failures'], ['week: progress sits 21 px from panel; leave 40 px'])

    def test_a_tilt_is_measured_at_its_widest(self):
        """Scenario: a box 69 px under the bar that enters tilted by 8 degrees. Rule: the tilted corners count, so it crowds the bar."""
        upright = film(item('progress', 'chrome', [120, 362, 840, 9]), item('stamp', 'panel', [110, 440, 860, 400]))
        tilted = film(item('progress', 'chrome', [120, 362, 840, 9]), item('stamp', 'panel', [110, 440, 860, 400], rotate=8))
        self.assertTrue(layout.check(upright)['ok'])
        self.assertFalse(layout.check(tilted)['ok'])

    def test_a_turn_is_measured_over_every_angle_it_passes(self):
        """Scenario: a panel 69 px under the bar that turns by 180 degrees. Rule: the widest reach on the way counts, not the last angle."""
        bar = item('progress', 'chrome', [120, 362, 840, 9])
        found = layout.check(film(bar, item('panel', 'panel', [70, 440, 940, 200], rotate=180)))
        self.assertEqual(found['failures'], ['week: progress and panel overlap by 312 px'])
        reach = math.hypot(940, 200)
        for turn in (85, 90, 180, 270, -180):
            left, top, right, bottom = layout.bounds(item('panel', 'panel', [70, 440, 940, 200], rotate=turn))
            self.assertAlmostEqual(right - left, reach, msg=turn)
            self.assertAlmostEqual(bottom - top, reach, msg=turn)

    def test_a_small_tilt_is_not_measured_as_a_full_turn(self):
        """Scenario: a panel tilted by 8 degrees. Rule: a tilt short of the widest reach is measured at that tilt, so a layout with room still passes."""
        left, top, right, bottom = layout.bounds(item('panel', 'panel', [70, 440, 940, 200], rotate=8))
        self.assertAlmostEqual(bottom - top, 940 * math.sin(math.radians(8)) + 200 * math.cos(math.radians(8)))
        self.assertLess(right - left, math.hypot(940, 200))

    def test_a_mark_above_the_clear_band_fails(self):
        """Scenario: the progress bar at 222 px on Reels. Rule: what stays through the film sits inside the band."""
        found = layout.check(film(item('progress', 'chrome', [120, 222, 840, 9])))
        self.assertEqual(found['failures'], ['week: progress starts at 222 px, above the clear band at 269 px'])

    def test_two_cards_may_touch_and_two_marks_may_sit_close(self):
        """Scenario: stacked cards 16 px apart, the bar 16 px under the mark. Rule: the gap rule is between kinds, not inside one."""
        found = layout.check(film(item('mark', 'chrome', [375, 270, 330, 76]), item('progress', 'chrome', [120, 362, 840, 9]),
                                  item('card one', 'panel', [584, 420, 416, 214]), item('card two', 'panel', [584, 650, 416, 214])))
        self.assertTrue(found['ok'], found['failures'])

    def test_an_element_the_check_cannot_read_fails_instead_of_passing(self):
        """Scenario: a box with three numbers, a kind nobody defined. Rule: an unreadable element is a failure, never a skip."""
        for broken in (item('cat', 'subject', [1, 2, 3]), item('cat', 'hero', [1, 2, 3, 4]), {'kind': 'panel', 'box': [1, 2, 3, 4]}):
            with self.subTest(broken=broken):
                self.assertFalse(layout.check(film(broken))['ok'])
        self.assertFalse(layout.check({'scenes': []})['ok'])

    def test_two_cards_on_the_same_place_fail(self):
        """Scenario: two panels drawn over each other. Rule: two panels may touch and may not overlap."""
        found = layout.check(film({'name': 'a', 'kind': 'panel', 'box': [70, 412, 940, 300]},
                                  {'name': 'b', 'kind': 'panel', 'box': [70, 600, 940, 300]}))
        self.assertEqual(found['failures'], ['week: a and b overlap by 112 px'])

    def test_a_scene_whose_boxes_cannot_be_read_fails(self):
        """Scenario: a misspelled key, a box that is a number, no boxes at all. Rule: a scene with nothing readable is never a pass."""
        for scene in ({'name': 'week', 'boxs': [PANEL]}, {'name': 'week', 'boxes': [5]}, {'name': 'week', 'boxes': None},
                      {'name': 'week', 'boxes': []}):
            found = layout.check({'band': [269, 1248], 'scenes': [scene]})
            self.assertEqual(found['failures'], ['week: a scene needs a list of boxes, each an object'], scene)

    def test_a_layout_without_a_readable_band_fails(self):
        """Scenario: the band left out, or written as text. Rule: the clear-band check is never skipped in silence."""
        for band in (None, ['269', 1248], [269], [1248, 269]):
            found = layout.check({'band': band, 'scenes': [{'name': 'week', 'boxes': [PANEL]}]})
            self.assertEqual(found['failures'], ['band must be the top and the bottom of the clear band, in px'], band)

    def test_a_half_turn_and_a_size_below_zero_do_not_hide_a_covered_mascot(self):
        """Scenario: a panel over the mascot with rotate 180, then with a negative size, then a tilt as text. Rule: none passes."""
        cat = {'name': 'cat', 'kind': 'subject', 'box': [300, 600, 100, 100]}
        turned = layout.check(film({'name': 'card', 'kind': 'panel', 'box': [70, 412, 940, 560], 'rotate': 180}, cat))
        self.assertEqual(turned['failures'], ['week: card and cat overlap by 407 px'])
        for card in ({'name': 'card', 'kind': 'panel', 'box': [1010, 972, -940, -560]},
                     {'name': 'card', 'kind': 'panel', 'box': [70, 412, 940, 560], 'rotate': '8'}):
            self.assertFalse(layout.check(film(card, cat))['ok'], card)

    def test_a_number_that_cannot_be_compared_never_passes_a_covered_mascot(self):
        """Scenario: NaN or infinity as a coordinate, a size, a tilt or an edge of the band. Rule: a value that is not finite is refused."""
        cat = {'name': 'cat', 'kind': 'subject', 'box': [300, 600, 100, 100]}
        for token in ('NaN', 'Infinity', '-Infinity', '1e999'):
            for card in ('{"name": "card", "kind": "panel", "box": [%s, 412, 940, 560]}' % token,
                         '{"name": "card", "kind": "panel", "box": [70, 412, %s, 560]}' % token,
                         '{"name": "card", "kind": "panel", "box": [70, 412, 940, 560], "rotate": %s}' % token):
                self.assertFalse(layout.check(film(json.loads(card), cat))['ok'], card)
            for band in ('[%s, 1248]' % token, '[269, %s]' % token):
                found = layout.check({'band': json.loads(band), 'scenes': [{'name': 'week', 'boxes': [PANEL, cat]}]})
                self.assertEqual(found['failures'], ['band must be the top and the bottom of the clear band, in px'], band)

    def test_a_number_no_frame_can_hold_is_refused_without_a_crash(self):
        """Scenario: a huge integer and 1.7e308 as a coordinate, a tilt, an edge of the band or a gap. Rule: the check answers with a failure."""
        cat = {'name': 'cat', 'kind': 'subject', 'box': [300, 600, 100, 100]}
        for huge in (10 ** 400, -10 ** 400, 1.7e308, 100001):
            for card in (PANEL | {'box': [huge, 412, 940, 560]}, PANEL | {'box': [70, 412, 940, 560], 'rotate': huge}):
                self.assertFalse(layout.check(film(card, cat))['ok'], card)
            found = layout.check({'band': [269, huge], 'scenes': [{'name': 'week', 'boxes': [PANEL]}]})
            self.assertEqual(found['failures'], ['band must be the top and the bottom of the clear band, in px'], huge)
            for gaps in ((huge, 12), (40, huge), (float('nan'), 12), (-1, 12)):
                self.assertEqual(layout.check(film(PANEL), *gaps)['failures'], ['a gap is a number of px, zero or more'], gaps)

    def test_a_width_limit_of_zero_or_less_is_refused(self):
        """Scenario: `fit` with a negative width limit. Rule: it exits 2 and prints no placement of negative size."""
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            status = layout.main(['fit', '--size', '720x1280', '--box', '57,337,592,953', '--lane', '830,1420', '--centre-x', '810',
                                  '--max-width=-200'])
        self.assertEqual((status, out.getvalue()), (2, ''))

    def test_a_gap_or_a_placement_given_as_nan_infinity_or_below_zero_is_refused_by_the_command(self):
        """Scenario: `--chrome-gap nan` over a crowded mark, a negative gap, NaN in what `fit` is given. Rule: the command exits 2 and measures nothing."""
        with tempfile.TemporaryDirectory() as folder:
            crowded = Path(folder) / 'layout.json'
            crowded.write_text(json.dumps(film(item('progress', 'chrome', [120, 362, 840, 9]), PANEL | {'box': [70, 392, 940, 560]})))
            calls = [['check', str(crowded), '--chrome-gap', 'nan'], ['check', str(crowded), '--chrome-gap', '-50'],
                     ['check', str(crowded), '--subject-gap', 'inf'],
                     ['fit', '--size', '720x1280', '--box', 'nan,337,592,953', '--lane', '830,1420', '--centre-x', '810'],
                     ['fit', '--size', '720x1280', '--box', '57,337,592,953', '--lane', '830,1420', '--centre-x', 'nan'],
                     ['fit', '--size', '720x1280', '--box', '57,337,592,953', '--lane', '830,1420', '--centre-x', '810',
                      '--max-width', 'inf']]
            for call in calls:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as refused:
                        layout.main(call)
                self.assertEqual(refused.exception.code, 2, call)

    def test_the_command_exits_one_on_a_failure_and_two_on_a_file_it_cannot_read(self):
        """Scenario: a layout that fails, then a file that is not JSON. Rule: the exit code tells a bad layout from a bad file."""
        with tempfile.TemporaryDirectory() as folder:
            bad, junk = Path(folder) / 'layout.json', Path(folder) / 'junk.json'
            bad.write_text(json.dumps(film(item('progress', 'chrome', [120, 222, 840, 9]))))
            junk.write_text('not json')
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(layout.main(['check', str(bad)]), 1)
                self.assertEqual(layout.main(['check', str(junk)]), 2)
        self.assertIn('FAIL  week: progress starts at 222 px', out.getvalue())


class SpokenListTests(unittest.TestCase):
    """A list drawn on screen is spoken whole: a viewer hears a skipped item as a mistake."""

    def script(self, spoken, entries):
        """A reel whose second beat draws a list."""
        return {'format': 'reel', 'rate': 2.5, 'claims': [], 'beats': [
            {'kind': 'hook', 'spoken': 'Not every run makes you faster.', 'on_screen': 'NOT EVERY RUN'},
            {'kind': 'value', 'spoken': spoken, 'on_screen': 'THE WEEK', 'list': entries},
            {'kind': 'call', 'spoken': 'Save this.', 'on_screen': 'SAVE'}]}

    def test_a_week_of_seven_bars_with_three_days_spoken_is_refused(self):
        """Scenario: seven days on screen, the voice names Tuesday, Wednesday and Sunday. Rule: each unspoken day fails by name."""
        days = [('MON', ''), ('TUE', 'tuesday'), ('WED', 'wednesday'), ('THU', ''), ('FRI', ''), ('SAT', ''), ('SUN', 'sunday')]
        found = screenplay.check(self.script('Tuesday, intervals. Wednesday, easy. Sunday, long run.',
                                             [{'shown': shown, 'spoken': word} for shown, word in days]))
        self.assertFalse(found['ok'])
        self.assertEqual(sum('the voice never names it' in failure for failure in found['failures']), 4)
        self.assertIn('beat 2: the screen lists "FRI" and the voice never names it', found['failures'])

    def test_a_word_promised_for_an_item_and_missing_from_the_line_is_refused(self):
        """Scenario: the list says Friday is spoken and the line was cut. Rule: the entry is checked against the spoken line."""
        found = screenplay.check(self.script('Tuesday, intervals.', [{'shown': 'TUE', 'spoken': 'Tuesday'},
                                                                      {'shown': 'FRI', 'spoken': 'friday'}]))
        self.assertEqual([failure for failure in found['failures'] if 'FRI' in failure],
                         ['beat 2: "FRI" is to be spoken as "friday" and the spoken line does not say it'])

    def test_a_list_spoken_whole_and_a_beat_without_a_list_both_hold(self):
        """Scenario: every item named, in any case; and a script with no list. Rule: neither is refused."""
        whole = self.script('Tuesday, intervals. Friday, steady.', [{'shown': 'TUE', 'spoken': 'TUESDAY'},
                                                                     {'shown': 'FRI', 'spoken': 'friday'}])
        self.assertTrue(screenplay.check(whole)['ok'])
        plain = self.script('Rest lets the body absorb the work.', [])
        del plain['beats'][1]['list']
        self.assertTrue(screenplay.check(plain)['ok'])

    def test_a_word_inside_another_word_does_not_count_as_spoken(self):
        """Scenario: Monday is to be spoken as "on" and the line says "Sunday long". Rule: an item is named by whole words."""
        found = screenplay.check(self.script('Sunday long.', [{'shown': 'SUN', 'spoken': 'sunday'}, {'shown': 'MON', 'spoken': 'on'}]))
        self.assertEqual(found['failures'], ['beat 2: "MON" is to be spoken as "on" and the spoken line does not say it'])

    def test_a_list_that_is_not_a_list_of_entries_is_refused(self):
        """Scenario: `list` written as a count. Rule: a field the check cannot read fails instead of passing."""
        found = screenplay.check(self.script('Tuesday.', 7))
        self.assertTrue(any('list must be the items on screen' in failure for failure in found['failures']))


class QuestionTests(unittest.TestCase):
    """A question opened in the viewer's head is answered, and the film is not left with nothing to wait for."""

    def script(self, middle):
        """A reel: a hook, the beats under test, a call."""
        return {'format': 'reel', 'rate': 2.5, 'claims': [], 'beats': [
            {'kind': 'hook', 'spoken': 'Not every run makes you faster.', 'on_screen': 'NOT EVERY RUN',
             'opens': 'which run does'}] + middle + [{'kind': 'call', 'spoken': 'Save this.', 'on_screen': 'SAVE'}]}

    def test_a_question_no_later_beat_answers_is_refused(self):
        """Scenario: the hook opens a question and the film ends. Rule: a promise never paid fails by name."""
        found = screenplay.check(self.script([{'kind': 'value', 'spoken': 'Rest matters.', 'on_screen': 'REST'}]))
        self.assertEqual(found['failures'], ['beat 1 opens "which run does" and no later beat answers it'])

    def test_an_answer_to_a_question_nobody_opened_is_refused(self):
        """Scenario: a beat closes a question under another name. Rule: both the orphan answer and the open question fail."""
        found = screenplay.check(self.script([{'kind': 'value', 'spoken': 'The slow one.', 'on_screen': 'SLOW',
                                               'closes': 'which one'}]))
        self.assertEqual(found['failures'], ['beat 2 answers "which one" and no earlier beat opened it',
                                             'beat 1 opens "which run does" and no later beat answers it'])

    def test_a_question_opened_and_answered_in_one_beat_is_refused(self):
        """Scenario: one beat names the same question in both fields. Rule: an answer needs an earlier beat, or nobody waited."""
        found = screenplay.check(self.script([
            {'kind': 'value', 'spoken': 'The slow one.', 'on_screen': 'SLOW', 'closes': 'which run does'},
            {'kind': 'value', 'spoken': 'Why? It builds.', 'on_screen': 'WHY', 'opens': 'why', 'closes': 'why'}]))
        self.assertEqual(found['failures'], ['beat 3 answers "why" and no earlier beat opened it',
                                             'beat 3 opens "why" and no later beat answers it'])

    def test_a_chain_that_opens_the_next_before_closing_the_last_holds_without_a_warning(self):
        """Scenario: each beat answers one question after opening another. Rule: nothing fails and no stretch is idle."""
        long_line = ' '.join(['word'] * 20)
        found = screenplay.check(self.script([
            {'kind': 'value', 'spoken': long_line, 'on_screen': 'A', 'opens': 'and the fast one', 'closes': 'Which run does'},
            {'kind': 'value', 'spoken': long_line, 'on_screen': 'B', 'closes': ['and the fast one']}]))
        self.assertTrue(found['ok'])
        self.assertEqual(found['warnings'], [])

    def test_a_stretch_with_nothing_open_is_reported_and_does_not_fail(self):
        """Scenario: the only question is answered at once and a beat of 8 s follows. Rule: the idle stretch is a LOOK line."""
        long_line = ' '.join(['word'] * 20)
        found = screenplay.check(self.script([
            {'kind': 'value', 'spoken': long_line, 'on_screen': 'A', 'closes': 'which run does'},
            {'kind': 'value', 'spoken': long_line, 'on_screen': 'B'}]))
        self.assertTrue(found['ok'])
        self.assertEqual(found['warnings'], ['no question is open from beat 3 to beat 3 (8.0 s): '
                                             'over 6 s with nothing to wait for in a reel'])

    def test_a_script_that_names_no_question_is_left_alone(self):
        """Scenario: a script written before the fields existed. Rule: it gets neither a failure nor a warning."""
        plain = self.script([{'kind': 'value', 'spoken': ' '.join(['word'] * 40), 'on_screen': 'A'}])
        del plain['beats'][0]['opens']
        found = screenplay.check(plain)
        self.assertTrue(found['ok'])
        self.assertEqual(found['warnings'], [])

    def test_a_question_written_as_a_number_is_refused(self):
        """Scenario: `opens` holds a count. Rule: a field the check cannot read fails instead of passing."""
        found = screenplay.check(self.script([{'kind': 'value', 'spoken': 'Rest.', 'on_screen': 'REST', 'opens': 2,
                                               'closes': 'which run does'}]))
        self.assertEqual(found['failures'], ['beat 2: opens and closes name questions, as a line or a list of lines'])


if __name__ == '__main__':
    unittest.main()
