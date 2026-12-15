"""Gate layer: the clips helper offers only runs of whole sentences, ranked by what it can measure, and cuts
only an approved list; the lesson helper cuts a still pause and speeds up a moving one, refuses a plan, a zoom
list or a chapter list a renderer or a video page would mishandle, and refuses a subtitle cue too long to read.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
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


clips = module('video-clips')
lesson = module('video-lesson')
words_helper = module('video-words')


def sentence(start, texts, step=0.35, last='.'):
    """Timed words of one sentence spoken at a steady pace; the last carries the sentence end."""
    words = []
    for index, text in enumerate(texts):
        begin = start + index * step
        words.append({'text': text, 'start': round(begin, 3), 'end': round(begin + step - 0.05, 3),
                      'sentence_end': index == len(texts) - 1})
    if last == '?':
        words[-1]['text'] += '?'
    return words


def quiet(function, *args):
    """Run a main function with its output swallowed and return its status."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args)


class ClipCandidateTests(unittest.TestCase):
    """`candidates` offers runs of whole sentences that fit the length, best measured first, never overlapping."""

    def test_a_run_always_starts_and_ends_on_a_sentence(self):
        """Scenario: three sentences. Rule: every candidate starts on a sentence's first word and ends on a last word."""
        words = (sentence(0, ['WHY', 'DOES', 'IT', 'FAIL'], last='?') + sentence(2, ['BECAUSE', 'OF', 'CACHE'])
                 + sentence(4, ['FIX', 'IT', 'NOW']))
        starts = {w['start'] for w in words if words.index(w) == 0 or words[words.index(w) - 1]['sentence_end']}
        ends = {w['end'] for w in words if w['sentence_end']}
        for candidate in clips.shortlist(words, 1.0, 10.0, 10):
            self.assertIn(candidate['start'], starts)
            self.assertIn(candidate['end'], ends)

    def test_a_question_that_does_not_lean_on_before_outranks_a_connective_opening(self):
        """Scenario: one run opens on a question, another on "ENTÃO". Rule: hook and opening raise the score."""
        words = (sentence(0, ['ENTÃO', 'ISSO', 'FUNCIONA', 'ASSIM', 'MESMO', 'AQUI']) + sentence(10, ['COMO', 'VOCÊ', 'FAZ', 'ISSO', 'RÁPIDO', 'HOJE'], last='?'))
        ranked = clips.shortlist(words, 1.0, 3.0, 2)
        self.assertEqual(ranked[0]['start'], 10)
        self.assertEqual(ranked[0]['parts']['hook'], 1.0)
        self.assertEqual(ranked[1]['parts']['open'], 0.0)
        self.assertTrue(any('ENTÃO' in reason for reason in ranked[1]['reasons']))

    def test_a_long_pause_inside_a_run_lowers_its_score(self):
        """Scenario: the same words, one run with a 1.65 s pause. Rule: a pause past 0.8 s costs points."""
        calm = sentence(0, ['A', 'B', 'C'])
        stalled = [dict(w) for w in calm]
        for word in stalled[2:]:
            word['start'] += 1.6
            word['end'] += 1.6
        self.assertGreater(clips.measure([calm])['score'], clips.measure([stalled])['score'])
        self.assertEqual(clips.measure([stalled])['longest_pause'], 1.65)

    def test_candidates_never_overlap_and_ties_go_to_the_earlier_run(self):
        """Scenario: identical sentences one after another. Rule: no two chosen runs share a second; earlier first."""
        words = []
        for index in range(6):
            words += sentence(index * 3, ['UM', 'DOIS', 'TRÊS', 'QUATRO', 'CINCO'])
        chosen = clips.shortlist(words, 1.0, 2.0, 10)
        self.assertEqual([c['start'] for c in chosen], [0, 3, 6, 9, 12, 15])
        for a, b in zip(chosen, chosen[1:]):
            self.assertLessEqual(a['end'], b['start'])

    def test_bounds_that_cannot_hold_a_clip_are_refused(self):
        """Scenario: a maximum below the minimum. Rule: the bounds are refused, not silently swapped."""
        with self.assertRaises(ValueError):
            clips.shortlist(sentence(0, ['A']), 30, 20)

    def test_nothing_that_fits_ends_with_a_refusal(self):
        """Scenario: every sentence is shorter than the minimum. Rule: the command says so and returns 1."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'words.json'
            source.write_text(json.dumps(sentence(0, ['A', 'B'])))
            status = quiet(clips.main, ['candidates', str(source), '--out', str(Path(folder) / 'c.json'), '--min', '20'])
        self.assertEqual(status, 1)

    def test_a_comma_inside_a_sentence_never_starts_or_ends_a_clip(self):
        """Scenario: word timings written by the words helper for a sentence broken by commas, said six times, read
        with bounds that fit one sentence and with bounds only a part of a sentence fits.
        Rule: every candidate starts on the first word after a full stop and ends on a word that closes a sentence,
        never on a word a comma follows, while captions still break at the comma."""
        said = 'Hoje, eu vou mostrar três coisas que mudaram meu app, e você vai usar todas.'.split()
        segments, clock = [], 0.0
        for _ in range(6):
            for raw in said:
                segments.append({'text': ' ' + raw, 'offsets': {'from': int(clock * 1000), 'to': int((clock + 0.3) * 1000)}})
                clock += 0.33
        timed = words_helper.timed_words(segments)
        size = len(said)
        starts = {timed[i]['start'] for i in range(0, len(timed), size)}
        ends = {timed[i]['end'] for i in range(size - 1, len(timed), size)}
        self.assertTrue(timed[0]['sentence_end'])
        self.assertTrue(clips.shortlist(timed, 4.0, 11.0, 6))
        for shortest, longest in ((4.0, 11.0), (5.0, 9.0)):
            for candidate in clips.shortlist(timed, shortest, longest, 6):
                self.assertIn(candidate['start'], starts)
                self.assertIn(candidate['end'], ends)


class ClipCutTests(unittest.TestCase):
    """`cut` writes only an approved list whose every entry is safe to name a file after."""

    def test_an_id_that_could_name_a_path_is_refused(self):
        """Scenario: an id with a slash, a repeated id, an inverted span. Rule: the whole list is refused."""
        problems = clips.approved([{'id': '../x', 'start': 1, 'end': 2}, {'id': 'a', 'start': 1, 'end': 2},
                                   {'id': 'a', 'start': 3, 'end': 2}])
        self.assertTrue(any('../x' in p for p in problems))
        self.assertTrue(any('twice' in p for p in problems))
        self.assertTrue(any('start < end' in p for p in problems))

    def test_an_entry_or_a_time_that_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a clip whose start is the text "1", one whose end is true, and an entry that is not an object.
        Rule: each is named as a problem and the list is refused, rather than the comparison raising."""
        problems = clips.approved([{'id': 'a', 'start': '1', 'end': 2}, {'id': 'b', 'start': 0, 'end': True}, 'c'])
        self.assertEqual(len(problems), 3)

    def test_the_cut_is_padded_and_faded_and_never_starts_before_zero(self):
        """Scenario: a clip at the very start. Rule: the pad never goes below 0 and both ends of the sound fade."""
        command = clips.cut_command('in.mp4', {'id': '1', 'start': 0.02, 'end': 5.0}, '/tmp/out', 0.04, 30)
        self.assertEqual(command[command.index('-ss') + 1], '0.000')
        self.assertIn('afade=t=in', command[command.index('-af') + 1])
        self.assertTrue(command[-1].endswith('clip-1.mp4'))

    def test_a_failed_ffmpeg_ends_with_status_2_and_no_traceback(self):
        """Scenario: ffmpeg fails on a clip. Rule: the command reports it with fixed wording and returns 2."""
        def failing(command, **_):
            raise subprocess.CalledProcessError(1, command)
        with tempfile.TemporaryDirectory() as folder:
            approved = Path(folder) / 'clips.json'
            approved.write_text(json.dumps([{'id': '1', 'start': 1, 'end': 2}]))
            status = quiet(clips.main, ['cut', 'in.mp4', str(approved), '--outdir', folder], failing)
        self.assertEqual(status, 2)


class LessonGapTests(unittest.TestCase):
    """`gaps` proposes a cut for a still pause and a speed-up for a moving one."""

    def test_leading_and_trailing_silence_count_as_gaps(self):
        """Scenario: speech from 5 s to 6 s in a 20 s file. Rule: the stretches before and after are found."""
        words = [{'text': 'OI', 'start': 5.0, 'end': 6.0, 'sentence_end': True}]
        self.assertEqual(lesson.silences(words, 20.0, 3.0), [(0.0, 5.0), (6.0, 20.0)])

    def test_a_still_screen_is_cut_and_a_moving_one_is_sped_up(self):
        """Scenario: two 10 s pauses, one frozen throughout, one frozen for 2 s. Rule: cut the first, speed the second."""
        spans = lesson.frozen_spans('freeze_start: 0\nfreeze_end: 10\nfreeze_start: 20\nfreeze_end: 22\n')
        proposals = lesson.propose([(0.0, 10.0), (20.0, 30.0)], spans, 40.0)
        self.assertEqual(proposals[0]['action'], 'cut')
        self.assertEqual(proposals[1]['action'], 'speed')
        self.assertEqual(proposals[1]['speed'], 5)

    def test_a_freeze_still_open_at_the_end_runs_to_the_end(self):
        """Scenario: freezedetect logs a start with no end. Rule: the span reaches the file's end."""
        spans = lesson.frozen_spans('freeze_start: 30\n')
        self.assertEqual(lesson.overlap(30, 40, spans, 40.0), 10.0)

    def test_without_a_picture_the_proposal_asks_to_look(self):
        """Scenario: no video given. Rule: nothing is decided from silence alone."""
        self.assertEqual(lesson.propose([(0.0, 5.0)], None, 10.0)[0]['action'], 'look')


class LessonCutTests(unittest.TestCase):
    """`cut` renders a plan only when its segments are ordered, separate and at a speed ffmpeg can keep."""

    def test_an_overlapping_or_too_fast_plan_is_refused(self):
        """Scenario: overlap and a speed of 20. Rule: both are named."""
        problems = lesson.plan_problems([{'start': 0, 'end': 10}, {'start': 5, 'end': 12, 'speed': 20}])
        self.assertTrue(any('before the previous' in p for p in problems))
        self.assertTrue(any('speed 20' in p for p in problems))

    def test_a_segment_whose_time_or_speed_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a start given as the text "0", a speed given as "fast", and an entry that is not an object.
        Rule: each is named as a problem rather than the comparison raising."""
        problems = lesson.plan_problems([{'start': '0', 'end': 5}, {'start': 6, 'end': 8, 'speed': 'fast'}, 'x'])
        self.assertEqual(len(problems), 3)

    def test_a_zoom_or_a_chapter_whose_time_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a zoom starting at the text "1", one with the scale "big", an entry that is not an object, and a
        chapter list with a start given as text. Rule: each list is refused with its problems rather than raising."""
        zooms = [{'start': '1', 'end': 3, 'scale': 1.5, 'x': 0.5, 'y': 0.5},
                 {'start': 4, 'end': 6, 'scale': 'big', 'x': 0.5, 'y': 0.5}, 'z']
        self.assertEqual(len(lesson.zoom_problems(zooms, 0.4)), 3)
        chapters = [{'start': 0, 'title': 'A'}, {'start': '20', 'title': 'B'}, {'start': 40, 'title': 'C'}]
        self.assertTrue(lesson.chapter_problems(chapters, 60))

    def test_the_tempo_chain_multiplies_to_the_speed_with_steps_ffmpeg_accepts(self):
        """Scenario: speeds 4 and 6. Rule: every atempo step stays at or below 2 and their product is the speed."""
        for speed in (4, 6):
            factors = [float(step.split('=')[1]) for step in lesson.tempo_chain(speed)]
            self.assertTrue(all(f <= 2.0 for f in factors))
            product = 1.0
            for factor in factors:
                product *= factor
            self.assertAlmostEqual(product, speed)

    def test_a_sped_segment_is_muted_and_a_normal_one_fades(self):
        """Scenario: one normal and one sped segment. Rule: the sped sound is silenced, the normal one faded."""
        graph = lesson.cut_graph([{'start': 0, 'end': 5}, {'start': 5, 'end': 15, 'speed': 4}])
        normal, sped = [part for part in graph.split(';') if part.startswith('[0:a]')]
        self.assertIn('afade', normal)
        self.assertIn('volume=0', sped)
        self.assertIn('setpts=(PTS-STARTPTS)/4', graph)


class LessonZoomTests(unittest.TestCase):
    """`zoom` refuses a list the eased zoom cannot draw."""

    def test_a_zoom_too_short_for_its_ramps_or_out_of_frame_is_refused(self):
        """Scenario: a 0.5 s zoom and a centre at x 1.2. Rule: both are refused before rendering."""
        problems = lesson.zoom_problems([{'start': 1, 'end': 1.5, 'x': 0.5, 'y': 0.5, 'scale': 2},
                                         {'start': 3, 'end': 6, 'x': 1.2, 'y': 0.5, 'scale': 2}], 0.4)
        self.assertTrue(any('shorter' in p for p in problems))
        self.assertTrue(any('centre' in p for p in problems))

    def test_the_filter_supersamples_and_outputs_one_frame_per_input_frame(self):
        """Scenario: one zoom. Rule: the picture is doubled first and zoompan keeps the frame count (d=1)."""
        built = lesson.zoom_filter([{'start': 1, 'end': 4, 'x': 0.3, 'y': 0.7, 'scale': 2}], 1280, 720, '30')
        self.assertTrue(built.startswith('scale=iw*2:ih*2,zoompan='))
        self.assertIn(':d=1:s=1280x720:fps=30', built)


class LessonChapterTests(unittest.TestCase):
    """`chapters` writes only a list a video page reads, and escapes what the metadata file reserves."""

    def test_a_list_a_video_page_would_ignore_is_refused(self):
        """Scenario: two chapters, the first at 5 s, one of 4 s. Rule: count, start at 0 and length are named."""
        problems = lesson.chapter_problems([{'start': 5, 'title': 'A'}, {'start': 9, 'title': 'B'}], 60)
        self.assertTrue(any('at least 3' in p for p in problems))
        self.assertTrue(any('start at 0' in p for p in problems))
        self.assertTrue(any('"A" lasts less' in p for p in problems))

    def test_the_text_and_the_metadata_agree(self):
        """Scenario: three chapters past an hour. Rule: h:mm:ss in the text, milliseconds and escapes in the file."""
        listed = [{'start': 0, 'title': 'Intro'}, {'start': 600, 'title': 'a=b; #1'}, {'start': 3700, 'title': 'End'}]
        self.assertEqual(lesson.chapter_text(listed), '00:00 Intro\n10:00 a=b; #1\n1:01:40 End\n')
        meta = lesson.chapter_meta(listed, 4000)
        self.assertIn('title=a\\=b\\; \\#1', meta)
        self.assertIn('START=3700000\nEND=4000000', meta)


class LessonSubtitleTests(unittest.TestCase):
    """`srt-check` refuses a cue too long to read, and rewraps lines that fit in two."""

    SRT = ('1\n00:00:00,000 --> 00:00:03,000\nthis is a single line that is much longer than forty-two characters\n\n'
           '2\n00:00:02,500 --> 00:00:11,000\ntoo long\n')

    def test_a_long_line_is_rewrapped_and_a_bad_timing_is_still_refused(self):
        """Scenario: a 67-character line and a cue of 8.5 s that overlaps. Rule: the line is fixed, the timing is not."""
        cues = lesson.rewrapped(lesson.parse_srt(self.SRT), 42)
        self.assertEqual(len(cues[0]['lines']), 2)
        problems = lesson.srt_problems(cues, 42)
        self.assertFalse(any(p.startswith('cue 1 ') for p in problems))
        self.assertTrue(any('cue 2 stays' in p for p in problems))
        self.assertTrue(any('before cue 1 ends' in p for p in problems))

    def test_times_round_trip(self):
        """Scenario: a time past an hour. Rule: writing and reading it gives the same seconds."""
        self.assertEqual(lesson.seconds(lesson.srt_time(3723.456)), 3723.456)

    def test_a_block_that_is_not_a_cue_is_unreadable(self):
        """Scenario: a file of plain text. Rule: the command returns 2, never a partial check."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'x.srt'
            source.write_text('just a note\n')
            self.assertEqual(quiet(lesson.main, ['srt-check', str(source)]), 2)


@unittest.skipUnless(HAS_FFMPEG, 'ffmpeg is not installed')
class LessonRenderTests(unittest.TestCase):
    """The graphs the helpers build are accepted by a real ffmpeg and keep the expected length."""

    def test_a_cut_with_a_sped_segment_and_a_zoom_render_at_the_planned_length(self):
        """Scenario: 12 s of test picture, 4 s at 4x. Rule: the result lasts 9 s and the zoom keeps every frame."""
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            source, plan, zooms = base / 'in.mp4', base / 'plan.json', base / 'zooms.json'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=30:d=12',
                            '-f', 'lavfi', '-i', 'sine=frequency=440:duration=12', '-shortest',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(source)], check=True)
            plan.write_text(json.dumps({'keep': [{'start': 0, 'end': 4}, {'start': 4, 'end': 8, 'speed': 4},
                                                 {'start': 8, 'end': 12}]}))
            zooms.write_text(json.dumps([{'start': 1, 'end': 4, 'x': 0.25, 'y': 0.25, 'scale': 2}]))
            self.assertEqual(quiet(lesson.main, ['cut', str(source), str(plan), '--out', str(base / 'cut.mp4')]), 0)
            self.assertEqual(quiet(lesson.main, ['zoom', str(base / 'cut.mp4'), str(zooms),
                                                 '--out', str(base / 'zoom.mp4')]), 0)
            probed = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
                                     '-show_entries', 'stream=nb_read_frames,width', '-of', 'json',
                                     str(base / 'zoom.mp4')], capture_output=True, text=True, check=True)
            stream = json.loads(probed.stdout)['streams'][0]
            self.assertEqual(stream['width'], 320)
            self.assertAlmostEqual(int(stream['nb_read_frames']) / 30, 9.0, delta=0.2)


if __name__ == '__main__':
    unittest.main()
