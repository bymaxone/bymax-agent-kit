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

# A page that answers as a browser does: its canvas refuses a negative radius and stays silent on NaN.
# `film` swallows what a scene raises, as the engine does. The screen stamps a frame with a time already past, and lets
# promises settle between two callbacks of it.
CANVAS = r"""
const assert = require('node:assert/strict')
const frames = require(%s)
class Context {
  constructor(canvas) { this.canvas = canvas }
  arc(x, y, r) { if (r < 0) throw RangeError('negative radius') }
  lineTo() {}
  setLineDash() {}
  get lineWidth() { return this.width }
  set lineWidth(value) { this.width = value }
}
const heard = {}
let due = new Map(), last = 0
const show = async () => {
  const runs = due, stamp = performance.now() - 40
  due = new Map()
  for (const run of runs.values()) {
    run(stamp)
    for (let settled = 0; settled < 20; settled++) await null
  }
}
const scope = {CanvasRenderingContext2D: Context, addEventListener: (name, listen) => { heard[name] = listen },
  performance: {now: () => Math.floor(performance.now() * 10) / 10},
  requestAnimationFrame: run => { if (!due.size) setTimeout(show, 16); due.set(++last, run); return last },
  cancelAnimationFrame: id => due.delete(id)}
frames.installGuard(scope)
const scene = {dataset: {compositionId: 'shot'}}
const g = new Context({closest: () => scene})
const walk = (draw, order = [1, 2, 3, 4]) => {
  const timeline = {totalTime: draw}
  scope.bymaxFrames.watchTimelines({shot: timeline})
  const film = at => { try { timeline.totalTime(Math.round(at * 30)) } catch { /* as the engine does */ } }
  return scope.bymaxFrames.walk(film, order, 30)
}
const found = rows => rows.map(row => [row.frame, row.scene, row.call, row.reason])
"""

# A canvas that can be written on: each letter is 10 wide and 20 tall, on its baseline, and the path is a test of points.
TEXT = r"""
class Writer extends Context {
  constructor(canvas) {
    super(canvas)
    Object.assign(this, {globalAlpha: 1, fillStyle: '#000000', strokeStyle: '#000000',
      globalCompositeOperation: 'source-over', m: {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}})
  }
  measureText(words) {
    const width = 10 * words.length
    return {width, actualBoundingBoxLeft: 0, actualBoundingBoxRight: width, actualBoundingBoxAscent: 20,
      actualBoundingBoxDescent: 0}
  }
  getTransform() { return this.m }
  isPointInPath(x, y, rule) { return this.path([x, y], rule) }
  fillText() {}
  clearRect() {}
  fillRect() {}
  fill() {}
}
scope.CanvasRenderingContext2D = Writer
frames.installGuard(scope)
const p = new Writer({closest: () => scene})
const say = (words, x, y, alpha = 1) => { p.globalAlpha = alpha; p.fillText(words, x, y); p.globalAlpha = 1 }
"""

# The part of a GSAP timeline the engine and the check rely on, so the test needs no network. The engine nudges a
# timeline by a millisecond to make it draw again: like a tween on its first frame, this one does not answer that.
STAND_IN = """window.gsapLike = draw => { let at = 0; return { pause() {}, totalDuration: () => 1,
  totalTime(t, quiet) { const moved = Math.abs(t - at) > .01; if (moved) at = t; if (moved && !quiet) draw(t) } } }
window.__timelines = window.__timelines || {}"""

# A scene script that registers its timeline and then fails.
EARLY = 'window.__timelines.shot = window.gsapLike(() => {}); absent()'


# How a scene's timeline reaches the engine; a scene of any other name registers it at once.
REGISTER = {'unregistered': '', 'untimed': '', 'late': 'setTimeout(() => { window.__timelines.late = tl }, 1500)'}


def film(folder, scenes):
    """Write a 3 s film whose scenes each start at 1 s and draw with `g` on `frame`, their own frame number."""
    (folder / 'compositions').mkdir()
    (folder / 'assets').mkdir()
    (folder / 'assets/shared.js').write_text('const SHARED = 5')
    hosts = ''
    for name, (load, draw) in scenes.items():
        hosts += (f'<div id="{name}" class="clip" data-composition-id="{name}" data-start="1" data-duration="1"'
                  f' data-composition-src="compositions/{name}.html" data-track-index="0"></div>')
        (folder / f'compositions/{name}.html').write_text(
            f'<template><style>#root {{ position: absolute; inset: 0 }}</style>'
            f'<div id="root" data-composition-id="{name}"{" data-no-timeline" if name == "untimed" else ""}>'
            f'<canvas id="{name}-c"></canvas></div>'
            f'<script src="../assets/shared.js"></script><script>'
            f'const g = document.getElementById("{name}-c").getContext("2d"); {load};'
            f'const tl = window.gsapLike(t => {{ const frame = Math.round(t * 30); {draw} }});'
            f'{REGISTER.get(name, f"window.__timelines.{name} = tl")}</script></template>')
    (folder / 'index.html').write_text(
        f'<!doctype html><html><head><script>{STAND_IN}</script></head><body><div data-composition-id="main"'
        f' data-start="0" data-duration="3" data-width="1080" data-height="1920">{hosts}</div>'
        '<script>window.__timelines.main = window.gsapLike(() => {})</script></body></html>')


@unittest.skipUnless(shutil.which('node'), 'Node is required by the frame check')
class FrameCheckTests(unittest.TestCase):
    """The guard, the frame grid and the command each keep a broken frame from passing."""

    def run_js(self, body):
        """Run assertions against the script with a stand-in canvas."""
        answer = subprocess.run(['node', '-'], input=CANVAS % json.dumps(str(SCRIPT)) + body, text=True,
                                capture_output=True)
        self.assertEqual(answer.returncode, 0, answer.stderr)

    def test_reports_what_the_canvas_refuses_or_drops(self):
        """A negative radius, a NaN argument, an Infinity inside a list and a NaN property are each reported."""
        self.run_js(r"""
walk(t => {
  if (t === 1) g.arc(0, 0, -1, 0, 7)
  if (t === 2) g.lineTo(NaN, 1)
  if (t === 3) g.setLineDash([Infinity, 2])
  if (t === 4) g.lineWidth = NaN
  g.arc(0, 0, 3, 0, 7)
}, [0, 1, 2, 3, 4, 5]).then(rows => {
  assert.deepEqual(found(rows).map(row => row.slice(0, 3)),
    [[1, 'shot', 'arc'], [2, 'shot', 'lineTo'], [3, 'shot', 'setLineDash'], [4, 'shot', 'lineWidth']])
  g.lineWidth = 7
  assert.equal(g.lineWidth, 7)
})
""")

    def test_a_phrase_over_another_is_reported_on_its_frames(self):
        """Two phrases on one place are named while both are seen, and only then."""
        self.run_js(TEXT + r"""
walk(t => {
  p.clearRect(0, 0, 1000, 1000)
  if (t < 4) say('Dá pra medir', 50, 100, [1, 1, .5, .05][t])
  if (t > 1) say('Aqueça', 50, 110)
}, [0, 1, 2, 3, 4]).then(rows => assert.deepEqual(found(rows),
  [[2, 'shot', 'fillText', '"Aqueça" is drawn over "Dá pra medir"']]))
""")

    def test_words_that_only_sit_close_are_not_reported(self):
        """Neighbours, the same words twice, a spoken word in its colour and ink that only brushes another all pass."""
        self.run_js(TEXT + r"""
walk(() => {
  p.clearRect(0, 0, 1000, 1000)
  say('Não chuta', 50, 100)
  say('Não chuta', 52, 101)
  say('chuta', 90, 100)
  say('agora', 145, 100)
  say('bola', 50, 119)
  say('longe', 50, 160)
}).then(rows => assert.deepEqual(rows, []))
""")

    def test_a_text_covered_whole_no_longer_counts(self):
        """An opaque card over a text clears its place; a veil, a card with a hole or one over half of it does not."""
        self.run_js(TEXT + r"""
const card = (style, fill) => { p.fillStyle = style; fill(); p.fillStyle = '#000000' }
const covers = [
  () => card('#ffffff', () => p.fillRect(0, 0, 500, 500)),
  () => { p.path = ([x]) => x < 500; card({}, () => p.fill()) },
  () => card('rgba(255, 255, 255, 0.5)', () => p.fillRect(0, 0, 500, 500)),
  () => { p.path = ([x]) => x < 60; card('#ffffff', () => p.fill()) },
  () => { p.path = (at, rule) => rule !== 'evenodd'; card('#ffffff', () => p.fill('evenodd')) },
  () => card('#ffffff', () => p.fillRect(0, 0, 0, 500)),
]
walk(at => {
  p.clearRect(0, 0, 1000, 1000)
  say('Aqueça', 50, 100)
  covers[at]()
  say('medir', 50, 100)
}, [0, 1, 2, 3, 4, 5]).then(rows => assert.deepEqual(rows.map(row => row.frame), [2, 3, 4, 5]))
""")

    def test_a_frame_starts_without_the_texts_of_the_one_before(self):
        """A film that repaints with a picture, or draws one frame twice after clearing it, has no text left over."""
        self.run_js(TEXT + r"""
walk(at => {
  say(['Aqueça', 'medir', 'forte'][at], 50, 100)
  if (at < 2) return
  p.clearRect(0, 0, 1000, 1000)
  say('leve', 50, 100)
}, [0, 1, 2]).then(rows => assert.deepEqual(rows, []))
""")

    def test_a_text_squeezed_into_a_width_ends_there(self):
        """The widest a text may be is the fourth value it is drawn with: what starts after that does not meet it."""
        self.run_js(TEXT + r"""
walk(() => {
  p.fillText('moderado', 50, 100, 40)
  say('forte', 90, 100)
}, [1]).then(rows => assert.deepEqual(rows, []))
""")

    def test_turned_and_scaled_texts_are_compared_where_they_land(self):
        """The box follows the transform: two lines apart before it may meet after it, and the other way round."""
        self.run_js(TEXT + r"""
walk(at => {
  p.clearRect(0, 0, 1000, 1000)
  say('Aqueça', 50, 100)
  p.m = at === 1 ? {a: 1, b: 0, c: 0, d: 1, e: 0, f: -300} : {a: 0, b: 1, c: -1, d: 0, e: 400, f: 0}
  say('medir', 50, at === 1 ? 400 : 100)
  p.m = {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}
}, [1, 2]).then(rows => assert.deepEqual(rows.map(row => row.frame), [1]))
""")

    def test_an_overlap_the_film_asks_for_passes(self):
        """A canvas that says its texts overlap on purpose is not reported, and another canvas is a place of its own."""
        self.run_js(TEXT + r"""
const other = new Writer({closest: () => scene})
walk(at => {
  p.canvas.hasAttribute = name => at === 1 && name === 'data-allow-text-overlap'
  say('Aqueça', 50, 100)
  if (at === 1) say('medir', 50, 100)
  else other.fillText('medir', 50, 100)
}, [1, 2]).then(rows => assert.deepEqual(rows, []))
""")

    def test_an_error_the_film_catches_is_still_reported(self):
        """A scene that swallows the refusal still leaves its frame unfinished."""
        self.run_js(r"""
walk(() => { try { g.arc(0, 0, -1, 0, 7) } catch {} }, [2])
  .then(rows => assert.deepEqual(found(rows), [[2, 'shot', 'arc', 'negative radius']]))
""")

    def test_an_error_the_engine_swallows_is_reported_once(self):
        """An error of the scene's own code names its scene, and a canvas refusal is not counted again as one."""
        self.run_js(r"""
walk(() => { throw Error('boom') }, [2]).then(async rows => {
  assert.deepEqual(found(rows), [[2, 'shot', 'script', 'boom']])
  assert.deepEqual(found(await walk(() => g.arc(0, 0, -1, 0, 7), [2])), [[2, 'shot', 'arc', 'negative radius']])
})
""")

    def test_an_error_raised_after_the_seek_belongs_to_its_frame(self):
        """An error reported in a microtask, or a rejection reported in a later task, is on the frame it comes from."""
        self.run_js(r"""
const later = run => {
  const channel = new MessageChannel()
  channel.port1.onmessage = () => { channel.port1.close(); run() }
  channel.port2.postMessage(0)
}
walk(t => {
  if (t === 2) queueMicrotask(() => heard.error({error: Error('late'), message: 'Uncaught late'}))
  if (t === 3) later(() => heard.unhandledrejection({reason: Error('refused')}))
}).then(rows => assert.deepEqual(found(rows), [[2, 'film', 'script', 'late'], [3, 'film', 'script', 'refused']]))
""")

    def test_a_drawing_left_for_an_animation_frame_is_on_its_frame(self):
        """What a seek leaves for the next frame or the one after is run for that seek, once, unless it is cancelled."""
        self.run_js(r"""
const ask = scope.requestAnimationFrame, broken = () => g.arc(0, 0, -1, 0, 7)
let runs = 0
walk(t => {
  if (t === 1) ask(broken)
  if (t === 2) ask(() => ask(() => g.lineTo(NaN, 1)))
  if (t === 3) scope.cancelAnimationFrame(ask(broken))
  if (t === 4) ask(() => runs++)
}).then(rows => {
  assert.deepEqual(found(rows).map(row => row.slice(0, 3)), [[1, 'shot', 'arc'], [2, 'shot', 'lineTo']])
  assert.equal(runs, 1)
})
""")

    def test_a_drawing_left_for_later_than_that_does_not_pass(self):
        """A chain of frames one longer than those run at once, left by the last frame, is waited for and reported."""
        self.run_js(r"""
const ask = scope.requestAnimationFrame
walk(t => { if (t === 4) ask(() => ask(() => ask(() => g.lineTo(NaN, 1)))) })
  .then(rows => assert.deepEqual(found(rows).map(row => row.slice(0, 3)), [[4, 'shot', 'lineTo']]))
""")

    def test_the_time_a_film_is_given_moves_on_at_every_frame(self):
        """Run early or by the browser, a loop gets a later time each turn, never past the present."""
        self.run_js(r"""
const ask = scope.requestAnimationFrame, given = []
const loop = time => {
  assert.ok(time <= performance.now())
  given.push(time)
  if (given.length < 40) ask(loop)
}
scope.performance.now = () => performance.now() + 1e6
ask(loop)
const pause = () => new Promise(done => setTimeout(done, 25))
scope.bymaxFrames.walk(pause, [1, 2, 3, 4], 30)
  .then(() => assert.ok(given.length > 8 && given.every((time, at) => at === 0 || time > given[at - 1])))
""")

    def test_the_callbacks_of_one_frame_are_given_the_same_time(self):
        """Two drawings asked for the same frame agree on its time, whether the browser runs them or they run early."""
        self.run_js(r"""
const ask = scope.requestAnimationFrame, given = []
const seek = at => new Promise(done => {
  ask(time => { given.push(time); done() })
  ask(time => given.push(time))
  if (at > .05) done()
})
scope.bymaxFrames.walk(seek, [1, 2], 30).then(() => {
  assert.equal(given.length, 4)
  assert.equal(given[0], given[1])
  assert.equal(given[2], given[3])
  assert.ok(given[2] > given[1])
})
""")

    def test_a_seek_that_waits_for_an_animation_frame_ends(self):
        """A film may hold its seek until the screen drew: the frame it waits for comes, and is not run again."""
        self.run_js(r"""
let runs = 0
const seek = () => new Promise(done => scope.requestAnimationFrame(() => { runs++; g.lineTo(NaN, 1); done() }))
scope.bymaxFrames.walk(seek, [1, 2], 30).then(rows => {
  assert.deepEqual(rows.map(row => row.frame), [1, 2])
  assert.equal(runs, 2)
  process.exit(0)
})
setTimeout(() => { throw Error('the seek never ended') }, 2000)
""")

    def test_a_layer_drawn_while_loading_is_kept(self):
        """What a scene draws once, before any frame, is there to be read before the walk."""
        self.run_js(r"""
g.lineTo(NaN, 1)
assert.deepEqual(scope.bymaxFrames.take().map(row => row.call), ['lineTo'])
assert.deepEqual(scope.bymaxFrames.take(), [])
""")

    def test_frames_run_to_the_end_and_back(self):
        """Every frame of the film is walked both ways, and a length that falls on a frame gains none."""
        self.run_js(r"""
assert.deepEqual(frames.framesOf(.1, 30), {count: 3, order: [0, 1, 2, 2, 1, 0]})
assert.equal(frames.framesOf(.11, 30).count, 4)
assert.equal(frames.framesOf(.001, 30).count, 1)
""")

    def test_neighbouring_frames_share_a_row(self):
        """The same problem on frames in a row is one line, met both ways it counts once, and a gap starts another."""
        self.run_js(r"""
const row = frame => ({scene: 'shot', frame, call: 'arc', reason: 'negative radius'})
const rows = frames.group([null, 4, 5, 9, 9, 5, 4, 0].map(row))
assert.deepEqual(rows.map(({first, last}) => [first, last]), [[null, null], [0, 0], [4, 5], [9, 9]])
""")

    def test_a_film_that_cannot_be_checked_never_passes(self):
        """A missing engine, one without the parts used, a missing film and a wrong option leave with 2, not a pass."""
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'engine/node_modules/hyperframes/dist').mkdir(parents=True)
            empty, ready = Path(folder) / 'empty', Path(folder) / 'ready'
            empty.mkdir()
            ready.mkdir()
            (ready / 'index.html').write_text('')
            for args, reason in (([empty, '--engine', empty], 'no engine in'), ([empty], 'no index.html'),
                                 ([ready], 'has no bundleWithLocalizedFonts'), ([ready, '--fps', '0'], '--fps must be'),
                                 ([ready, '--fast'], 'unknown argument')):
                with self.subTest(reason=reason):
                    answer = subprocess.run(['node', SCRIPT, *args], text=True, capture_output=True)
                    self.assertEqual(answer.returncode, 2)
                    self.assertIn(reason, answer.stderr)
                    self.assertEqual(answer.stdout, '')

    @unittest.skipUnless(ENGINE, 'set BYMAX_VIDEO_ENGINE to an installed engine to use its browser')
    def test_a_film_opens_as_the_engine_opens_it(self):
        """In the engine's page, each broken scene is named at the film's frames and a sound film passes."""
        tall = 'g.arc(5, 5, 1000 - document.getElementById("root").clientHeight, 0, 7)'
        cases = (
            ('two scenes share a script by a path of their own', {'one': ('', 'g.arc(5, 5, SHARED, 0, 7)'),
                                                                  'two': ('', 'g.arc(5, 5, SHARED, 0, 7)')}, []),
            ("a scene's first frame and one inside it", {'shot': ('', """if (frame === 0) g.arc(5, 5, -1, 0, 7)
                if (frame === 12) g.lineTo(NaN, 5)""")}, [('arc', 30), ('lineTo', 42)]),
            ('a radius negative only at the film size', {'shot': ('', f'if (frame === 3) {tall}')}, [('arc', 33)]),
            ('a layer drawn once while loading', {'shot': ('g.lineTo(NaN, 5)', '')}, [('lineTo', None)]),
            ('a drawing left for the next frame', {'shot': ('', """if (frame === 3)
                requestAnimationFrame(() => g.arc(5, 5, -1, 0, 7))""")}, [('arc', 33)]),
            ('a seek that waits for the screen', {'shot': ("""addEventListener('hf-seek', seek =>
                seek.detail.waitUntil(new Promise(requestAnimationFrame)))""", 'if (frame === 3) g.lineTo(NaN, 5)')},
             [('lineTo', 33)]),
            ('a still scene that says it has no timeline', {'untimed': ('', '')}, []),
            ('a timeline registered once its data arrived', {'late': ('', 'if (frame === 3) g.lineTo(NaN, 5)')},
             [('lineTo', 33)]),
            ('a phrase that enters before the last one has left', {'shot': ('g.font = "40px sans-serif"', """
                g.clearRect(0, 0, 300, 150); if (frame < 6) g.fillText('medir', 10, 60)
                if (frame > 3) g.fillText('Aqueça', 10, 70)""")}, [('fillText', 34)]),
            ('an error of the scene itself', {'shot': ('', 'if (frame === 6) throw Error("boom")')}, [('script', 36)]),
        )
        for name, scenes, expected in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                film(Path(folder), scenes)
                answer = subprocess.run(['node', SCRIPT, folder, '--engine', ENGINE, '--json'], text=True,
                                        capture_output=True)
                self.assertEqual(answer.returncode, 1 if expected else 0, answer.stderr)
                report = json.loads(answer.stdout)
                self.assertEqual([(row['call'], row['first']) for row in report['broken']], expected)
                self.assertEqual(report['frames'], 90)

    @unittest.skipUnless(ENGINE, 'set BYMAX_VIDEO_ENGINE to an installed engine to use its browser')
    def test_a_scene_on_frames_of_its_own_is_run(self):
        """A scene with no timeline that draws in a loop of animation frames gets two of them at every seek."""
        loop = ('let turns = 0; const loop = () => { if (++turns === 300) g.lineTo(NaN, 5);'
                ' requestAnimationFrame(loop) }; loop()')
        with tempfile.TemporaryDirectory() as folder:
            film(Path(folder), {'untimed': (loop, '')})
            answer = subprocess.run(['node', SCRIPT, folder, '--engine', ENGINE, '--json'], text=True,
                                    capture_output=True)
            self.assertEqual(answer.returncode, 1, answer.stderr)
            self.assertEqual([row['call'] for row in json.loads(answer.stdout)['broken']], ['lineTo'])

    @unittest.skipUnless(ENGINE, 'set BYMAX_VIDEO_ENGINE to an installed engine to use its browser')
    def test_a_film_the_engine_would_not_animate_is_not_a_pass(self):
        """No timeline, a script that fails while loading and a start that is no number leave with 2 and say why."""
        for scenes, start, reason in (({'unregistered': ('', '')}, '1', 'no timeline is registered for "unregistered"'),
                                      ({'shot': (EARLY, '')}, '1', 'absent is not defined'),
                                      ({'shot': ('', '')}, 'later', 'shot: data-start must be a number')):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as folder:
                film(Path(folder), scenes)
                index = Path(folder, 'index.html')
                index.write_text(index.read_text().replace('data-start="1"', f'data-start="{start}"'))
                answer = subprocess.run(['node', SCRIPT, folder, '--engine', ENGINE], text=True, capture_output=True)
                self.assertEqual((answer.returncode, answer.stdout), (2, ''))
                self.assertIn(reason, answer.stderr)


if __name__ == '__main__':
    unittest.main()
