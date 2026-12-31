"""Offline checks for the API spend gate and caption mapping."""
import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from video_support import module

el = module('video-eleven')


class Eleven(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = self.root / 'ledger.json'
        self.job = dict(model_id='eleven_v4',voice_id='a'*20,sections=['Oi Kit!', 'Oi Kit!'],
                        pronunciation={'Kit': 'quíti'})
        self.lines = []
        el.ledger.approve(self.lines, 'elevenlabs', 'tts:'+el.digest(self.job), 9, 'credits', 'approved')
        el.write(self.book, self.lines)

    def fetch(self, approval=1):
        return el.fetch(self.job, self.root, approval, self.book)

    def test_only_affected_sections_change(self):
        self.job['sections']=['A Jane fala.', 'Janeiro', 'A janela.']
        _, before=el.prepare(self.job)
        rule=dict(terms=['Jane'],pronunciation_dictionary_id='d1',version_id='v1')
        self.job.update(dictionaries=[rule],dictionary_language='pt')
        calls, after=el.prepare(self.job)
        self.assertEqual(before[1:],after[1:])
        self.assertNotEqual(before[0],after[0])
        self.assertEqual(calls[after[0]]['text'],'A Jane fala.')
        self.assertEqual(calls[after[0]]['language_code'],'pt')
        self.assertEqual(calls[after[0]]['pronunciation_dictionary_locators'],
                         [dict(pronunciation_dictionary_id='d1',version_id='v1')])
        rule['version_id']='v2'
        self.assertNotEqual(el.prepare(self.job)[1][0],after[0])
        self.job['dictionaries']=[rule]*4
        with self.assertRaises(ValueError):
            el.prepare(self.job)

    def test_caption_balance(self):
        text='Primeiro vem o copo, depois a espuma e, por último, o convite.'
        items=[dict(said=s,start=i*.35,end=(i+1)*.35,stop=s.endswith('.'))
               for i,s in enumerate(text.split())]
        blocks=el.subtitles(items).strip().split('\n\n')
        lines=[b.splitlines()[2:] for b in blocks]
        self.assertTrue(all(1<=len(b)<=2 and max(map(len,b))<=38 for b in lines))
        self.assertTrue(all(len(' '.join(b).split())>=3 for b in lines))
        self.assertEqual(' '.join(' '.join(b) for b in lines),text)

    def test_caption_silence(self):
        items=[dict(said='Teste',start=s,end=s+1) for s in (0,4)]
        self.assertEqual(len(el.subtitles(items).strip().split('\n\n')),2)

    def test_a_word_longer_than_a_line_still_gets_a_caption(self):
        """A long address stopped the export after the narration was paid for."""
        address='https://example.com/a-page-with-a-very-long-address'
        words=[dict(said=s,start=i,end=i+1) for i,s in enumerate(['Veja',address,'hoje.'])]
        blocks=el.subtitles(words).strip().split('\n\n')
        self.assertEqual(' '.join(' '.join(b.splitlines()[2:]) for b in blocks),f'Veja {address} hoje.')

    def spoken(self,text,silent):
        """An alignment where the characters in `silent` take no time, and its length."""
        starts,ends,now=[],[],0
        for char in text:
            starts.append(now)
            now+=0 if char in silent else .1
            ends.append(now)
        return dict(characters=list(text),character_start_times_seconds=starts,
                    character_end_times_seconds=ends),now

    def test_a_dash_without_time_is_left_out_and_a_word_without_time_is_refused(self):
        """A dash between words stopped the export after the narration was paid for."""
        alignment,length=self.spoken('Corra – devagar.','–')
        self.assertEqual([w['said'] for w in el.aligned('Corra – devagar.',{},alignment,length,0)],
                         ['Corra','devagar.'])
        alignment,length=self.spoken('Corra e pare.','e')
        with self.assertRaises(ValueError):
            el.aligned('Corra e pare.',{},alignment,length,0)

    @patch.object(el,'api')
    def test_only_a_professional_clone_waits_for_training(self,api):
        def ready(**voice):
            api.return_value=({'name':'Test','voice_id':'a'*20,**voice},None,None)
            return el.status(self.job)
        for category in ('premade','cloned','generated','famous','high_quality'):
            for training in ({},{'fine_tuning':None},{'fine_tuning':{'state':None}}):
                with self.subTest(category,**training):
                    self.assertTrue(ready(category=category,**training))
        for state in (None,{},{'eleven_v4':'queued'},{'eleven_multilingual_v2':'fine_tuned'}):
            with self.subTest('professional',state=state):
                self.assertFalse(ready(category='professional',fine_tuning={'state':state}))
        self.assertTrue(ready(category='professional',fine_tuning={'state':{'eleven_v4':'fine_tuned'}}))
        for unread in ({},{'category':None},{'category':'unknown'},{'category':'premade','voice_id':'b'*20}):
            with self.subTest(**unread), self.assertRaises(ValueError):
                ready(**unread)

    @patch.object(el,'status',return_value=True)
    def test_an_uncertain_charge_is_not_repeated_under_another_approval(self,status):
        """Editing one section bought the untouched one again after its first call timed out."""
        with patch.object(el,'api',side_effect=TimeoutError()), self.assertRaises(TimeoutError):
            self.fetch()
        lost,_=el.prepare(self.job)
        self.job['sections'][1]='Outra.'
        lines=el.ledger.load(self.book)
        el.ledger.approve(lines,'elevenlabs','tts:'+el.digest(self.job),40,'credits','approved')
        el.write(self.book,lines)
        with patch.object(el,'api',return_value=({'response':'fake'},'4','id')) as api:
            with self.assertRaises(ValueError) as refusal:
                self.fetch(2)
            api.assert_not_called()
            self.assertIn(next(iter(lost)),str(refusal.exception))
            el.fetch(self.job,self.root,2,self.book,list(lost))
            self.assertEqual(api.call_count,2)

    @patch.object(el,'status',return_value=True)
    def test_an_uncertain_charge_is_named_before_the_budget_it_used(self,status):
        """The lost call uses its approval up, and only the missing credits were reported."""
        lines=el.ledger.load(self.book)
        el.ledger.approve(lines,'elevenlabs','tts:'+el.digest(self.job),9,'credits','approved')
        el.write(self.book,lines)
        with patch.object(el,'api',side_effect=TimeoutError()), self.assertRaises(TimeoutError):
            self.fetch(2)
        with self.assertRaisesRegex(ValueError,'--checked'):
            self.fetch(2)
        with self.assertRaisesRegex(ValueError,'Insufficient'):
            el.fetch(self.job,self.root,2,self.book,list(el.prepare(self.job)[0]))

    @patch.object(el.sys,'platform','linux')
    def test_a_key_is_cleaned_and_never_shown(self):
        """A line ending after the key printed the whole key in the error."""
        with patch.dict(el.os.environ,ELEVENLABS_API_KEY='fake-value\r\n'):
            self.assertEqual(el.secret(),'fake-value')
        for bad in ('fake\nvalue','fake value','fak\u00e9'):
            with patch.dict(el.os.environ,ELEVENLABS_API_KEY=bad), self.assertRaises(ValueError) as refusal:
                el.secret()
            self.assertNotIn('fak',str(refusal.exception))

    @patch('builtins.print')
    def test_plan_counts_only_cached_sections_as_reused(self,show):
        self.fetch(None)
        self.assertEqual(json.loads(show.call_args[0][0])['reused'],0)
        key=el.prepare(self.job)[1][0]
        el.write(self.root/(key+'.json'),{})
        self.fetch(None)
        self.assertEqual(json.loads(show.call_args[0][0])['reused'],2)

    @unittest.skipUnless(shutil.which('ffmpeg'),'needs ffmpeg')
    def test_export_lays_sections_apart_and_never_writes_over_a_version(self):
        tone=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=d=1:r=44100','-f','mp3','pipe:1'],
                            capture_output=True,check=True).stdout
        text='Oi quíti!'
        alignment=dict(characters=list(text),character_start_times_seconds=[i/9 for i in range(9)],
                       character_end_times_seconds=[(i+1)/9 for i in range(9)])
        _,seq=el.prepare(self.job)
        el.write(self.root/(seq[0]+'.json'),dict(request_id='r',cost='4',response=dict(
            audio_base64=base64.b64encode(tone).decode(),alignment=alignment)))
        el.export(self.job,seq,self.root,self.root/'v1')
        self.assertEqual({p.name for p in (self.root/'v1').iterdir()},
                         {'voz.wav','words.json','aula.srt','qa.json'})
        report=json.loads((self.root/'v1/qa.json').read_text())
        first,second=report['sections']
        self.assertAlmostEqual(second['start'],first['seconds']+.35,places=3)
        words=json.loads((self.root/'v1/words.json').read_text())
        self.assertEqual([w['said'] for w in words],['Oi','Kit!']*2)
        self.assertGreaterEqual(words[2]['start'],second['start'])
        with self.assertRaises(OSError):
            el.export(self.job,seq,self.root,self.root/'v1')

    def test_preserve_display(self):
        speech = 'Oi quíti!'
        alignment = dict(characters=list(speech),character_start_times_seconds=[i/10 for i in range(9)],
                         character_end_times_seconds=[i/10 for i in range(1,10)])
        words = el.aligned('Oi Kit!',self.job['pronunciation'],alignment,1,2)
        self.assertEqual(words[-1]['end'],2.9)
        self.assertIn('Oi Kit!',el.subtitles(words))
        self.assertEqual(el.speak('Kit KitKat',self.job['pronunciation']),'quíti KitKat')
        with self.assertRaises(ValueError):
            el.aligned('Wrong!',{},alignment,1,0)

    @patch.object(el,'api')
    def test_plan_and_mismatched_approval_spend_nothing(self,api):
        self.fetch(None)
        self.job['voice_id'] = 'b'*20
        with self.assertRaises(ValueError):
            self.fetch()
        api.assert_not_called()

    @patch.object(el,'api')
    def test_budget(self,api):
        self.lines[0]['estimate'] = 8
        el.write(self.book,self.lines)
        with self.assertRaises(ValueError):
            self.fetch()
        api.assert_not_called()

    @patch.object(el,'api')
    def test_untrained(self,api):
        api.return_value = (dict(name='Test',voice_id='a'*20,category='professional',
                                 fine_tuning={'state':{'eleven_v4':'queued'}}),None,None)
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertEqual(api.call_count,1)
        self.assertEqual(json.loads(self.book.read_text()),self.lines)

    @patch.object(el,'status',return_value=True)
    @patch.object(el,'api',return_value=({'response':'fake'},'4','id'))
    def test_dedup(self,api,status):
        self.fetch()
        self.fetch()
        self.assertEqual(api.call_count,1)
        self.assertEqual(el.ledger.spent(el.ledger.load(self.book)[0]),4)

    @patch.object(el,'status',return_value=True)
    @patch.object(el,'api',side_effect=TimeoutError())
    def test_timeout_is_not_retried(self,api,status):
        with self.assertRaises(TimeoutError):
            self.fetch()
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertEqual(api.call_count,1)
