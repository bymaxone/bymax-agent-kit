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
  strokeText() {}
  clearRect() {}
  fillRect() {}
  fill() {}
  drawImage() {}
  putImageData() {}
  save() {}
  restore() {}
  clip() {}
  reset() {}
}
// The sheet a picture or a gradient is painted on again: what was painted last says how opaque each of its points is.
class Sheet {
  setTransform() {}
  rect() {}
  set fillStyle(paint) { this.paint = paint }
  fill() { this.shown = this.paint }
  drawImage(picture) { this.shown = picture }
  getImageData(x, y, width, height) {
    if (this.shown.foreign) throw Error('read from another site')
    const data = new Uint8ClampedArray(width * height * 4)
    for (let at = 0; at < width * height; at++) data[at * 4 + 3] = this.shown.alpha(at % width, Math.floor(at / width))
    return {data}
  }
}
class Layer {
  getContext() { return new Sheet() }
  transferToImageBitmap() {}
}
class Node { setAttribute() {} removeAttribute() {} hasAttribute(name) { return name === 'HEIGHT' } }
class Screen extends Node {
  get width() { return this.wide }
  set width(value) { this.wide = value }
}
Object.assign(scope, {Element: Node, CanvasRenderingContext2D: Writer, OffscreenCanvasRenderingContext2D: Sheet,
  OffscreenCanvas: Layer, HTMLCanvasElement: Screen})
frames.installGuard(scope)
const p = new Writer({closest: () => scene, width: 1080, height: 1920})
const say = (words, x, y, alpha = 1) => { p.globalAlpha = alpha; p.fillText(words, x, y); p.globalAlpha = 1 }
/** The covers after which a text is still seen: each is drawn over one text, and a second one follows. */
const seenAfter = async covers => {
  const rows = await walk(at => {
    p.reset()
    say('Aqueça', 50, 100)
    covers[at]()
    say('medir', 50, 100)
  }, covers.map((_, at) => at))
  return rows.map(row => row.frame)
}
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
        """An opaque card over a text clears its place; a veil, one over half of it and one with a hole do not."""
        self.run_js(TEXT + r"""
const card = (style, fill) => () => { p.fillStyle = style; fill(); p.fillStyle = '#000000' }
const shape = (path, ...rule) => () => { p.path = path; p.fill(...rule) }
seenAfter([
  card('#ffffff', () => p.fillRect(0, 0, 500, 500)),
  card('#ffffff', shape(([x]) => x < 500)),
  card('rgba(255, 255, 255, 0.5)', () => p.fillRect(0, 0, 500, 500)),
  card('#ffffff', shape(([x]) => x < 60)),
  card('#ffffff', shape((at, rule) => rule !== 'evenodd', 'evenodd')),
  card('#ffffff', () => p.fillRect(0, 0, 0, 500)),
  card('#ffffff', shape(([x, y]) => Math.hypot(x - 80, y - 90) > 8)),
  card('#ffffff', () => { p.globalCompositeOperation = 'multiply'; p.fillRect(0, 0, 500, 500)
    p.globalCompositeOperation = 'source-over' }),
  card('#ffffff', shape(([, y]) => y > 85)),
  card('color(srgb 1 1 1 / 0.5)', () => p.fillRect(0, 0, 500, 500)),
  card('oklch(1 0 0 / 0.5)', () => p.fillRect(0, 0, 500, 500)),
]).then(frames => assert.deepEqual(frames, [2, 3, 4, 5, 6, 7, 8, 9, 10]))
""")

    def test_a_picture_or_a_gradient_covers_only_where_it_is_opaque(self):
        """What lets the text through anywhere leaves it standing, and so does a picture that stops before its end."""
        self.run_js(TEXT + r"""
const opaque = {alpha: () => 255, width: 400, height: 300}, holed = {...opaque, alpha: x => x > 40 && x < 50 ? 0 : 255}
const gradient = paint => () => { p.fillStyle = paint; p.fillRect(0, 0, 500, 500); p.fillStyle = '#000000' }
seenAfter([
  () => p.drawImage(opaque, 0, 0),
  () => p.drawImage(opaque, 0, 0, 500, 500),
  () => p.drawImage(opaque, 9, 9, 9, 9, 0, 0, 500, 500),
  () => p.drawImage({...opaque, foreign: true}, 0, 0),
  () => p.drawImage({alpha: () => 255, videoWidth: 400, videoHeight: 300, width: 0, height: 0}, 0, 0),
  gradient(opaque),
  () => p.drawImage(holed, 0, 0),
  () => p.drawImage(opaque, 0, 0, 70, 500),
  () => p.drawImage(opaque, 0, 0, 500, 500, 0, 0, 70, 500),
  () => { p.globalAlpha = .5; p.drawImage(opaque, 0, 0) },
  gradient(holed),
]).then(frames => assert.deepEqual(frames, [6, 7, 8, 9, 10]))
""")

    def test_a_cover_reaches_no_further_than_its_clip(self):
        """A text that stands beyond the clip stays until the clip is lifted; one drawn inside it can be covered."""
        self.run_js(TEXT + r"""
const card = () => { p.fillStyle = '#ffffff'; p.fillRect(0, 0, 500, 500); p.fillStyle = '#000000' }
const clip = path => { p.path = path; p.clip() }
const narrow = ([x]) => x < 60, wide = ([x]) => x < 500
seenAfter([
  () => { p.save(); clip(wide); card(); p.restore() },
  () => { p.save(); clip(narrow); p.restore(); card() },
  () => { p.save(); clip(narrow); p.putImageData({width: 500, height: 500}, 0, 0); p.restore() },
  () => { p.clearRect(0, 0, 500, 500); clip(narrow); say('forte', 50, 100); card() },
  () => { p.save(); clip(narrow); card(); p.restore() },
  () => { p.save(); clip(narrow); clip(wide); card(); p.restore() },
  () => { clip(narrow); p.save(); p.restore(); card() },
  () => { clip(narrow); p.restore(); card() },
  () => { p.reset(); p.save(); say('leve', 50, 100); clip(narrow); p.restore(); card() },
]).then(frames => assert.deepEqual(frames, [4, 5, 6, 7]))
""")

    def test_a_canvas_emptied_another_way_has_no_text(self):
        """A reset, a new size and pixels put in the place of the text each leave nothing to overlap."""
        self.run_js(TEXT + r"""
const pixels = {width: 500, height: 500}
p.canvas = Object.assign(new Screen(), {closest: () => scene, height: 1920})
p.canvas.width = 1080
seenAfter([
  () => p.reset(),
  () => { p.canvas.width = 1080 },
  () => p.putImageData(pixels, 0, 0),
  () => { p.m = {...p.m, e: 900}; p.globalAlpha = .5; p.putImageData(pixels, 0, 0); p.m = {...p.m, e: 0} },
  () => { p.globalCompositeOperation = 'copy'; p.fillRect(900, 900, 5, 5); p.globalCompositeOperation = 'source-over' },
  () => { p.globalCompositeOperation = 'copy'; say('leve', 900, 900); p.globalCompositeOperation = 'source-over' },
  () => p.canvas.setAttribute('width', 1080),
  () => p.canvas.removeAttribute('HEIGHT'),
  () => { p.globalCompositeOperation = 'destination-out'; p.fillRect(0, 0, 500, 500)
    p.globalCompositeOperation = 'source-over' },
  () => p.putImageData(pixels, 300, 0),
  () => p.putImageData(pixels, 0, 0, 0, 0, 60, 500),
  () => p.canvas.setAttribute('class', 'wide'),
  () => p.putImageData({width: 10, height: 10}, 0, 0, 0, 0, 500, 500),
  () => p.canvas.removeAttribute('width'),
]).then(frames => assert.deepEqual(frames, [9, 10, 11, 12, 13])).then(() => {
  const layer = Object.assign(new Layer(), {width: 1080, height: 1920})
  p.canvas = layer
  const narrow = () => { p.path = ([x]) => x < 60; p.clip() }
  return seenAfter([
    () => layer.transferToImageBitmap(),
    () => { p.save(); layer.transferToImageBitmap(); say('leve', 50, 100); narrow(); p.restore()
      p.clearRect(0, 0, 500, 500) },
  ])
}).then(frames => assert.deepEqual(frames, []))
""")

    def test_a_picture_made_of_letters_is_read_in_time(self):
        """Letters by the thousand and a word far larger than the frame name nothing, and do not slow the check."""
        self.run_js(TEXT + r"""
const started = performance.now()
walk(() => {
  p.clearRect(0, 0, 2000, 4000)
  for (let at = 0; at < 10800; at++) say('01/+-#%@'[at * 7 % 8], at % 90 * 12, Math.floor(at / 90) * 24)
  p.m = {a: 3e4, b: 0, c: 0, d: 3e4, e: 3000, f: 9e5}
  say('perto', 0, 0)
  p.m = {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}
}, [1]).then(rows => {
  assert.deepEqual(rows, [])
  assert.ok(performance.now() - started < 1200)
})
""")

    def test_texts_far_apart_or_far_outside_are_told_apart(self):
        """Long texts meet wherever they cross, and two texts wholly outside the canvas are not seen."""
        self.run_js(TEXT + r"""
walk(at => {
  if (at === 1) { say('a'.repeat(90), 0, 500); p.m = {a: 0, b: 1, c: -1, d: 0, e: 700, f: 0}; say('b'.repeat(90), 0, 0) }
  p.m = {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}
  if (at === 2) { say('fora', 9000, 100); say('longe', 9100, 100); say('acima', -9000, -900); say('alto', -9000, -800) }
  if (at === 3) { say('fora', 9000, 100); say('longe', 9020, 100) }
  if (at === 4) { say('borda', 1060, 900); say('canto', 1060, 900) }
}, [1, 2, 3, 4]).then(rows => assert.deepEqual(rows.map(row => row.frame), [1, 4]))
""")

    def test_a_text_stays_from_one_frame_to_the_next(self):
        """What no frame wiped is still on the canvas: a title drawn while loading, or the phrase of a frame before."""
        self.run_js(TEXT + r"""
say('Aqueça', 50, 100)
say('forte', 50, 500)
walk(at => {
  if (at === 1) say('leve', 50, 300)
  if (at === 2) say('medir', 50, 100)
  if (at === 3) p.clearRect(0, 0, 1000, 200)
  if (at > 3) say('bola', 50, 100)
  if (at === 5) say('longe', 50, 500)
}, [1, 2, 3, 4, 5]).then(rows => assert.deepEqual(found(rows), [
  [2, 'shot', 'fillText', '"medir" is drawn over "Aqueça"'],
  [5, 'shot', 'fillText', '"longe" is drawn over "forte"'],
]))
""")

    def test_a_text_leaves_a_canvas_wiped_in_any_way(self):
        """A wipe in parts, a veil laid on every frame and one that stops at the edge of the canvas all end a text."""
        self.run_js(TEXT + r"""
const veil = (alpha, times) => { p.fillStyle = `rgba(0, 0, 0, ${alpha})`
  for (let turn = 0; turn < times; turn++) p.fillRect(0, 0, 1080, 1920)
  p.fillStyle = '#000000' }
const half = {alpha: () => 128, width: 1080, height: 1920}, narrow = ([x]) => x < 80
seenAfter([
  () => { p.clearRect(0, 0, 80, 500); p.clearRect(80, 0, 500, 500) },
  () => { p.save(); p.path = narrow; p.clip(); p.clearRect(0, 0, 500, 500); p.restore()
    p.clearRect(80, 0, 500, 500) },
  () => veil(.5, 3),
  () => { for (let turn = 0; turn < 3; turn++) p.drawImage(half, 0, 0) },
  () => { p.clearRect(0, 0, 500, 500); say('leve', 50, 100, .4); veil(.7, 1) },
  () => { p.clearRect(0, 0, 80, 500); p.clearRect(0, 0, 80, 500) },
  () => veil(.5, 2),
]).then(async frames => {
  assert.deepEqual(frames, [5, 6])
  p.reset()
  say('Aqueça', 1050, 10)
  say('forte', -20, 1930)
  say('longe', 1079, 500)
  p.clearRect(0, 0, 1080, 1920)
  assert.deepEqual(await walk(() => {
    say('medir', 1050, 10); say('bola', -20, 1930); say('perto', 1060, 500)
  }, [99]), [])
})
""")

    def test_a_mask_leaves_only_what_it_reaches(self):
        """A mask ends a text beside it or under a faint paint; one it holds, cuts out or recolours is still read."""
        self.run_js(TEXT + r"""
const mask = (kind, draw, paint = '#ffffff') => () => {
  p.globalCompositeOperation = kind; p.fillStyle = paint; draw()
  p.globalCompositeOperation = 'source-over'; p.fillStyle = '#000000' }
const over = () => p.fillRect(0, 0, 500, 500), beside = () => p.fillRect(500, 0, 500, 500)
seenAfter([
  mask('destination-in', beside),
  mask('destination-in', () => { over(); over(); over() }, 'rgba(0, 0, 0, 0.5)'),
  mask('source-in', over, 'rgba(0, 0, 0, 0.1)'),
  mask('destination-atop', beside),
  mask('destination-in', () => p.drawImage({alpha: () => 0, width: 500, height: 500}, 0, 0)),
  mask('source-out', beside),
  mask('source-in', () => say('leve', 900, 900)),
  mask('destination-in', over),
  mask('lighter', over),
  mask('destination-over', over),
  mask('source-out', over),
  mask('source-atop', over),
]).then(frames => assert.deepEqual(frames, [7, 8, 9, 10, 11]))
""")

    def test_a_text_wiped_in_part_is_met_where_it_is_left(self):
        """A phrase over the wiped part of another meets nothing, and one over the rest does."""
        self.run_js(TEXT + r"""
walk(at => {
  p.reset()
  say('a'.repeat(40), 0, 100)
  p.clearRect(0, 0, 200, 500)
  say('bola', at === 1 ? 50 : 250, 100)
}, [1, 2]).then(rows => assert.deepEqual(rows.map(row => row.frame), [2]))
""")

    def test_going_back_a_later_frame_has_left_nothing(self):
        """The frames are also drawn from the last to the first, where a canvas shows what is not drawn yet."""
        self.run_js(TEXT + r"""
walk(at => {
  if (at < 3) return say('Aqueça', 50, 100)
  p.clearRect(0, 0, 500, 500)
  say('medir', 50, 100)
}, [1, 2, 3, 3, 2, 1]).then(rows => assert.deepEqual(rows, []))
""")

    def test_a_text_drawn_again_keeps_what_is_left_of_the_first(self):
        """Inside a clip only that part is drawn again and adds its ink, and what was wiped is back."""
        self.run_js(TEXT + r"""
const wipe = (...box) => p.clearRect(...box)
const veil = (ink = .7) => {
  p.fillStyle = `rgba(0, 0, 0, ${ink})`; p.fillRect(0, 0, 500, 500); p.fillStyle = '#000000'
}
walk(at => {
  p.reset()
  say('Aqueça', 50, 100, at === 2 ? .2 : 1)
  if (at === 1) { p.save(); p.path = ([x]) => x < 80; p.clip()
    say('Aqueça', 50, 100); wipe(0, 0, 500, 500); p.restore() }
  if (at === 2) { say('Aqueça', 50, 100); veil() }
  if (at === 3) { wipe(0, 0, 90, 500); say('Aqueça', 50, 100); wipe(90, 0, 500, 500) }
  if (at === 4) { say('Aqueça', 50, 100); wipe(0, 0, 500, 500) }
  if (at === 5) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .25); say('Aqueça', 50, 100, .25); veil(.5) }
  if (at === 6) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .1); say('Aqueça', 50, 100, .1) }
  if (at === 7) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .1) }
  if (at === 8) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .1); p.save(); p.path = ([x]) => x > 200; p.clip()
    say('Aqueça', 50, 100, .1); p.restore() }
  if (at === 9) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .25); veil(.5); say('Aqueça', 50, 100, .1) }
  if (at === 10) { say('longe', 50, 100, .1); wipe(0, 0, 500, 500) }
  if (at === 11 || at === 12) { wipe(0, 0, 90, 500); p.save(); p.path = ([x]) => (x > 90) === (at === 11); p.clip()
    say('Aqueça', 50, 100); p.restore(); wipe(90, 0, 500, 500) }
  if (at === 13) { wipe(0, 0, 500, 500); say('Aqueça', 50, 100, .1)
    p.globalAlpha = .1; p.strokeText('Aqueça', 50, 100); p.globalAlpha = 1 }
  say('bola', at === 1 ? 80 : 50, 100)
}, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13])
  .then(rows => assert.deepEqual(rows.map(row => row.frame), [1, 2, 3, 5, 6, 9, 12]))
""")

    def test_a_text_covered_in_part_on_every_turn_does_not_slow_the_check(self):
        """A text drawn again and covered in part, turn after turn, stays one text to compare and to cover."""
        self.run_js(TEXT + r"""
const started = performance.now()
walk(() => { for (let turn = 0; turn < 900; turn++) { say('Aqueça', 50, 100); p.fillRect(80, 0, 500, 500) } }, [1])
  .then(rows => { assert.deepEqual(rows, []); assert.ok(performance.now() - started < 600) })
""")

    def test_a_canvas_no_frame_wipes_does_not_slow_the_check(self):
        """A text drawn again and again in one place is one text, and the ones that left are not read again."""
        self.run_js(TEXT + r"""
const started = performance.now()
walk(at => {
  for (let turn = 0; turn < 1600; turn++) say('Aqueça', 50, 100)
  for (let turn = 0; turn < 1600; turn++) { say('medir' + turn, 50, 300); p.clearRect(0, 200, 500, 200) }
}, [1]).then(rows => {
  assert.deepEqual(rows, [])
  assert.ok(performance.now() - started < 600)
})
""")

    def test_a_text_squeezed_into_a_width_ends_there(self):
        """The widest a text may be is the fourth value it is drawn with: what starts after that does not meet it."""
        self.run_js(TEXT + r"""
walk(() => {
  p.fillText('moderado', 50, 100, 40)
  say('forte', 90, 100)
  p.fillText('largada', 90, 100, -70)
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

    def test_slanted_texts_and_cards_are_read_by_their_own_shape(self):
        """Two slanted lines meet only when their ink does, and a slanted card covers only what lies inside it."""
        self.run_js(TEXT + r"""
const slant = (by, draw) => { p.m = {...p.m, c: by}; draw(); p.m = {...p.m, c: 0} }
const card = (...box) => { p.fillStyle = '#ffffff'; p.fillRect(...box); p.fillStyle = '#000000' }
walk(at => {
  p.clearRect(0, 0, 1000, 1000)
  slant(at < 3 ? -1 : 0, () => say('Aqueça', 300, 100))
  if (at === 3) slant(-1, () => card(300, 0, 100, 200))
  if (at === 4) slant(-1, () => card(370, 0, 100, 200))
  slant(at < 3 ? -1 : 0, () => say('moderado', at === 1 ? 365 : 340, 100))
}).then(rows => assert.deepEqual(rows.map(row => row.frame), [2, 3]))
""")

    def test_an_overlap_the_film_asks_for_passes(self):
        """A canvas that says its texts overlap on purpose is not reported, and another canvas is a place of its own."""
        self.run_js(TEXT + r"""
const other = new Writer({closest: () => scene, width: 1080, height: 1920})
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
            *((f'a text over one that {name}', {'shot': (
                'g.canvas.width = 1080; g.canvas.height = 1920; const pic = new OffscreenCanvas(400, 200),'
                ' q = pic.getContext("2d"); q.fillRect(0, 0, 400, 200); q.clearRect(60, 60, 120, 70)',
                f'g.clearRect(0, 0, 1080, 1920); g.font = "60px sans-serif"; g.fillText("medir", 100, 200); {cover};'
                ' g.fillStyle = "#000"; g.fillText("Aqueça", 100, 200)')}, [('fillText', 30)] if named else [])
              for name, cover, named in (
                  ('a ring surrounds', 'g.beginPath(); g.rect(50, 100, 500, 200); g.rect(120, 150, 100, 55);'
                   ' g.fill("evenodd")', True),
                  ('shows through a picture', 'g.drawImage(pic, 50, 80)', True),
                  ('is under the opaque part of a picture', 'g.drawImage(pic, 200, 0, 200, 200, 50, 80, 400, 200)',
                   False),
                  ('shows through a gradient', 'g.fillStyle = g.createLinearGradient(0, 100, 0, 300);'
                   ' g.fillStyle.addColorStop(0, "transparent"); g.fillStyle.addColorStop(1, "#000");'
                   ' g.fillRect(0, 0, 1080, 1920)', True),
                  ('a clip keeps clear of a card', 'g.save(); g.beginPath(); g.rect(0, 0, 150, 1920); g.clip();'
                   ' g.fillStyle = "#fff"; g.fillRect(0, 0, 1080, 1920); g.restore()', True),
                  ('a new size wiped', 'g.canvas.width = 1080; g.font = "60px sans-serif"', False))),
            ('a title drawn once while loading', {'shot': ('g.canvas.width = 1080; g.canvas.height = 1920;'
                ' g.font = "60px sans-serif"; g.fillText("medir", 100, 200)', """
                g.clearRect(0, 400, 1080, 200); g.fillText('Aqueça', 100, 500)
                if (frame === 4) g.fillText('leve', 120, 200)""")}, [('fillText', 34)]),
            ('a trail a mask fades', {'shot': ('g.canvas.width = 1080; g.canvas.height = 1920;'
                ' g.font = "60px sans-serif"', """
                g.globalCompositeOperation = 'destination-in'; g.fillStyle = 'rgba(0, 0, 0, .5)'
                g.fillRect(0, 0, 1080, 1920); g.globalCompositeOperation = 'source-over'; g.fillStyle = '#fff'
                if (frame % 20 === 10) g.fillText('Aqueça', 100, 300)
                if (frame % 20 === 19) g.fillText('leve', 120, 300)""")}, []),
            ('a canvas an attribute wipes', {'shot': ('', """
                g.canvas.setAttribute('width', 1080); g.font = '60px sans-serif'
                g.fillText(frame < 9 ? 'Aqueça' : 'leve', 100, 100)""")}, []),
            ('a trail that fades', {'shot': ('g.canvas.width = 1080; g.canvas.height = 1920;'
                ' g.font = "60px sans-serif"', """
                g.fillStyle = 'rgba(0, 0, 0, .5)'; g.fillRect(0, 0, 1080, 1920)
                g.fillStyle = '#fff'; g.fillText('medir', 100, 1910)
                if (frame % 20 === 10) g.fillText('Aqueça', 100, 300)
                if (frame % 20 === 19) g.fillText('leve', 120, 300)""")}, []),
            ('a picture made of letters', {'shot': ('g.canvas.width = 1080; g.canvas.height = 1920', """
                g.clearRect(0, 0, 1080, 1920); g.font = '12px monospace'
                for (let at = 0; at < 10800; at++) {
                  g.fillText('01/+-#%@'[(at * 7 + frame) % 8], at % 90 * 12 + 6, Math.floor(at / 90) * 16 + 8, 16)
                }""")}, []),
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
