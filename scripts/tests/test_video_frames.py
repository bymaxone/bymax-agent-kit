"""Frame check regression layer: no frame that stops half way, or is given a value that is not a number, passes."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / 'plugins/bymax-video/scripts/video-frames.cjs'
ENGINE = os.environ.get('BYMAX_VIDEO_ENGINE', '')

# A canvas type that answers as a browser does: it refuses a negative radius and stays silent on NaN.
CANVAS = r"""
const assert = require('node:assert/strict')
const frames = require(%s)
class Context {
  arc(x, y, r) { if (r < 0) throw RangeError('negative radius') }
  lineTo() {}
  setLineDash() {}
  get lineWidth() { return this.width }
  set lineWidth(value) { this.width = value }
}
const scope = {CanvasRenderingContext2D: Context}
frames.installGuard(scope)
const g = new Context()
const timeline = draw => ({at: 0, paused: false, pause() { this.paused = true }, totalDuration: () => 1,
  totalTime(t, quiet) { const moved = t !== this.at; this.at = t; if (moved && !quiet) draw(t) }})
const walk = (draw, times) => {
  const film = timeline(draw)
  scope.bymaxFrames.wind(film)
  assert.ok(film.paused)
  return scope.bymaxFrames.walk(film, times.map((at, frame) => ({frame, at})))
}
"""

PAGE = """<!doctype html><body>
<div data-composition-id="main" data-start="0" data-duration="4">
<div data-composition-id="shot" data-composition-src="compositions/shot.html" data-start="2" data-duration="1"></div>
</div><script>
/* The part of a GSAP timeline the check relies on, so the test needs no network. */
window.gsapLike = draw => { let at = 0; return { pause() {}, totalDuration: () => 4,
  totalTime(t, quiet) { const moved = t !== at; at = t; if (moved && !quiet) draw(t) } } }
window.__timelines = { main: window.gsapLike(() => {}) }
</script></body>"""

SHOT = """<template><div data-composition-id="shot"><canvas id="c"></canvas></div><script>
const g = document.getElementById('c').getContext('2d')
window.__timelines['shot'] = window.gsapLike(t => {
  const frame = Math.round(t * 30)
  if (frame === %d) g.arc(5, 5, -1, 0, 7)
  if (frame === %d) g.lineTo(NaN, 5)
})
</script></template>"""


@unittest.skipUnless(shutil.which('node'), 'Node is required by the frame check')
class FrameCheckTests(unittest.TestCase):
    """The guard, the frame grid and the command each keep a broken frame from passing."""

    def run_js(self, body):
        """Run assertions against the script with a stand-in canvas."""
        answer = subprocess.run(['node', '-'], input=CANVAS % json.dumps(str(SCRIPT)) + body, text=True,
                                capture_output=True)
        self.assertEqual(answer.returncode, 0, answer.stderr)

    def test_reports_what_the_canvas_refuses_or_drops(self):
        """A negative radius, a NaN argument and a NaN property are each reported on their frame."""
        self.run_js(r"""
const rows = walk(t => {
  if (t === .1) g.arc(0, 0, -1, 0, 7)
  if (t === .2) g.lineTo(NaN, 1)
  if (t === .3) g.setLineDash([Infinity, 2])
  if (t === .4) g.lineWidth = NaN
  g.arc(0, 0, 3, 0, 7)
}, [.05, .1, .2, .3, .4, .5])
assert.deepEqual(rows.map(row => [row.frame, row.problems.map(p => p.call)]),
  [[1, ['arc']], [2, ['lineTo']], [3, ['setLineDash']], [4, ['lineWidth']]])
g.lineWidth = 7
assert.equal(g.lineWidth, 7)
""")

    def test_an_error_the_film_catches_is_still_reported(self):
        """A scene that swallows the refusal still leaves its frame unfinished."""
        self.run_js(r"""
const rows = walk(() => { try { g.arc(0, 0, -1, 0, 7) } catch {} }, [.1])
assert.equal(rows.length, 1)
""")

    def test_a_script_error_is_reported_once(self):
        """An error of the film's own code is one problem, and a canvas refusal is not counted again as one."""
        self.run_js(r"""
assert.deepEqual(walk(() => { throw Error('boom') }, [.1])[0].problems, [{call: 'script', reason: 'boom'}])
assert.deepEqual(walk(() => g.arc(0, 0, -1, 0, 7), [.1])[0].problems, [{call: 'arc', reason: 'negative radius'}])
""")

    def test_the_first_frame_is_drawn(self):
        """A timeline standing at 0 ignores a seek to 0, so the walk starts from its end."""
        self.run_js(r"""
assert.equal(walk(t => { if (t === 0) g.arc(0, 0, -1, 0, 7) }, [0, .1]).length, 1)
""")

    def test_frames_follow_the_film_grid(self):
        """A scene is checked at the film's frames while it is on screen, in its own time, with no frame shared."""
        self.run_js(r"""
const grid = (start, end) => frames.framesOf({start, end}, 30)
assert.deepEqual(grid(2, 2.1).map(row => row.frame), [60, 61, 62])
assert.equal(grid(2, 2.1)[0].at, 0)
assert.deepEqual(grid(.1, .2).map(row => row.frame), [3, 4, 5])
assert.deepEqual(grid(.2, .3).map(row => row.frame), [6, 7, 8])
assert.ok(Math.abs(grid(.05, .2)[0].at - (2 / 30 - .05)) < 1e-9)
""")

    def test_neighbouring_frames_share_a_row(self):
        """The same problem on frames in a row is one line, and a gap starts another."""
        self.run_js(r"""
const problems = [{call: 'arc', reason: 'negative radius'}]
const rows = frames.group([4, 5, 9].map(frame => ({scene: 'main', frame, problems})))
assert.deepEqual(rows.map(row => [row.first, row.last]), [[4, 5], [9, 9]])
""")

    def test_a_film_that_cannot_be_checked_never_passes(self):
        """A missing engine, a missing film and a wrong option leave with 2, not with a pass."""
        with tempfile.TemporaryDirectory() as folder:
            engine = Path(folder) / 'engine'
            (engine / 'node_modules/hyperframes').mkdir(parents=True)
            film = Path(folder) / 'film/project'
            film.mkdir(parents=True)
            for args, reason in ((['--engine', str(film)], 'no engine in'), ([], 'no index.html'),
                                 (['--fps', '0'], '--fps must be'), (['--fast'], 'unknown argument')):
                with self.subTest(args=args):
                    answer = subprocess.run(['node', SCRIPT, film, *args], text=True, capture_output=True)
                    self.assertEqual(answer.returncode, 2)
                    self.assertIn(reason, answer.stderr)
                    self.assertEqual(answer.stdout, '')

    @unittest.skipUnless(ENGINE, 'set BYMAX_VIDEO_ENGINE to an installed engine to use its browser')
    def test_a_scene_file_in_the_browser(self):
        """In the engine's browser, a scene file's broken frames are reported at the film's own frame numbers."""
        with tempfile.TemporaryDirectory() as folder:
            film = Path(folder)
            (film / 'compositions').mkdir()
            (film / 'index.html').write_text(PAGE)
            for broken, expected in (((0, 12), [('arc', 60), ('lineTo', 72)]), ((-1, -1), [])):
                (film / 'compositions/shot.html').write_text(SHOT % broken)
                answer = subprocess.run(['node', SCRIPT, film, '--engine', ENGINE, '--json'], text=True,
                                        capture_output=True)
                report = json.loads(answer.stdout)
                self.assertEqual([(row['call'], row['first']) for row in report['broken']], expected)
                self.assertEqual(answer.returncode, 1 if expected else 0)
                self.assertEqual(report['frames'], 150)


if __name__ == '__main__':
    unittest.main()
