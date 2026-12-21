"""Gate layer: the condense helper puts each cut of a
plan on the frame grid, inside a measured silence or named, refuses a plan that drops a teaching point unexplained or runs
past the target, and lists the differences to read in a rendered video.
"""
import contextlib
import io
import json
import math
import struct
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest
import wave

from video_support import module, quiet, said, word

condense = module('video-condense')
transcript = module('video-transcript')
lesson = module('video-lesson')
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))

SILENCES = [{'start': 2.05, 'end': 2.45}, {'start': 4.55, 'end': 4.95}, {'start': 7.05, 'end': 7.45},
            {'start': 9.55, 'end': 9.95}, {'start': 12.05, 'end': 12.45}]


def options(**changed):
    """The plan options at their defaults, with the named ones changed."""
    values = {'target': 1200.0, 'fps': 30.0, 'max_pause': 0.6, 'pause': 0.3, 'window': 0.4, 'pad': 0.04}
    return types.SimpleNamespace(**{**values, **changed})


def six_sentences():
    """Six two-second sentences, half a second apart, the silences above sitting in the gaps."""
    return [{'n': number, 'start': (number - 1) * 2.5, 'end': (number - 1) * 2.5 + 2.0, 'text': f'POINT {number} IS SAID'}
            for number in range(1, 7)]


def plan_of(keep, points=None, **video):
    """A plan with one video keeping the given entries and an outline that covers its first entry."""
    return {'points': points if points is not None else [{'point': 'the first idea', 'sentences': keep[:1]}],
            'videos': [{'id': 'lesson', 'title': 'The lesson', 'keep': keep, **video}]}


def write_tone(path, seconds, gaps, rate=8000):
    """A 16-bit mono WAV of a steady tone that is silent inside each (start, end) gap."""
    frames = bytearray()
    for index in range(int(seconds * rate)):
        moment = index / rate
        loud = not any(start <= moment < end for start, end in gaps)
        frames += struct.pack('<h', int(12000 * math.sin(2 * math.pi * 220 * moment)) if loud else 0)
    with wave.open(str(path), 'wb') as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes(bytes(frames))


def run_plan(folder, sentences, silences, plan, *extra):
    """Write the three inputs into a folder and run the plan mode on them; the status and the plan's folder."""
    folder = Path(folder)
    for name, value in (('sentences', sentences), ('silences', silences), ('keep', plan)):
        (folder / f'{name}.json').write_text(json.dumps(value))
    out = folder / 'plan'
    status = quiet(condense.main, ['plan', str(folder / 'sentences.json'), str(folder / 'keep.json'), '--silences',
                                   str(folder / 'silences.json'), '--out-dir', str(out), *extra])
    return status, out


class PlanListTests(unittest.TestCase):
    """`plan` refuses a list that names what the recording does not hold or drops a point unexplained."""

    def refused(self, plan, *extra):
        """The status of a plan over the six sentences, and whether any file was left for a renderer."""
        with tempfile.TemporaryDirectory() as folder:
            status, out = run_plan(folder, six_sentences(), SILENCES, plan, *extra)
            return status, sorted(path.name for path in out.iterdir())

    def test_a_sentence_that_does_not_exist_or_goes_back_is_refused(self):
        """Scenario: sentence 7 of 6, a range written backwards, a sentence kept twice. Rule: each plan is refused, no file left."""
        for keep in (['1-7'], ['4-2'], ['1-3', 3], [0], ['x'], [True]):
            self.assertEqual(self.refused(plan_of(keep)), (1, []), keep)

    def test_a_plan_folder_that_cannot_be_written_is_an_error(self):
        """Scenario: `--out-dir` names a path under a file. Rule: status 2 with no exception."""
        with tempfile.TemporaryDirectory() as folder:
            blocker = Path(folder) / 'taken'
            blocker.write_text('a file')
            for name, value in (('sentences', six_sentences()), ('silences', SILENCES), ('keep', plan_of(['1-2']))):
                (Path(folder) / f'{name}.json').write_text(json.dumps(value))
            status = quiet(condense.main, ['plan', str(Path(folder) / 'sentences.json'), str(Path(folder) / 'keep.json'),
                                           '--silences', str(Path(folder) / 'silences.json'), '--out-dir', str(blocker / 'plan')])
            self.assertEqual(status, 2)

    def test_a_point_with_no_kept_sentence_needs_its_reason(self):
        """Scenario: a point taught in sentence 4, which no video keeps. Rule: refused until the point says why it is dropped."""
        self.assertEqual(self.refused(plan_of(['1-2'], [{'point': 'the 70/10 rule', 'sentences': [4]}]))[0], 1)
        explained = plan_of(['1-2'], [{'point': 'opening', 'sentences': [1]},
                                      {'point': 'the 70/10 rule', 'dropped': 'taught again in part 2'}])
        self.assertEqual(self.refused(explained)[0], 0)

    def test_a_plan_with_no_outline_is_refused(self):
        """Scenario: videos and an empty outline. Rule: refused, since nothing says what the recording teaches."""
        self.assertEqual(self.refused(plan_of(['1-2'], []))[0], 1)

    def test_videos_that_together_pass_the_target_are_refused(self):
        """Scenario: two videos of about 4.7 s each. Rule: accepted against a 10 s target, refused against 8 s, since the target is what one recording's videos last together."""
        plan = plan_of(['1-2'])
        plan['videos'].append({'id': 'second', 'title': 'Second', 'keep': ['5-6']})
        self.assertEqual(self.refused(plan, '--target', '10')[0], 0)
        self.assertEqual(self.refused(plan, '--target', '8'), (1, []))

    def test_a_plan_past_the_target_is_refused_and_an_earlier_plan_is_removed(self):
        """Scenario: an accepted plan, then a longer plan against a 5 s target. Rule: status 1 and the first plan's files are gone."""
        with tempfile.TemporaryDirectory() as folder:
            status, out = run_plan(folder, six_sentences(), SILENCES, plan_of(['1-2']))
            self.assertEqual((status, (out / 'lesson.keep.json').is_file()), (0, True))
            status, out = run_plan(folder, six_sentences(), SILENCES, plan_of(['1-6']), '--target', '5')
            self.assertEqual((status, sorted(path.name for path in out.iterdir())), (1, []))

    def test_an_id_that_could_name_a_path_is_refused(self):
        """Scenario: a video id of "../x". Rule: refused before any file is written."""
        plan = plan_of(['1-2'])
        plan['videos'][0]['id'] = '../x'
        self.assertEqual(self.refused(plan), (1, []))

    def test_a_chapter_whose_sentence_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a chapter's `sentence` is a list, then an object. Rule: status 1, never an exception."""
        for value in ([1], {'n': 1}):
            with tempfile.TemporaryDirectory() as folder:
                status, _ = run_plan(folder, six_sentences(), SILENCES,
                                     plan_of(['1-2'], chapters=[{'sentence': value, 'title': 'Opening'}]))
            self.assertEqual(status, 1, value)

    def test_a_chapter_must_open_on_a_kept_sentence_and_the_first_on_the_first(self):
        """Scenario: a chapter on a cut sentence, and a first chapter on the second kept sentence. Rule: both are refused."""
        for chapters in ([{'sentence': 4, 'title': 'Cut'}], [{'sentence': 2, 'title': 'Late'}]):
            self.assertEqual(self.refused(plan_of(['1-2'], chapters=chapters))[0], 1)

    def test_sentences_or_silences_with_a_time_that_is_not_a_number_are_refused(self):
        """Scenario: a sentence ending at NaN, and a silence that is a string. Rule: status 1, never a traceback."""
        broken = six_sentences()
        broken[2]['end'] = float('nan')
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run_plan(folder, broken, SILENCES, plan_of(['1-2']))[0], 1)
            self.assertEqual(run_plan(folder, six_sentences(), ['quiet'], plan_of(['1-2']))[0], 1)


class PlanCutTests(unittest.TestCase):
    """`plan` puts each cut in a measured silence or names it, shortens a long pause and keeps picture and sound one length."""

    def build(self, keep, silences=None, **changed):
        """The first video built from a plan over the six sentences."""
        report, problems = condense.build_plan(six_sentences(), SILENCES if silences is None else silences,
                                               plan_of(keep), options(**changed))
        self.assertEqual(problems, [])
        return report['videos'][0]

    def test_each_cut_lands_inside_the_silence_beside_it(self):
        """Scenario: sentences 1-2 and 5-6 kept. Rule: the first stretch ends inside 4.55-4.95 and the second starts inside 9.55-9.95."""
        keep = self.build(['1-2', '5-6'])['keep']
        self.assertEqual(len(keep), 2)
        self.assertTrue(4.55 <= keep[0]['end'] <= 4.95 and 9.55 <= keep[1]['start'] <= 9.95, keep)

    def test_a_cut_end_with_no_silence_in_reach_is_named(self):
        """Scenario: sentence 3 kept and no silence measured. Rule: both ends are listed as loose with their sentence."""
        video = self.build([3], silences=[])
        self.assertEqual([(end['sentence'], end['side']) for end in video['loose']], [(3, 'start'), (3, 'end')])

    def test_a_cut_between_two_marked_sentences_is_named(self):
        """Scenario: sentences 1-2 kept; the transcript marked 2 and 3, then only 3. Rule: the end of the run is listed when both sides of the cut are marked, and not when one is."""
        sentences = six_sentences()
        sentences[1]['rushed'] = sentences[2]['rushed'] = True
        report, _ = condense.build_plan(sentences, SILENCES, plan_of(['1-2']), options())
        self.assertIn((2, 'end'), [(end['sentence'], end['side']) for end in report['videos'][0]['loose']
                                   if 'not known' in end['why']])
        sentences[1]['rushed'] = False
        report, _ = condense.build_plan(sentences, SILENCES, plan_of(['1-2']), options())
        self.assertEqual([end for end in report['videos'][0]['loose'] if 'not known' in end['why']], [])

    def test_a_pause_after_the_first_kept_word_is_not_where_the_stretch_starts(self):
        """Scenario: sentence 3 (5.0 to 7.0 s) kept; the only silence near its start begins at 5.3 s, after its first word. Rule: the stretch still starts by 5.0 s, so the first word is kept, and the start is named as loose."""
        video = self.build([3], silences=[{'start': 5.3, 'end': 5.38}, {'start': 7.05, 'end': 7.45}])
        self.assertLessEqual(video['keep'][0]['start'], 5.0)
        self.assertEqual([(end['sentence'], end['side']) for end in video['loose']], [(3, 'start')])

    def test_an_end_with_no_silence_goes_to_the_quietest_point_before_the_next_word(self):
        """Scenario: sentence 3 (5.0 to 7.0 s) kept, no silence measured, and the sound dips for 40 ms from 4.90 s and from 6.90 s. Rule: with the sound given the stretch starts and ends inside those dips; without it, at the word times."""
        with tempfile.TemporaryDirectory() as folder:
            tone = Path(folder) / 'take.wav'
            write_tone(tone, 15, [(4.90, 4.94), (6.90, 6.94)])
            with wave.open(str(tone), 'rb') as sound:
                dipped = condense.build_plan(six_sentences(), [], plan_of([3]), options(sound=sound))[0]['videos'][0]
            plain = condense.build_plan(six_sentences(), [], plan_of([3]), options())[0]['videos'][0]
        self.assertTrue(4.88 <= dipped['keep'][0]['start'] <= 4.95 and 6.88 <= dipped['keep'][0]['end'] <= 6.97, dipped['keep'])
        self.assertAlmostEqual(plain['keep'][0]['start'], 4.96, delta=0.04)
        self.assertIn('quietest point', dipped['loose'][0]['why'])

    def test_an_end_past_the_end_of_the_sound_is_named_as_cut_at_the_word_time(self):
        """Scenario: sentence 3 (5.0 to 7.0 s) kept with no silence measured, and the sound given lasts 6 s. Rule: its start is named as cut at the quietest point and its end, where there is no sound to search, as cut at the word time."""
        with tempfile.TemporaryDirectory() as folder:
            tone = Path(folder) / 'take.wav'
            write_tone(tone, 6, [(4.90, 4.94)])
            with wave.open(str(tone), 'rb') as sound:
                video = condense.build_plan(six_sentences(), [], plan_of([3]), options(sound=sound))[0]['videos'][0]
        self.assertEqual([('quietest point' in end['why'], 'word time' in end['why']) for end in video['loose']],
                         [(True, False), (False, True)])

    def test_sound_that_is_not_a_wav_is_an_error_and_writes_no_plan(self):
        """Scenario: `--audio` names a text file. Rule: status 2 and no file for a renderer."""
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / 'take.wav'
            bad.write_text('not sound')
            status, out = run_plan(folder, six_sentences(), SILENCES, plan_of(['1-2']), '--audio', str(bad))
            self.assertEqual((status, sorted(path.name for path in out.iterdir())), (2, []))

    def test_a_long_pause_inside_a_kept_stretch_is_shortened(self):
        """Scenario: sentences 1-2 kept around a 2 s silence. Rule: the stretch splits and 0.3 s of the silence stays."""
        video = self.build(['1-2'], silences=[{'start': 2.0, 'end': 4.0}], max_pause=0.6, pause=0.3)
        first, second = video['keep']
        self.assertAlmostEqual((first['end'] - 2.0) + (4.0 - second['start']), 0.3, delta=0.07)

    def test_every_time_is_a_whole_frame_and_no_stretch_overlaps_the_next(self):
        """Scenario: three separate kept sentences at 30 fps. Rule: each time times 30 is whole and each stretch ends before the next starts."""
        keep = self.build([1, 3, 5])['keep']
        for part in keep:
            for value in (part['start'], part['end']):
                self.assertAlmostEqual(value * 30, round(value * 30), places=3)
        self.assertTrue(all(a['end'] <= b['start'] for a, b in zip(keep, keep[1:])))

    def test_a_single_cut_sentence_between_two_kept_ones_is_left_out(self):
        """Scenario: sentence 3 cut between 2 and 4. Rule: no kept stretch holds the middle of sentence 3."""
        keep = self.build(['1-2', '4-5'])['keep']
        self.assertFalse(any(part['start'] <= 6.0 <= part['end'] for part in keep))

    def test_the_length_the_joins_and_the_chapters_follow_the_kept_time(self):
        """Scenario: sentences 1-2 and 5-6 with a chapter on each run. Rule: the join sits at the first stretch's length, the second chapter after."""
        report, problems = condense.build_plan(six_sentences(), SILENCES, plan_of(
            ['1-2', '5-6'], chapters=[{'sentence': 1, 'title': 'Start'}, {'sentence': 5, 'title': 'End'}]), options())
        video = report['videos'][0]
        first = video['keep'][0]['end'] - video['keep'][0]['start']
        self.assertEqual(problems, [])
        self.assertEqual(video['chapters'][0], {'start': 0, 'title': 'Start'})
        self.assertAlmostEqual(video['joins'][0], first, places=3)
        self.assertAlmostEqual(video['chapters'][1]['start'], first + 0.2, delta=0.05)
        self.assertAlmostEqual(video['duration'], sum(p['end'] - p['start'] for p in video['keep']), places=3)

    def test_the_keep_file_is_a_plan_the_lesson_cut_accepts(self):
        """Scenario: an accepted plan. Rule: its keep file passes the lesson helper's own plan check."""
        with tempfile.TemporaryDirectory() as folder:
            status, out = run_plan(folder, six_sentences(), SILENCES, plan_of(['1-2', '5-6']))
            keep = json.loads((out / 'lesson.keep.json').read_text())['keep']
            self.assertEqual((status, lesson.plan_problems(keep)), (0, []))


class CheckTests(unittest.TestCase):
    """`check` compares the words heard in a rendered video with the words its plan kept."""

    def check(self, heard, *extra):
        """The status and the printed lines of a check of a 5.4 s video that kept two sentences joined at 4 s."""
        report = {'videos': [{'id': 'lesson', 'joins': [4.0], 'duration': 5.4, 'text': 'THE FIRST IDEA IS HERE THEN THE SECOND IDEA LANDS'}]}
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'condense.json').write_text(json.dumps(report))
            (Path(folder) / 'words.json').write_text(json.dumps(heard))
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                status = condense.main(['check', str(Path(folder) / 'condense.json'), 'lesson',
                                        str(Path(folder) / 'words.json'), *extra])
            return status, printed.getvalue()

    def test_a_video_that_says_what_the_plan_kept_passes_with_no_difference(self):
        """Scenario: the same ten words, punctuation and case aside. Rule: status 0, all words heard, no difference listed."""
        heard = said(0, 'The first idea is here.') + said(4.1, 'Then the second idea lands.')
        status, printed = self.check(heard)
        self.assertEqual((status, printed.splitlines()[0][:6], len(printed.splitlines())), (0, '100.0%', 1))

    def test_a_curly_apostrophe_in_the_plan_matches_a_straight_one_heard(self):
        """Scenario: the plan's text writes LET\u2019S, or LET\ufffdS where the speech tool split the apostrophe, and the hearing LET'S. Rule: all three are the same word."""
        self.assertEqual(condense.tokens('let\u2019s do this'), condense.tokens("LET'S DO THIS"))
        self.assertEqual(condense.tokens('LET\ufffdS DO THIS'), condense.tokens("LET'S DO THIS"))

    def test_a_word_lost_at_a_cut_is_listed_with_its_time(self):
        """Scenario: "THEN" is missing right after the join at 4 s. Rule: one difference is listed, naming the kept word."""
        heard = said(0, 'THE FIRST IDEA IS HERE') + said(4.2, 'THE SECOND IDEA LANDS')
        status, printed = self.check(heard)
        self.assertEqual(status, 0)
        self.assertIn('kept "THEN"', printed)

    def test_a_difference_far_from_every_cut_is_not_listed(self):
        """Scenario: a word 2 s from the opening and 2 s from the join is heard differently. Rule: no difference is listed beside a cut."""
        heard = said(0, 'THE FIRST') + said(2.0, 'NOTION') + said(2.3, 'IS HERE') + said(4.1, 'THEN THE SECOND IDEA LANDS')
        self.assertEqual(len(self.check(heard)[1].splitlines()), 1)

    def test_words_the_plan_cut_are_listed_at_the_opening_and_at_the_end(self):
        """Scenario: all ten kept words, with four others before the first or after the last. Rule: every kept word is heard and the four are listed, at the opening and at the end alike."""
        kept = said(1.2, 'THE FIRST IDEA IS HERE') + said(4.1, 'THEN THE SECOND IDEA LANDS')
        for heard in (said(0, 'EXTRA PRIVATE AUDIENCE QUESTION') + kept, kept + said(5.6, 'EXTRA PRIVATE AUDIENCE QUESTION')):
            _, printed = self.check(heard)
            self.assertIn('100.0%', printed)
            self.assertIn('heard "EXTRA PRIVATE AUDIENCE QUESTION"', printed)

    def test_a_phrase_lost_beside_a_cut_is_listed_wherever_the_hearing_put_its_time(self):
        """Scenario: of twenty kept words, some are lost at the opening, before, over or after the join at 6 s, or at the end; the hole they leave stays empty, goes to the word after it, or goes to the word before it. Rule: the lost words are listed each time."""
        kept, cuts = [f'W{index}' for index in range(20)], [0.0, 6.0, 12.0]
        for lost in (range(0, 6), range(2, 10), range(6, 14), range(10, 18), range(14, 20)):
            for owner in ('nobody', 'after', 'before'):
                heard = [{**word(text, index * 0.6), 'at': index} for index, text in enumerate(kept) if index not in lost]
                for timed in heard:
                    if owner == 'after' and timed['at'] == lost[-1] + 1:
                        timed['start'] = lost[0] * 0.6
                    if owner == 'before' and timed['at'] == lost[0] - 1:
                        timed['end'] = (lost[-1] + 1) * 0.6
                with self.subTest(lost=lost, owner=owner):
                    _, beside = condense.compare(kept, heard, cuts, 1.5)
                    self.assertEqual([row['kept'] for row in beside], [' '.join(kept[index] for index in lost)])

    def test_a_phrase_lost_between_two_equal_words_is_listed(self):
        """Scenario: six words are lost right after the join, or right before it, and the lost word at the join is said again past the other end, so the comparison can place the loss one word away. Rule: a loss of six words is listed both times."""
        for first, twin in ((30, 36), (24, 23)):
            kept = [f'W{index}' for index in range(60)]
            kept[twin] = kept[first if twin > first else first + 5] = 'THE'
            heard = [word(text, index * 0.4) for index, text in enumerate(kept) if not first <= index < first + 6]
            _, beside = condense.compare(kept, heard, [0.0, 12.0, 24.0], 1.5)
            self.assertEqual([len(row['kept'].split()) for row in beside], [6])

    def test_a_short_difference_beside_a_cut_is_listed_across_a_long_pause(self):
        """Scenario: the last kept word is lost and the one before it was heard 1.6 s earlier; the first word after the join is lost and the next comes 1.6 s later; two cut words run up to the join from 1.6 s before it. Rule: each is listed, though its time is further than `--near` from the cut."""
        first, second = said(0, 'THE FIRST IDEA IS HERE'), said(4.0, 'THEN THE SECOND IDEA LANDS')
        ending = second[:3] + [word('IDEA', 4.9), word('LANDS', 6.0)]
        late = [second[0], word('THE', 5.6), word('SECOND', 5.8), word('IDEA', 6.0), word('LANDS', 6.2)]
        leaked = [{**word('PRIVATE', 2.4), 'end': 3.2}, {**word('QUESTION', 3.2), 'end': 4.0}]
        kept = condense.tokens('THE FIRST IDEA IS HERE THEN THE SECOND IDEA LANDS')
        for heard, end, row in ((first + ending[:-1], 6.5, ('LANDS', '')), (first + late[1:], 6.5, ('THEN', '')), (first + leaked + second, 5.4, ('', 'PRIVATE QUESTION'))):
            _, beside = condense.compare(kept, heard, [0.0, 4.0, end], 1.5)
            self.assertEqual([(each['kept'], each['heard']) for each in beside], [row])

    def test_three_words_heard_differently_are_listed_far_from_every_cut(self):
        """Scenario: in a 40 s stretch with no cut, three kept words are lost at 10 s and three others are heard at 25 s, then two and two. Rule: the differences of three words are listed and those of two are not."""
        kept = [f'W{index}' for index in range(100)]
        for size, listed in ((3, 2), (2, 0)):
            heard = [word(text, index * 0.4) for index, text in enumerate(kept) if not 25 <= index < 25 + size]
            heard[60:60] = [word(f'EXTRA{index}', 25.0) for index in range(size)]
            self.assertEqual(len(condense.compare(kept, heard, [0.0, 40.0], 1.5)[1]), listed)

    def test_cut_words_that_begin_well_before_a_cut_and_reach_it_are_listed(self):
        """Scenario: words the plan cut run from 1.6 s to the join at 4 s, starting further from it than `--near`. Rule: they are listed, being a long difference."""
        leaked = [word(f'EXTRA{index}', 1.6 + index * 0.3) for index in range(8)]
        _, printed = self.check(said(0, 'THE FIRST IDEA IS HERE') + leaked + said(4.1, 'THEN THE SECOND IDEA LANDS'))
        self.assertIn('EXTRA7', printed)

    def test_a_video_that_lost_most_of_its_words_fails(self):
        """Scenario: only the first sentence is heard. Rule: status 1, half the kept words being under the share asked for."""
        self.assertEqual(self.check(said(0, 'THE FIRST IDEA IS HERE'))[0], 1)


class SubtitleTests(unittest.TestCase):
    """Subtitles are the checked words of the cut: every word in one cue, each cue readable."""

    def talk(self):
        """Two minutes of speech: thirty sentences of thirteen words, a quarter second a word."""
        return [timed for number in range(30) for timed in said(number * 4.0, 'so the right customer is someone you already have real credibility with today')]

    def written(self, words, *extra):
        """The status of the mode and the cues of the file it wrote, or None when it wrote none."""
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder) / 'words.json', Path(folder) / 'cut.srt'
            source.write_text(json.dumps(words))
            status = quiet(condense.main, ['subtitles', str(source), '--out', str(out), *extra])
            return status, lesson.parse_srt(out.read_text()) if out.exists() else None

    def test_every_word_is_in_one_cue_in_order_and_the_lesson_check_accepts_the_file(self):
        """Scenario: two minutes of speech, thirty sentences. Rule: the cues carry every word once, in order, and none is refused by the lesson helper's readability check."""
        words = self.talk()
        status, cues = self.written(words)
        self.assertEqual(status, 0)
        self.assertEqual(' '.join(' '.join(cue['lines']) for cue in cues).split(), [w['text'] for w in words])
        self.assertEqual(lesson.srt_problems(cues, 42), [])

    def test_no_stretch_of_speech_is_left_without_a_cue(self):
        """Scenario: the same two minutes, each sentence followed by quiet. Rule: a cue stays up to the next one or 0.8 s past its last word, so no stretch of speech has no cue, and the last cue ends with the last word, inside the video."""
        _, cues = self.written(self.talk())
        gaps = [following['start'] - cue['end'] for cue, following in zip(cues, cues[1:])]
        self.assertEqual(max(gaps), 0.0, gaps)
        self.assertEqual(cues[-1]['end'], self.talk()[-1]['end'])

    def test_a_cue_shows_the_word_as_the_model_wrote_it(self):
        """Scenario: the timings carry `said` with case and punctuation beside the capital `text`. Rule: the cue shows `said`, and a word without it shows its text."""
        words = said(0.0, 'I HELPED TWELVE COMPANIES AT MICROSOFT GROW')
        for timed, shown in zip(words, ['I', 'helped', 'twelve', 'companies', 'at', 'Microsoft,']):
            timed['said'] = shown
        _, cues = self.written(words)
        self.assertEqual(' '.join(cues[0]['lines']), 'I helped twelve companies at Microsoft, GROW')

    def test_a_character_the_speech_tool_lost_is_shown_as_an_apostrophe(self):
        """Scenario: a word arrives as YOU\ufffdRE. Rule: the cue shows YOU'RE, never the replacement mark."""
        _, cues = self.written(said(0.0, 'YOU\ufffdRE GOING TO BE VERY HAPPY'))
        self.assertEqual(' '.join(cues[0]['lines']), "YOU'RE GOING TO BE VERY HAPPY")

    def test_a_sentence_end_closes_a_cue_that_holds_half_a_line(self):
        """Scenario: a sentence, then a second one. Rule: the second sentence opens a new cue instead of sharing the first one's lines."""
        _, cues = self.written(said(0.0, 'THE RIGHT CUSTOMER TRUSTS YOU') + said(2.0, 'THEY ALREADY USE COACHING TODAY'))
        self.assertEqual([' '.join(cue['lines']) for cue in cues], ['THE RIGHT CUSTOMER TRUSTS YOU', 'THEY ALREADY USE COACHING TODAY'])

    def with_plan(self, kept, heard):
        """The mode's status and cue texts when the plan kept one text and the cut was heard as another."""
        with tempfile.TemporaryDirectory() as folder:
            report, source, out = (Path(folder) / name for name in ('condense.json', 'words.json', 'cut.srt'))
            report.write_text(json.dumps({'videos': [{'id': 'lesson', 'text': kept, 'joins': []}]}))
            source.write_text(json.dumps(heard))
            status = quiet(condense.main, ['subtitles', str(source), '--out', str(out), '--report', str(report), '--id', 'lesson'])
            cues = lesson.parse_srt(out.read_text()) if out.exists() else []
            return status, ' '.join(' '.join(cue['lines']) for cue in cues), cues

    def test_a_phrase_the_plan_kept_and_the_hearing_lacks_is_put_back_in_its_place(self):
        """Scenario: the plan kept eleven words; the hearing of the cut has the first three and the last one, with four seconds between them. Rule: the seven missing words are in the cues, between their neighbours, inside those four seconds."""
        heard = said(0.0, 'YOU PROBABLY CAN\'T') + said(5.0, 'RIGHT')
        status, text, cues = self.with_plan("YOU PROBABLY CAN'T BUT I'M TALKING ABOUT SOMETHING THAT HAPPENED RIGHT", heard)
        self.assertEqual((status, text), (0, "YOU PROBABLY CAN'T but I'm talking about something that happened RIGHT"))
        self.assertLessEqual(cues[-1]['end'], 6.1)

    def test_a_phrase_put_back_takes_its_seconds_from_the_stretched_word_after_it(self):
        """Scenario: seven words are missing between a word at 0.5 s and a SO written from 0.9 to 4.0 s, as a hearing that drops a phrase times the next word. Rule: the phrase gets more than a second and a half, and every cue passes the readability check."""
        heard = said(0.0, "YOU PROBABLY CAN'T")[:3] + [{'text': 'SO', 'start': 0.9, 'end': 4.0, 'sentence_end': False, 'stop': False}] + said(4.0, 'BE CAREFUL WITH THAT ONE')
        _, text, cues = self.with_plan("YOU PROBABLY CAN'T BUT I'M TALKING ABOUT SOMETHING THAT HAPPENED SO BE CAREFUL WITH THAT ONE", heard)
        self.assertEqual(text, "YOU PROBABLY CAN'T but I'm talking about something that happened SO BE CAREFUL WITH THAT ONE")
        self.assertEqual(lesson.srt_problems(cues, 42), [])
        words, taken = condense.restored(condense.tokens("YOU PROBABLY CAN'T BUT I'M TALKING ABOUT SOMETHING THAT HAPPENED SO BE CAREFUL WITH THAT ONE"), heard)
        after = next(timed for timed in words if timed['text'] == 'SO')
        self.assertGreater(after['start'] - words[2]['start'], 1.5, words)
        self.assertEqual([row['words'] for row in taken], ["BUT I'M TALKING ABOUT SOMETHING THAT HAPPENED"])
        self.assertEqual(heard[3]['start'], 0.9)

    def test_a_phrase_lost_at_the_end_replaces_the_few_words_heard_in_its_place(self):
        """Scenario: the plan ends on a phrase where the hearing wrote three other words. Rule: the plan's phrase closes the subtitles."""
        heard = said(0.0, 'HIT ONE') + said(1.0, 'WHAT ARE PROMISES')
        _, text, _ = self.with_plan('HIT ONE OF THESE BOXES BECAUSE THIS IS IT', heard)
        self.assertEqual(text, 'HIT ONE of these boxes because this is it')

    def test_words_only_the_hearing_has_and_a_small_difference_stay_as_heard(self):
        """Scenario: the hearing has words the plan's text lacks, and writes GONNA where the plan has GOING TO. Rule: the cues show what was heard in both places."""
        heard = said(0.0, 'THEY EARN ENOUGH TO JUSTIFY THE COACHING THEY ARE GONNA PAY')
        _, text, _ = self.with_plan('THEY EARN ENOUGH THEY ARE GOING TO PAY', heard)
        self.assertEqual(text, 'THEY EARN ENOUGH TO JUSTIFY THE COACHING THEY ARE GONNA PAY')

    def test_a_short_cue_after_slow_speech_does_not_join_into_one_the_check_refuses(self):
        """Scenario: six words a second apart, a long last word said in 0.4 s that ends the sentence, then speech again at 8 s. Rule: every cue passes the lesson helper's readability check, the short one included."""
        slow = [{'text': f'WORD{index}', 'start': float(index), 'end': index + 1.0, 'sentence_end': False, 'stop': False}
                for index in range(6)]
        heard = slow + [{'text': 'UNQUESTIONABLY-FINISHED', 'start': 6.0, 'end': 6.4, 'sentence_end': True, 'stop': True}] + said(8.0, 'THEN MORE IS SAID HERE')
        status, cues = self.written(heard)
        self.assertEqual((status, lesson.srt_problems(cues, 42)), (0, []))

    def test_subtitles_under_a_path_that_cannot_be_written_are_an_error(self):
        """Scenario: `--out` names a path under a file. Rule: status 2 with no exception."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'words.json'
            source.write_text(json.dumps(said(0.0, 'ONE TWO')))
            self.assertEqual(quiet(condense.main, ['subtitles', str(source), '--out', str(source / 'cut.srt')]), 2)

    def test_a_report_that_cannot_be_read_is_an_error(self):
        """Scenario: `--report` names a file that does not exist. Rule: status 2, as for any file that cannot be read, and no subtitle file."""
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder) / 'words.json', Path(folder) / 'cut.srt'
            source.write_text(json.dumps(said(0.0, 'ONE TWO')))
            status = quiet(condense.main, ['subtitles', str(source), '--out', str(out), '--report', str(Path(folder) / 'none.json'), '--id', 'lesson'])
            self.assertEqual((status, out.exists()), (2, False))

    def test_a_report_without_the_video_is_refused(self):
        """Scenario: `--id` names a video the report does not hold. Rule: status 1 and no subtitle file."""
        with tempfile.TemporaryDirectory() as folder:
            report, source, out = (Path(folder) / name for name in ('condense.json', 'words.json', 'cut.srt'))
            report.write_text(json.dumps({'videos': []}))
            source.write_text(json.dumps(said(0.0, 'ONE TWO')))
            status = quiet(condense.main, ['subtitles', str(source), '--out', str(out), '--report', str(report), '--id', 'lesson'])
            self.assertEqual((status, out.exists()), (1, False))

    def test_a_cut_with_no_spoken_word_gets_no_subtitles_even_with_its_plan(self):
        """Scenario: the hearing of the cut holds only a music mark, and `--report` names a plan with five kept words. Rule: status 1 and no subtitle file, as without the report; the plan's words are not written over a video nobody was heard speaking in."""
        with tempfile.TemporaryDirectory() as folder:
            report, source, out = (Path(folder) / name for name in ('condense.json', 'words.json', 'cut.srt'))
            report.write_text(json.dumps({'videos': [{'id': 'lesson', 'text': 'ONE TWO THREE FOUR FIVE', 'joins': []}]}))
            source.write_text(json.dumps([{'text': '[MUSIC]', 'start': 1.0, 'end': 2.0}]))
            status = quiet(condense.main, ['subtitles', str(source), '--out', str(out), '--report', str(report), '--id', 'lesson'])
            self.assertEqual((status, out.exists()), (1, False))

    def test_what_is_not_a_list_of_words_is_refused_and_nothing_is_written(self):
        """Scenario: a file holding a number, then a real list with a line width of 5. Rule: both are refused with status 1 and no subtitle file."""
        self.assertEqual(self.written(7), (1, None))
        self.assertEqual(self.written(self.talk(), '--chars', '5'), (1, None))


class QueueTests(unittest.TestCase):
    """`queue` lists a folder's recordings and reads each one's stage from the files its folder holds."""

    def queue(self, names, prepare=lambda project: None):
        """The rows and problems for a folder holding the named files, each probed as 60 s long."""
        with tempfile.TemporaryDirectory() as folder:
            source, project = Path(folder) / 'in', Path(folder) / 'project'
            source.mkdir()
            project.mkdir()
            for name in names:
                (source / name).write_bytes(b'')
            prepare(project)
            probe = lambda command, **_: types.SimpleNamespace(returncode=0, stdout='60.0\n', stderr='')
            return condense.queue(source, project, probe)

    def test_only_video_files_are_listed_each_with_a_folder_name(self):
        """Scenario: a video, a text file and a hidden file. Rule: one row, its folder name the file name in lower case with hyphens."""
        rows, problems = self.queue(['Module 1 - Offer (v2).MP4', 'notes.txt', '.hidden.mp4'])
        self.assertEqual((problems, [(row['slug'], row['stage'], row['seconds']) for row in rows]),
                         ([], [('module-1-offer-v2', 'new', 60.0)]))

    def test_the_list_is_written_into_a_folder_that_did_not_exist_and_a_path_that_cannot_be_written_is_an_error(self):
        """Scenario: one recording, `--out` under a project folder no video skill has made yet, then `--out` under a path that is a file. Rule: the first run makes the folder, writes the list and exits 0; the second exits 2 with no exception."""
        probe = lambda command, **_: types.SimpleNamespace(returncode=0, stdout='60.0\n', stderr='')
        with tempfile.TemporaryDirectory() as folder:
            source, project = Path(folder) / 'in', Path(folder) / '.claude' / 'video'
            source.mkdir()
            (source / 'talk.mp4').write_bytes(b'')
            out = project / 'queue.json'
            made = quiet(condense.main, ['queue', str(source), '--project', str(project), '--out', str(out)], runner=probe)
            blocked = quiet(condense.main, ['queue', str(source), '--project', str(project),
                                            '--out', str(source / 'talk.mp4' / 'queue.json')], runner=probe)
            self.assertEqual((made, [row['slug'] for row in json.loads(out.read_text())], blocked), (0, ['talk'], 2))

    def test_a_folder_that_cannot_be_listed_is_an_error(self):
        """Scenario: the folder of recordings cannot be listed. Rule: status 2 with no exception."""
        def unlistable(folder, project, runner):
            raise PermissionError(13, 'Permission denied', str(folder))
        with tempfile.TemporaryDirectory() as folder:
            kept, condense.queue = condense.queue, unlistable
            try:
                status = quiet(condense.main, ['queue', folder, '--project', folder, '--out', str(Path(folder) / 'q.json')])
            finally:
                condense.queue = kept
            self.assertEqual(status, 2)

    def test_two_files_that_would_share_a_folder_are_refused(self):
        """Scenario: "Lesson 1.mp4" and "lesson-1.mov". Rule: the second is a problem naming both."""
        self.assertEqual(len(self.queue(['Lesson 1.mp4', 'lesson-1.mov'])[1]), 1)

    def test_the_stage_follows_the_files_of_the_recordings_folder(self):
        """Scenario: a folder with word timings, then a plan report, then the finished video. Rule: timed, planned, done."""
        film = lambda project: project / 'talk'

        def timed(project):
            (film(project) / 'material').mkdir(parents=True)
            (film(project) / 'material' / 'words.json').write_text('[]')

        def planned(project):
            timed(project)
            (film(project) / 'condense').mkdir()
            (film(project) / 'condense' / 'condense.json').write_text(json.dumps({'videos': [{'id': 'part-1'}]}))

        def done(project):
            planned(project)
            (film(project) / 'out').mkdir()
            (film(project) / 'out' / 'part-1.mp4').write_bytes(b'')
        for prepare, expected in ((timed, 'timed'), (planned, 'planned'), (done, 'done')):
            self.assertEqual(self.queue(['talk.mp4'], prepare)[0][0]['stage'], expected)


@unittest.skipUnless(HAS_FFMPEG, 'ffmpeg and ffprobe are needed to render')
class RenderTests(unittest.TestCase):
    """The plan's times, cut by the lesson helper from a real file, give a video of the planned length."""

    def test_the_rendered_video_lasts_what_the_plan_says(self):
        """Scenario: 15 s of tone bursts with real silences between them, sentences 1-2 and 5-6 kept. Rule: silences are measured in the gaps and the cut file lasts the planned length within a frame."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source.mp4'
            tone = "sine=f=440:d=15,volume='if(lt(mod(t,2.5),2),1,0)':eval=frame"
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=320x180:r=30:d=15',
                            '-f', 'lavfi', '-i', tone, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                            str(source)], check=True)
            measured = Path(folder) / 'silences.json'
            self.assertEqual(quiet(transcript.main, ['silences', str(source), '--out', str(measured)]), 0)
            silences = json.loads(measured.read_text())
            self.assertTrue(any(2.0 <= quiet_part['start'] <= 2.2 for quiet_part in silences), silences)
            status, out = run_plan(folder, six_sentences(), silences, plan_of(['1-2', '5-6']))
            planned = json.loads((out / 'condense.json').read_text())['videos'][0]
            self.assertEqual((status, planned['loose'][1:]), (0, []))
            cut = Path(folder) / 'cut.mp4'
            self.assertEqual(quiet(lesson.main, ['cut', str(source), str(out / 'lesson.keep.json'), '--out', str(cut)]), 0)
            lasted = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                           'csv=p=0', str(cut)], check=True, capture_output=True, text=True).stdout)
            self.assertAlmostEqual(lasted, planned['duration'], delta=0.05)


if __name__ == '__main__':
    unittest.main()
