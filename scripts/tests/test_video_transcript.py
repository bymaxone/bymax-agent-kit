"""Gate layer: the transcript helper times a long recording without keeping a speech-model loop and numbers its
sentences, splitting an unpunctuated stretch where the speaker paused.
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

from video_support import module, quiet, said, word

transcript = module('video-transcript')
condense = module('video-condense')
words_helper = module('video-words')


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

    def test_a_run_of_different_numbers_is_speech_and_the_same_number_over_and_over_is_a_loop(self):
        """Scenario: twelve different figures read in a row inside a sentence, then the figure 7 written twelve times. Rule: the first is speech, numbered and written; the second is a loop."""
        figures = said(0, 'THE VALUES ARE 3 5 8 13 21 34 55 89 144 233 377 610 AND THEY GROW')
        self.assertIsNone(transcript.loop_span(figures))
        self.assertEqual(transcript.loop_span(said(0, ' '.join(['7'] * 12))), (0, 2.95))
        self.assertIsNone(transcript.loop_span(said(0, ' '.join(str(number) for number in range(1, 14)))))
        with tempfile.TemporaryDirectory() as folder:
            source, quiet_file, out, text = (Path(folder) / name for name in
                                             ('words.json', 'silences.json', 'sentences.json', 'transcript.txt'))
            source.write_text(json.dumps(figures))
            quiet_file.write_text('[]')
            status = quiet(transcript.main, ['sentences', str(source), '--silences', str(quiet_file),
                                             '--out', str(out), '--text', str(text)])
            self.assertEqual((status, len(json.loads(out.read_text()))), (0, 1))

    def test_figures_with_a_word_between_them_and_a_table_said_aloud_are_speech(self):
        """Scenario: figures joined by AND, then a times table of six-word lines. Rule: neither is a loop, since their numbers change by steps other than one."""
        self.assertIsNone(transcript.loop_span(said(0, '3 AND 5 AND 8 AND 13 AND 21 AND 34 AND THEN')))
        table = 'SO 2 TIMES 2 IS 4 AND 2 TIMES 3 IS 6 AND 2 TIMES 4 IS 8 AND THAT IS IT'
        self.assertIsNone(transcript.loop_span(said(0, table)))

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

    def test_a_result_is_written_into_a_folder_that_did_not_exist_and_a_path_that_cannot_be_written_is_an_error(self):
        """Scenario: `--out` and `--text` under a folder not made yet, then `--out` under a path that is a file. Rule: the first run makes the folder and exits 0; the second exits 2 with no exception."""
        with tempfile.TemporaryDirectory() as folder:
            source, quiet_file = Path(folder) / 'words.json', Path(folder) / 'silences.json'
            source.write_text(json.dumps(said(0, 'ONE REAL SENTENCE')))
            quiet_file.write_text('[]')
            new = Path(folder) / 'material' / 'deep'
            made = quiet(transcript.main, ['sentences', str(source), '--silences', str(quiet_file),
                                           '--out', str(new / 'sentences.json'), '--text', str(new / 'transcript.txt')])
            blocked = quiet(transcript.main, ['sentences', str(source), '--silences', str(quiet_file),
                                              '--out', str(source / 'sentences.json'), '--text', str(new / 'again.txt')])
            self.assertEqual((made, (new / 'sentences.json').exists(), (new / 'transcript.txt').exists(), blocked),
                             (0, True, True, 2))

    def test_a_word_whose_time_is_not_a_number_is_refused_without_a_traceback(self):
        """Scenario: a NaN start, a boolean start, a missing text. Rule: each list is refused."""
        for bad in ({'text': 'A', 'start': float('nan'), 'end': 1}, {'text': 'A', 'start': True, 'end': 1},
                    {'start': 0, 'end': 1}):
            self.assertTrue(transcript.word_problems([bad]))

    def test_sound_with_no_words_is_written_into_the_transcript(self):
        """Scenario: speech starts at 40 s after music, and a second sentence follows 30 s of measured silence. Rule: only the stretch that is not silent is noted, on its own line before the sentence that ends it."""
        words = said(40, 'GOOD MORNING') + said(75, 'NEXT IDEA')
        numbered = transcript.number_sentences(transcript.split_sentences(words))
        silences = [{'start': 41.0, 'end': 74.5}]
        unheard = transcript.wordless(words, silences)
        self.assertEqual(unheard, [(0.0, 40)])
        self.assertTrue(transcript.transcript(numbered, unheard).startswith('[--] 00:00 to 00:40 sound with no words'))

    def test_lost_speech_inside_a_sentence_is_written_after_it(self):
        """Scenario: three words, thirty seconds of sound with no word, then three words that end the sentence. Rule: `sentences` writes the stretch on its own line after the sentence and prints it."""
        words = said(0, 'FIRST WORDS HERE') + said(30, 'LAST WORDS HERE')
        words[2].update(sentence_end=False, stop=False)
        with tempfile.TemporaryDirectory() as folder:
            source, quiet_file, out, text = (Path(folder) / name for name in
                                             ('words.json', 'silences.json', 'sentences.json', 'transcript.txt'))
            source.write_text(json.dumps(words))
            quiet_file.write_text(json.dumps([{'start': 0.8, 'end': 1.0}]))
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                transcript.main(['sentences', str(source), '--silences', str(quiet_file), '--out', str(out), '--text', str(text)])
            lines = text.read_text().splitlines()
        self.assertEqual((len(lines), lines[1][:49]), (2, '[--] 00:00 to 00:30 sound with no words inside [1'))
        self.assertIn('00:00 to 00:30: sound with no words', printed.getvalue())

    def test_a_word_stretched_to_the_next_one_does_not_hide_the_hole_between_them(self):
        """Scenario: a sentence whose last word is timed to end where the next sentence starts, thirty seconds on, as the alignment times words. Rule: the stretch is reported and stands before the second sentence."""
        words = said(0, 'GOOD MORNING') + said(30, 'NEXT IDEA')
        words[1]['end'] = 30.0
        unheard = transcript.wordless(words, [])
        self.assertEqual(unheard, [(1.25, 30)])
        numbered = transcript.number_sentences(transcript.split_sentences(words))
        self.assertEqual([line[:2] for line in transcript.transcript(numbered, unheard).splitlines()], ['[1', '[-', '[2'])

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


if __name__ == '__main__':
    unittest.main()
