"""Gate layer: the transcript helper times a long recording without keeping a speech-model loop and numbers its
sentences, splitting an unpunctuated stretch where the speaker paused; the condense helper puts each cut of a
plan on the frame grid, inside a measured silence or named, refuses a plan that drops a teaching point unexplained or runs
past the target, and lists what a rendered video says differently beside a cut.
"""
import contextlib
import importlib.util
import io
import json
import math
import struct
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'plugins/bymax-video/scripts'
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def module(name):
    """Import a hyphenated script file as a module."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), SCRIPTS / f'{name}.py')
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


condense = module('video-condense')
transcript = module('video-transcript')
words_helper = module('video-words')
lesson = module('video-lesson')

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


def word(text, start, stop=False):
    """One timed word a fifth of a second long."""
    return {'text': text, 'start': start, 'end': round(start + 0.2, 3), 'sentence_end': stop, 'stop': stop}


def said(start, text):
    """The timed words of one sentence starting at a time, the last one closing it."""
    parts = text.split()
    return [word(part, round(start + index * 0.25, 3), index == len(parts) - 1) for index, part in enumerate(parts)]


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


def quiet(function, *args, **kwargs):
    """Run a main function with its output swallowed and return its status."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def run_plan(folder, sentences, silences, plan, *extra):
    """Write the three inputs into a folder and run the plan mode on them; the status and the plan's folder."""
    folder = Path(folder)
    for name, value in (('sentences', sentences), ('silences', silences), ('keep', plan)):
        (folder / f'{name}.json').write_text(json.dumps(value))
    out = folder / 'plan'
    status = quiet(condense.main, ['plan', str(folder / 'sentences.json'), str(folder / 'keep.json'), '--silences',
                                   str(folder / 'silences.json'), '--out-dir', str(out), *extra])
    return status, out


class SentenceTests(unittest.TestCase):
    """`sentences` numbers what was said and refuses timings in which the speech model looped."""

    def test_a_music_mark_is_not_a_word_of_the_first_sentence(self):
        """Scenario: a music mark at 2 s, speech from 135 s. Rule: the first sentence starts on its first spoken word."""
        words = [word('♪', 2.0), word('[MUSIC]', 30.0)] + said(135.0, 'GOOD MORNING')
        first = transcript.split_sentences(words)[0]
        self.assertEqual((first['start'], first['text']), (135.0, 'GOOD MORNING'))

    def test_the_same_words_three_times_in_a_row_are_a_loop_from_their_first(self):
        """Scenario: one sentence, then two sentences cycling three times. Rule: the loop starts at the cycle's first word."""
        words = said(0, 'WE BEGIN HERE')
        for turn in range(3):
            words += said(10 + turn * 4, 'PEOPLE IS EIGHT') + said(12 + turn * 4, 'PROMISE IS FOUR')
        self.assertEqual(transcript.loop_span(words), (10, 20.7))

    def test_a_loop_written_with_no_punctuation_is_still_found(self):
        """Scenario: four words written four times with no sentence end among them. Rule: the loop starts at the first of them."""
        words = said(0, 'WE BEGIN HERE') + [word(text, 5 + index * 0.25) for index, text in
                                           enumerate('I AM A COACH I AM A COACH I AM A COACH I AM A COACH'.split())]
        self.assertEqual(transcript.loop_span(words), (5, 8.95))

    def test_a_prompt_written_over_music_and_counting_up_is_a_loop(self):
        """Scenario: the same six words four times, only the number at the end changing, then speech. Rule: the loop spans the four turns and stops before the speech."""
        words = [w for turn in range(4) for w in said(turn * 3, f'GETTING YOUR OFFER RIGHT PART {turn + 2}')]
        words += said(20, 'ALL RIGHT GOOD MORNING')
        self.assertEqual(transcript.loop_span(words), (0, 10.45))

    def test_a_short_word_said_three_times_and_a_sentence_said_twice_are_speech(self):
        """Scenario: "YEAH" three times, then a three-word sentence said twice. Rule: neither is a loop."""
        words = said(0, 'YEAH') + said(1, 'YEAH') + said(2, 'YEAH') + said(3, 'I HELP FOUNDERS') + said(5, 'I HELP FOUNDERS')
        self.assertIsNone(transcript.loop_span(words))

    def test_a_sentence_written_twice_in_a_row_is_one_numbered_unit(self):
        """Scenario: the model writes one sentence twice, then another. Rule: the pair is sentence 1 and spans both copies."""
        words = said(0, 'THIS IS AN EXAMPLE') + said(1, 'THIS IS AN EXAMPLE') + said(3, 'NEXT POINT')
        numbered = transcript.number_sentences(transcript.split_sentences(words))
        self.assertEqual([(s['n'], s['start'], s['end']) for s in numbered], [(1, 0, 1.95), (2, 3, 3.45)])

    def test_a_stretch_with_no_punctuation_is_split_where_the_speaker_paused(self):
        """Scenario: 24 words over 20 s with no sentence end and one measured silence after the twelfth. Rule: two units split at that silence, each marked as split at a pause."""
        words = [word(f'W{index}', index * 0.8 + (2.0 if index >= 12 else 0.0)) for index in range(24)]
        silences = [{'start': 9.1, 'end': 11.5}]
        numbered = transcript.number_sentences(transcript.split_sentences(words, silences, 15.0))
        self.assertEqual([(s['text'].split()[0], s['text'].split()[-1], s['by_pause']) for s in numbered],
                         [('W0', 'W11', True), ('W12', 'W23', True)])
        self.assertTrue(transcript.transcript(numbered).startswith('[1~] 00:00 W0 '))

    def test_words_faster_than_speech_are_a_rush_and_their_sentence_is_marked(self):
        """Scenario: a sentence at a speaking pace, then 24 words inside two seconds. Rule: one rush over the fast words, and only their sentence carries the mark."""
        fast = [word(chr(65 + index) * 2, round(10 + index * 0.08, 3), index == 23) for index in range(24)]
        for each in fast:
            each['end'] = round(each['start'] + 0.07, 3)
        words = said(0, 'THIS IS SAID AT A NORMAL PACE') + fast
        self.assertEqual([(round(a), round(b)) for a, b in transcript.rushes(words)], [(10, 12)])
        numbered = transcript.number_sentences(transcript.split_sentences(words))
        self.assertEqual([s['rushed'] for s in numbered], [False, True])
        self.assertIn('[2!] 00:10 AA', transcript.transcript(numbered))

    def test_voice_with_no_word_between_two_sentences_marks_both(self):
        """Scenario: four seconds of sound lie between the first and the second sentence, a measured silence between the second and the third, and three seconds of sound inside the fourth. Rule: the first two are marked; a hole inside one sentence marks nothing."""
        words = (said(0, 'THEY EARN ENOUGH') + said(5, 'I DO NOT KNOW') + said(12, 'NEXT IDEA HERE')
                 + [word('ONE', 20.0), word('MORE', 20.3), word('THING', 23.8), word('HERE', 24.1, True)])
        silences = [{'start': 6.0, 'end': 11.9}, {'start': 12.8, 'end': 19.9}]
        self.assertEqual([(round(a, 1), round(b, 1)) for a, b in transcript.skipped(words, silences)], [(0.5, 5.0), (20.3, 23.8)])
        numbered = transcript.number_sentences(transcript.split_sentences(words, silences))
        self.assertEqual([s['rushed'] for s in numbered], [True, True, False, False])

    def test_a_hole_right_after_a_sentences_first_word_marks_it_and_the_one_before(self):
        """Scenario: the model puts the first word of the second sentence at the start of four seconds of unwritten speech. Rule: the first and the second sentence are marked, since where one ends and the other starts is unknown."""
        words = said(0, 'THEY EARN ENOUGH') + [word('I', 1.0), word('DO', 5.5), word('KNOW', 5.8, True)] + said(8, 'NEXT IDEA HERE')
        silences = [{'start': 6.2, 'end': 7.9}]
        numbered = transcript.number_sentences(transcript.split_sentences(words, silences))
        self.assertEqual([s['rushed'] for s in numbered], [True, True, False])

    def test_looped_timings_are_refused_and_no_transcript_is_written(self):
        """Scenario: timings holding a loop. Rule: status 1 and neither output file exists."""
        words = [w for turn in range(3) for w in said(turn * 2, 'I AM A COACH')]
        with tempfile.TemporaryDirectory() as folder:
            source, quiet_file, out, text = (Path(folder) / name for name in
                                             ('words.json', 'silences.json', 'sentences.json', 'transcript.txt'))
            source.write_text(json.dumps(words))
            quiet_file.write_text('[]')
            status = quiet(transcript.main, ['sentences', str(source), '--silences', str(quiet_file),
                                             '--out', str(out), '--text', str(text)])
            self.assertEqual((status, out.exists(), text.exists()), (1, False, False))

    def test_a_word_whose_time_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a NaN start, a boolean start, a missing text. Rule: each list is refused."""
        for bad in ({'text': 'A', 'start': float('nan'), 'end': 1}, {'text': 'A', 'start': True, 'end': 1},
                    {'start': 0, 'end': 1}):
            self.assertTrue(transcript.word_problems([bad]))

    def test_sound_with_no_words_is_written_into_the_transcript(self):
        """Scenario: speech starts at 40 s after music, and a second sentence follows 30 s of measured silence. Rule: only the stretch that is not silent is noted, on its own line before the sentence that ends it."""
        numbered = transcript.number_sentences(transcript.split_sentences(said(40, 'GOOD MORNING') + said(75, 'NEXT IDEA')))
        silences = [{'start': 41.0, 'end': 74.5}]
        unheard = transcript.wordless(numbered, silences)
        self.assertEqual(unheard, [(0.0, 40)])
        self.assertTrue(transcript.transcript(numbered, unheard).startswith('[--] 00:00 to 00:40 sound with no words'))

    def test_the_transcript_carries_each_number_and_breaks_at_a_long_pause(self):
        """Scenario: two sentences 5 s apart. Rule: each line opens with its number and a blank line marks the pause."""
        numbered = transcript.number_sentences(transcript.split_sentences(said(0, 'ONE IDEA') + said(6, 'ANOTHER IDEA')))
        self.assertEqual(transcript.transcript(numbered), '[1] 00:00 ONE IDEA\n\n[2] 00:06 ANOTHER IDEA\n')


class SilenceTests(unittest.TestCase):
    """`silences` reads ffmpeg's log into ordered quiet stretches."""

    def test_only_closed_silences_are_kept_and_a_start_before_zero_is_zero(self):
        """Scenario: a silence from -0.01, a closed one, one still open at the end. Rule: two stretches, the first from 0."""
        log = ('silence_start: -0.01\nsilence_end: 1.5 | silence_duration: 1.51\nsilence_start: 4\n'
               'silence_end: 4.3 | silence_duration: 0.3\nsilence_start: 9.9\n')
        self.assertEqual(transcript.parse_silences(log), [{'start': 0.0, 'end': 1.5}, {'start': 4.0, 'end': 4.3}])

    def test_a_list_out_of_order_or_with_a_time_that_is_not_a_number_is_refused(self):
        """Scenario: two silences in reverse order, and one ending at infinity. Rule: both lists are refused by both helpers."""
        for helper in (transcript, condense):
            self.assertTrue(helper.silence_problems([{'start': 5, 'end': 6}, {'start': 1, 'end': 2}]))
            self.assertTrue(helper.silence_problems([{'start': 1, 'end': float('inf')}]))


class WordsTests(unittest.TestCase):
    """`words` times a long recording chunk by chunk, so what the model gets wrong stays inside one chunk."""

    ARGS = {'model': 'm.bin', 'language': 'en', 'chunk': 25.0, 'dtw': ''}

    def runner(self, heard):
        """A runner standing in for ffmpeg and the word-timing script: `heard(offset, prompted)` gives a chunk's words."""
        calls = []

        def run(command, **_):
            if command[0] == 'ffprobe':
                return types.SimpleNamespace(returncode=0, stdout='40.0\n', stderr='')
            if command[0] == sys.executable:
                offset, prompted = float(command[command.index('--offset') + 1]), '--prompt-file' in command
                calls.append((offset, prompted))
                Path(command[command.index('--out') + 1]).write_text(json.dumps(heard(offset, prompted)))
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')
        return run, calls

    def timed(self, heard, silences, prompt=None):
        """The words, the chunks left without words and the calls of a 40 s recording timed with a stand-in model."""
        run, calls = self.runner(heard)
        with tempfile.TemporaryDirectory() as folder:
            prompt_file = None
            if prompt:
                prompt_file = Path(folder) / 'prompt.txt'
                prompt_file.write_text(prompt)
            args = types.SimpleNamespace(prompt_file=prompt_file, **self.ARGS)
            words, unheard, _ = transcript.time_recording('a.wav', 40.0, silences, args, run)
        return words, unheard, calls

    def test_a_chunk_ends_in_the_last_pause_within_its_longest_length(self):
        """Scenario: 60 s, chunks of 25 s, a short silence at 24 s and a breath at 20 s, then none. Rule: the first chunk ends in the breath, and with no silence in reach a chunk ends at its longest length."""
        silences = [{'start': 19.8, 'end': 20.2}, {'start': 24.0, 'end': 24.2}]
        self.assertEqual(transcript.chunk_bounds(silences, 60.0, 25.0), [(0.0, 20.0), (20.0, 45.0), (45.0, 60.0)])

    def test_each_chunk_is_timed_alone_and_its_words_stay_inside_it(self):
        """Scenario: two chunks split at 20 s, the model placing a word past the end of the first. Rule: one call per chunk, and the stray word is moved to the chunk's end."""
        def heard(offset, prompted):
            return said(offset + 1, 'REAL SPEECH HERE') + ([word('LATE', 23.0)] if offset == 0 else [])
        words, unheard, calls = self.timed(heard, [{'start': 19.8, 'end': 20.2}])
        self.assertEqual((calls, unheard), ([(0.0, False), (20.0, False)], []))
        self.assertEqual(next(w for w in words if w['text'] == 'LATE')['start'], 20.0)

    def test_a_prompt_written_back_is_heard_again_without_the_prompt(self):
        """Scenario: the first chunk, music, comes back as the prompt's own words; without the prompt nothing is heard. Rule: the chunk is timed twice, the second time unprompted, and keeps no words."""
        def heard(offset, prompted):
            if offset == 0:
                return said(1, 'THE CLASS ON GETTING YOUR OFFER RIGHT PART 2') if prompted else [word('♪', 1.0)]
            return said(offset + 1, 'REAL SPEECH HERE')
        words, unheard, calls = self.timed(heard, [{'start': 19.8, 'end': 20.2}],
                                           'Welcome to the class on getting your offer right, part 1.')
        self.assertEqual(calls, [(0.0, True), (0.0, False), (20.0, True)])
        self.assertEqual(([w['text'] for w in words], unheard), (['REAL', 'SPEECH', 'HERE'], []))

    def test_a_chunk_whose_words_pile_on_one_instant_is_heard_again_without_the_prompt(self):
        """Scenario: prompted, the first chunk's 24 words all land inside two seconds; unprompted they are spread. Rule: the unprompted hearing is the one kept."""
        def heard(offset, prompted):
            if offset == 0 and prompted:
                return [word(chr(65 + index) * 2, round(18 + index * 0.05, 3)) for index in range(24)]
            return said(offset + 1, 'REAL SPEECH HERE')
        words, _, calls = self.timed(heard, [{'start': 19.8, 'end': 20.2}], 'A class.')
        self.assertEqual((calls[:2], transcript.rushes(words)), ([(0.0, True), (0.0, False)], []))

    def test_a_chunk_with_far_fewer_words_than_its_voice_is_heard_again_and_the_fuller_hearing_kept(self):
        """Scenario: three chunks of 20 s of voice; prompted, the middle one gets 3 words where the others get 40; unprompted it gets 40. Rule: only the middle chunk is heard twice and its 40 words are kept."""
        def heard(offset, prompted):
            count = 3 if offset == 20.0 and prompted else 40
            return [word(chr(65 + index % 26) + chr(65 + index // 26), round(offset + 0.5 + index * 0.45, 3)) for index in range(count)]
        run, calls = self.runner(heard)
        with tempfile.TemporaryDirectory() as folder:
            prompt = Path(folder) / 'prompt.txt'
            prompt.write_text('A class.')
            args = types.SimpleNamespace(prompt_file=prompt, **self.ARGS)
            silences = [{'start': 19.8, 'end': 20.2}, {'start': 39.8, 'end': 40.2}]
            words, _, sparse = transcript.time_recording('a.wav', 60.0, silences, args, run)
        self.assertEqual(calls, [(0.0, True), (20.0, True), (40.0, True), (20.0, False)])
        self.assertEqual((len(words), sparse), (120, []))

    def test_a_chunk_that_stays_thin_is_reported(self):
        """Scenario: the middle chunk gets 3 words however it is heard. Rule: its span comes back as still thin."""
        def heard(offset, prompted):
            count = 3 if offset == 20.0 else 40
            return [word(chr(65 + index % 26) + chr(65 + index // 26), round(offset + 0.5 + index * 0.45, 3)) for index in range(count)]
        run, _ = self.runner(heard)
        with tempfile.TemporaryDirectory() as folder:
            prompt = Path(folder) / 'prompt.txt'
            prompt.write_text('A class.')
            args = types.SimpleNamespace(prompt_file=prompt, **self.ARGS)
            silences = [{'start': 19.8, 'end': 20.2}, {'start': 39.8, 'end': 40.2}]
            _, _, sparse = transcript.time_recording('a.wav', 60.0, silences, args, run)
        self.assertEqual(sparse, [(20.0, 40.0)])

    def test_speech_that_only_uses_the_prompts_words_survives_the_second_hearing(self):
        """Scenario: the speaker says the title, which is the prompt. Rule: heard again without the prompt, the same words are kept."""
        def heard(offset, prompted):
            return said(offset + 1, 'GETTING YOUR OFFER RIGHT PART 1')
        words, _, calls = self.timed(heard, [], 'Getting your offer right, part 1.')
        self.assertEqual((calls[:2], [w['text'] for w in words][:3]), ([(0.0, True), (0.0, False)], ['GETTING', 'YOUR', 'OFFER']))

    def test_a_chunk_that_loops_with_and_without_the_prompt_is_left_without_words(self):
        """Scenario: the second chunk loops however it is heard. Rule: it keeps no words and its span is returned."""
        def heard(offset, prompted):
            if offset == 20.0:
                return [w for turn in range(3) for w in said(21 + turn * 2, 'I AM A COACH')]
            return said(offset + 1, 'REAL SPEECH HERE')
        words, unheard, _ = self.timed(heard, [{'start': 19.8, 'end': 20.2}], 'A class.')
        self.assertEqual(([w['text'] for w in words], unheard), (['REAL', 'SPEECH', 'HERE'], [(20.0, 40.0)]))

    def test_the_prompt_file_reaches_the_speech_model_as_its_opening_prompt(self):
        """Scenario: the timing script given a prompt. Rule: it hands the model the text."""
        seen = []

        def run(command, **_):
            seen.append(command)
            if command[0] == 'whisper-cli':
                Path(command[command.index('-of') + 1]).with_suffix('.json').write_text('{"transcription": []}')
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')
        words_helper.transcribe('a.wav', 'm.bin', 'en', runner=run, prompt='Welcome to the class. What is step one?')
        model = next(command for command in seen if command[0] == 'whisper-cli')
        self.assertEqual(model[model.index('--prompt') + 1], 'Welcome to the class. What is step one?')

    def test_an_alignment_preset_asks_for_the_marks_and_times_each_word_by_them(self):
        """Scenario: two words the default times put at 1.0 s and 1.2 s, the alignment at 2.5 s and 3.1 s. Rule: the model is asked for alignment without flash attention, the first word runs 2.5 to 3.1 s, and a preset that is not a preset name is refused."""
        seen = []

        def run(command, **_):
            seen.append(command)
            if command[0] == 'whisper-cli':
                segments = [{'text': ' hello', 'offsets': {'from': 1000, 'to': 1200}, 'tokens': [{'text': ' hello', 't_dtw': 250}]},
                            {'text': ' there.', 'offsets': {'from': 1200, 'to': 1500}, 'tokens': [{'text': ' there.', 't_dtw': 310}]}]
                Path(command[command.index('-of') + 1]).with_suffix('.json').write_text(json.dumps({'transcription': segments}))
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')
        words = words_helper.timed_words(words_helper.transcribe('a.wav', 'm.bin', 'en', runner=run, dtw='large.v3'))
        model = next(command for command in seen if command[0] == 'whisper-cli')
        self.assertEqual(model[model.index('-dtw') + 1], 'large.v3')
        self.assertTrue({'-nfa', '-ojf'} <= set(model))
        self.assertEqual([(w['text'], w['start'], w['end']) for w in words], [('HELLO', 2.5, 3.1), ('THERE', 3.1, 3.15)])
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(quiet(words_helper.main, ['a.wav', '--model', 'm.bin', '--out', str(Path(folder) / 'w.json'),
                                                       '--dtw', 'large v3; rm']), 1)

    def test_a_preset_the_word_timing_script_would_refuse_is_refused_before_any_chunk_is_timed(self):
        """Scenario: `--dtw large-v3`, a hyphen where the preset has a dot. Rule: `words` exits 1 naming the preset and times no chunk, instead of reading each refusal as a chunk without words."""
        run, calls = self.runner(lambda offset, prompted: said(offset + 1, 'REAL SPEECH HERE'))
        with tempfile.TemporaryDirectory() as folder:
            silences, out = Path(folder) / 'silences.json', Path(folder) / 'words.json'
            silences.write_text(json.dumps([{'start': 19.8, 'end': 20.2}]))
            said_why = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said_why):
                status = transcript.main(['words', 'a.wav', '--silences', str(silences), '--model', 'm.bin',
                                          '--out', str(out), '--dtw', 'large-v3'], runner=run)
            self.assertEqual((status, calls, out.exists()), (1, [], False))
            self.assertIn('alignment preset', said_why.getvalue())

    def test_a_speech_tool_that_cannot_run_is_an_error_and_not_a_chunk_without_words(self):
        """Scenario: the word-timing script exits 2 on every chunk, as it does when whisper-cli or ffmpeg fails. Rule: `words` exits 2 and writes no word list, instead of reporting silence."""
        def run(command, **_):
            if command[0] == 'ffprobe':
                return types.SimpleNamespace(returncode=0, stdout='40.0\n', stderr='')
            return types.SimpleNamespace(returncode=2 if command[0] == sys.executable else 0, stdout='', stderr='')
        with tempfile.TemporaryDirectory() as folder:
            silences, out = Path(folder) / 'silences.json', Path(folder) / 'words.json'
            silences.write_text(json.dumps([{'start': 19.8, 'end': 20.2}]))
            status = quiet(transcript.main, ['words', 'a.wav', '--silences', str(silences), '--model', 'm.bin',
                                             '--out', str(out)], runner=run)
            self.assertEqual((status, out.exists()), (2, False))

    def test_the_word_timing_script_exits_2_when_the_speech_model_cannot_run(self):
        """Scenario: whisper-cli is not installed, so starting it raises. Rule: the script exits 2, the status the transcript helper reads as a failure, and writes nothing."""
        def missing(*_, **__):
            raise FileNotFoundError('whisper-cli')
        with tempfile.TemporaryDirectory() as folder:
            out, kept = Path(folder) / 'words.json', words_helper.transcribe
            words_helper.transcribe = missing
            try:
                status = quiet(words_helper.main, ['a.wav', '--model', 'm.bin', '--out', str(out)])
            finally:
                words_helper.transcribe = kept
            self.assertEqual((status, out.exists()), (2, False))

    def test_the_mode_reports_the_chunks_left_without_words(self):
        """Scenario: a recording whose second chunk only loops. Rule: status 0, the real words written, and the wordless chunk printed with its times."""
        def heard(offset, prompted):
            if offset == 20.0:
                return [w for turn in range(3) for w in said(21 + turn * 2, 'I AM A COACH')]
            return said(offset + 1, 'REAL SPEECH HERE')
        run, _ = self.runner(heard)
        with tempfile.TemporaryDirectory() as folder:
            silences, out = Path(folder) / 'silences.json', Path(folder) / 'words.json'
            silences.write_text(json.dumps([{'start': 19.8, 'end': 20.2}]))
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                status = transcript.main(['words', 'a.wav', '--silences', str(silences), '--model', 'm.bin',
                                          '--out', str(out)], runner=run)
            self.assertEqual((status, [w['text'] for w in json.loads(out.read_text())]), (0, ['REAL', 'SPEECH', 'HERE']))
            self.assertIn('1 chunks where the model wrote only a loop were left without words, 00:20-00:40',
                          printed.getvalue())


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
        """Scenario: a chapter's `sentence` is a list, then an object. Rule: status 1 with the chapter named, never an exception."""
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
        """The status and the printed lines of a check of a video that kept two sentences joined at 4 s."""
        report = {'videos': [{'id': 'lesson', 'joins': [4.0], 'text': 'THE FIRST IDEA IS HERE THEN THE SECOND IDEA LANDS'}]}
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
        """Scenario: the first word, 4 s before the join, is heard differently. Rule: no difference is listed beside a cut."""
        heard = said(0, 'A FIRST IDEA IS HERE') + said(4.1, 'THEN THE SECOND IDEA LANDS')
        self.assertEqual(len(self.check(heard)[1].splitlines()), 1)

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
