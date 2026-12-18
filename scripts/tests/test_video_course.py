"""Course regression layer. Exercise ink containment, obstruction and safe output failures."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'plugins/bymax-video/scripts'
SPEC = importlib.util.spec_from_file_location('course', SCRIPTS / 'video-course.py')
COURSE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COURSE)


class CourseTests(unittest.TestCase):
    """Only measured frames and synchronized inputs can reach delivery."""

    def test_refuses_existing_delivery(self):
        """A rebuild must not replace a directory belonging to another lesson."""
        with tempfile.TemporaryDirectory() as folder:
            answer = subprocess.run([sys.executable, SCRIPTS / 'video-course.py',
                                     'render', 'missing', '--out', folder], capture_output=True)
            self.assertNotEqual(answer.returncode, 0)
            self.assertIn(b'new output directory', answer.stderr)

    def test_subtitles(self):
        """A readable subtitle still fails if its text differs or if it outlives the film."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'lesson.srt'
            path.write_text('1\n00:00:00,000 --> 00:00:02,000\nListen\n')
            plan = dict(subtitles=str(path), cues=[[0, 2, 'Listen']])
            COURSE._captions(plan, 3)
            with self.assertRaisesRegex(ValueError, 'outside'):
                COURSE._captions(plan, 1)
            plan['cues'][0][2] = 'Watch'
            with self.assertRaisesRegex(ValueError, 'differ'):
                COURSE._captions(plan, 3)

    def test_subtitle_milliseconds(self):
        """Canvas cues equal to the SRT in milliseconds pass whatever their float spelling."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'lesson.srt'
            path.write_text('1\n00:00:01,118 --> 00:00:03,000\nListen\n')
            COURSE._captions(dict(subtitles=str(path), cues=[[1.118, 3, 'Listen']]), 5)
            with self.assertRaisesRegex(ValueError, 'differ'):
                COURSE._captions(dict(subtitles=str(path), cues=[[1.119, 3, 'Listen']]), 5)

    @unittest.skipUnless(shutil.which('node'), 'Node required by Canvas renderer')
    def test_geometry(self):
        """Text past its padded panel, a reserved box or the safe frame fails."""
        program = r"""
const assert = require('node:assert/strict')
const matrix = {a:1,b:0,c:0,d:1,e:0,f:0}
const ctx = {canvas:{width:1920,height:1080},getTransform:()=>matrix,globalAlpha:1,
  measureText:t=>({width:t.length*16,actualBoundingBoxLeft:0,actualBoundingBoxRight:t.length*16,
    actualBoundingBoxAscent:22,actualBoundingBoxDescent:4}),fillText(){},strokeText(){}}
const guard = require('./course-layout.js').create(ctx,20)
const label = 'FINAL.MP4     /     12 S'
function chip(w) {
  guard.begin(6010)
  guard.panel('badge',[71,63,w,74],15,()=>ctx.fillText(label,112,111))
}
assert.throws(()=>chip(427),/Frame 6010.*overflow/)
chip(guard.width(label,41))
assert.equal(guard.end().texts,1)
guard.begin(2)
guard.reserve('capture',30,100,1000,300)
assert.throws(()=>ctx.fillText('text',52,132),/overlap/)
guard.begin(3)
ctx.fillText('text',50,130)
assert.throws(()=>guard.reserve('caption',45,105,500,80),/overlap/)
assert.throws(()=>ctx.fillText('more',45,132),/overlap/)
matrix.e=1800
assert.throws(()=>ctx.fillText('edge',80,200),/outside/)
guard.begin(4)
matrix.e=50
matrix.a=2
guard.panel('box',[0,100,100,50],5,()=>ctx.fillText('pass',10,130))
assert.deepEqual(guard.end(),{items:2,texts:1})
guard.begin(5)
assert.throws(()=>ctx.strokeText('outside',-100,20),/Frame 5.*strokeText/)
guard.begin(7)
Object.assign(matrix,{a:.5,d:.5,e:0,f:0})
guard.panel('zoomed',[100,100,94,56],15,()=>ctx.fillText('abcd',115,137))
guard.begin(8)
assert.throws(()=>guard.panel('tight',[100,100,94,56],15,()=>ctx.fillText('abcd',110,137)),/Frame 8.*overflow/)
const turn = Math.SQRT1_2
Object.assign(matrix,{a:turn,b:turn,c:-turn,d:turn,e:400,f:300})
guard.begin(9)
guard.panel('turned',[0,0,100,100],10,()=>ctx.fillText('a',40,60))
guard.begin(10)
assert.throws(()=>guard.panel('turned',[0,0,100,100],10,()=>ctx.fillText('a',-10,62)),/Frame 10.*overflow/)
guard.begin(15)
assert.throws(()=>guard.panel('turned',[0,0,100,100],10,()=>ctx.fillText('a',40,110)),/Frame 15.*overflow/)
Object.assign(matrix,{a:1,b:0,c:.6,d:1,e:300,f:300})
guard.begin(11)
guard.panel('skewed',[0,0,100,100],10,()=>ctx.fillText('a',70,80))
guard.begin(12)
assert.throws(()=>guard.panel('skewed',[0,0,100,100],10,()=>ctx.fillText('a',75,40)),/Frame 12.*overflow/)
Object.assign(matrix,{a:-1,b:0,c:0,d:1,e:600,f:300})
guard.begin(13)
guard.panel('mirrored',[0,0,100,100],10,()=>ctx.fillText('a',20,60))
guard.begin(14)
Object.assign(matrix,{a:0,b:0,c:0,d:0,e:600,f:300})
assert.throws(()=>guard.panel('flat',[0,0,100,100],10,()=>ctx.fillText('a',20,60)),/Frame 14.*invalid panel/)
"""
        subprocess.run(['node', '-e', program], cwd=SCRIPTS, check=True)
