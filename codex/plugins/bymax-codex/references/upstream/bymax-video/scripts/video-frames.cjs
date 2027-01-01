#!/usr/bin/env node
/**
 * Draw every frame of a film and refuse one that stops half way, is given a value that is not a number, or has one text
 * over another.
 *
 * Layer: plugin helper script of /bymax-video:compose (checking the scenes before the render).
 * A canvas scene that passes a negative radius stops drawing there: the rest of that frame is missing, the engine goes
 * on, and its check looks at a few moments only. A value that is not a number is dropped with no error at all. Both
 * last a frame or two, so neither shows on a sheet of spaced frames.
 *
 * The film is opened by the engine's own parts, the ones its check uses: they join the scene files into one page, serve
 * it, open it at the film's size and seek it. A page assembled here instead would load scripts, resolve paths and
 * measure elements in ways the render does not. What it sees: an error raised while a frame is drawn; a canvas call or
 * property given a value that is not finite; and a text drawn over another on the same canvas, which happens when
 * one phrase enters before the other has left. A text no frame has wiped still counts in the frames after it. It does
 * not judge the picture, nor what WebGL draws, nor a text over one of another canvas or of the page, and a text a clip
 * hides counts as seen. A canvas whose texts overlap on purpose says so with `data-allow-text-overlap`.
 *
 * Usage: video-frames.cjs <film>/project [--engine <folder>] [--fps 30] [--json]
 *        The engine folder is `.claude/video/engine`, found above the project when it is not named.
 * Exit:  0 every frame drew to its end, 1 broken frames or a text over another, 2 the film could not be checked, or the
 *        engine refuses to start it.
 */
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const {pathToFileURL} = require('node:url')

const CHUNK = 120
const SHOWN = 20
const LOAD_MS = 60000
const READY_MS = 20000
const REGISTER_MS = 5000

/**
 * Runs in the page: the texts standing on each canvas, and a note for each one drawn over another.
 * A text counts by the box of its ink, from one frame to the next, until what is painted over it or cleared has left
 * none of its points to be seen. The same words drawn again (an outline, the spoken word in its colour) are one text.
 */
function watchTexts(note, sceneOf, scope) {
  const SEEN = .15, GONE = .02, DEEP = .2, CELL = 120, LAST_CELL = 40, SHEET = 96
  const SHAPES = ['fill', 'fillRect', 'drawImage'], LINES = ['stroke', 'strokeRect', 'fillText', 'strokeText']
  // How a paint meets what stands on the canvas: it hides or erases it, or it leaves only what it reaches. With
  // source-out that is the shape of the text, cut out of the paint and still read; source-atop may only recolour it.
  const HIDES = ['source-over', 'destination-out']
  const MASKS = ['destination-in', 'destination-atop', 'source-in', 'source-out']
  // The browser's own calls, read before the guard replaces them: what the check draws for itself is not the film's.
  const own = Object.getOwnPropertyDescriptors(scope.OffscreenCanvasRenderingContext2D?.prototype ?? {})
  let canvases = new WeakMap()
  const fresh = () => ({texts: new Set(), cells: new Map(), beyond: new Set(), saved: []})
  const opacity = (g, paint) => {
    const [, alpha] = typeof paint === 'string' ? paint.match(/(?:^rgba\(.*,|\/)\s*([\d.e-]+)\)$/) ?? [] : []
    return g.globalAlpha * (alpha === undefined ? 1 : Number(alpha))
  }
  const corners = (m, left, top, right, bottom) =>
    [[left, top], [right, top], [right, bottom], [left, bottom]]
      .map(([x, y]) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f])
  const sides = box => [0, 1].map(at => [box[at + 1][0] - box[at][0], box[at + 1][1] - box[at][1]])
  const size = ([x, y]) => Math.hypot(x, y)
  const cross = ([a, b], [x, y]) => a * y - b * x
  const spanOf = box => [0, 1].flatMap(at => {
    const along = box.map(point => point[at])
    return [Math.min(...along), Math.max(...along)]
  })
  /** How far two boxes go into each other, along the direction in which they do so least. */
  const depth = (one, other) => Math.min(...[...sides(one), ...sides(other)].map(([x, y]) => {
    // Square to a side: slanted text has no side in the direction its height is measured in.
    const length = size([x, y]), along = box => box.map(([a, b]) => (b * x - a * y) / length)
    const a = along(one), b = along(other)
    return Math.min(Math.max(...a), Math.max(...b)) - Math.max(Math.min(...a), Math.min(...b))
  }))
  /**
   * Points all over the part of a text that is on its canvas, each with how much of it is still seen. They stand closer
   * together than the strokes are long: a cover with a hole misses one of them.
   */
  const pointsOf = text => {
    if (text.points) return text.points
    const [[x, y]] = text.box, [across, down] = sides(text.box), rows = 6
    const columns = Math.min(90, Math.max(rows, Math.ceil(size(across) / size(down) * rows)))
    text.points = []
    for (let row = 0; row < rows; row++) {
      for (let column = 0; column < columns; column++) {
        const a = (column + .5) / columns, b = (row + .5) / rows
        const left = x + a * across[0] + b * down[0], top = y + a * across[1] + b * down[1]
        if (left >= 0 && top >= 0 && left < text.room[0] && top < text.room[1]) {
          text.points.push({at: [left, top], place: row * columns + column, seen: text.ink})
        }
      }
    }
    return text.points
  }
  const within = (m, [x, y, width, height]) => {
    const box = corners(m, x, y, x + width, y + height), [across, down] = sides(box), whole = cross(across, down)
    return ([left, top]) => {
      const from = [left - box[0][0], top - box[0][1]]
      const a = cross(from, down) / whole, b = cross(across, from) / whole
      return a >= 0 && a <= 1 && b >= 0 && b <= 1
    }
  }
  const withinPath = (g, args) => {
    const path = args.filter(each => typeof each === 'object'), rule = args.filter(each => typeof each === 'string')
    return at => g.isPointInPath(...path, ...at, ...rule)
  }
  /** How much of each point of a text `draw` hides: it is painted again, on a small sheet of that place. */
  const sheetOf = (g, text, draw) => {
    const sheet = new scope.OffscreenCanvas(SHEET, SHEET).getContext('2d', {willReadFrequently: true})
    const [left, right, top, bottom] = text.span, x = SHEET / (right - left), y = SHEET / (bottom - top)
    const m = g.getTransform(), whole = g.globalAlpha
    const aim = () => own.setTransform.value.call(sheet, x * m.a, y * m.b, x * m.c, y * m.d, x * (m.e - left),
      y * (m.f - top))
    draw(sheet, aim)
    let seen
    // A picture of another site cannot be read back: it is taken for an opaque one.
    try { seen = own.getImageData.value.call(sheet, 0, 0, SHEET, SHEET).data } catch { return () => whole }
    return ({at: [a, b]}) =>
      whole * seen[(Math.floor((b - top) * y) * SHEET + Math.floor((a - left) * x)) * 4 + 3] / 255
  }
  /** What a colour hides is known; a gradient or a pattern may hide one point and not the next. */
  const paintOf = (g, text) => {
    if (typeof g.fillStyle === 'string') {
      const hidden = opacity(g, g.fillStyle)
      return () => hidden
    }
    return sheetOf(g, text, (sheet, aim) => {
      own.rect.value.call(sheet, 0, 0, SHEET, SHEET)
      aim()
      own.fillStyle.set.call(sheet, g.fillStyle)
      own.fill.value.call(sheet)
    })
  }
  const picture = (g, args) => {
    const [source] = args, [, ...place] = args
    const wide = source.displayWidth ?? source.videoWidth ?? source.naturalWidth ?? source.width
    const tall = source.displayHeight ?? source.videoHeight ?? source.naturalHeight ?? source.height
    const holds = within(g.getTransform(), place.length === 2 ? [...place, wide, tall] : place.slice(-4))
    return {holds, hides: text => sheetOf(g, text, (sheet, aim) => { aim(); own.drawImage.value.call(sheet, ...args) })}
  }
  /**
   * Takes from each text what a call hides of the points it reaches, or, for a mask, what it does not let stay of any
   * point. A clip keeps the call off the points beyond it.
   */
  const cover = (on, holds, {hides = () => () => 1, clipped = true, masks = false} = {}) => {
    for (const text of on.texts) {
      const reached = pointsOf(text).filter(point => !(clipped && on.beyond.has(point)) && (masks || holds(point.at)))
      if (!reached.length) continue
      const hidden = hides(text)
      for (const point of reached) point.seen *= masks ? holds(point.at) && hidden(point) : 1 - hidden(point)
      text.points = text.points.filter(point => point.seen >= GONE)
      if (!text.points.length) on.texts.delete(text)
    }
    if (!on.texts.size) on.cells.clear()
  }
  const shown = text => text.points.filter(point => point.seen >= SEEN)
  /** Lays the same text over itself: its ink adds up where the clip lets it through, and what was wiped is back. */
  const again = (on, old, points) => {
    const left = new Map(old.points.map(point => [point.place, point]))
    for (const point of points) {
      const under = left.get(point.place)
      if (!under) old.points.push(point)
      else if (!on.beyond.has(under)) under.seen = 1 - (1 - under.seen) * (1 - point.seen)
    }
    return old
  }
  const write = (g, on, call, [written, x, y, widest = Infinity]) => {
    const words = String(written).trim()
    const faded = opacity(g, call === 'fillText' ? g.fillStyle : g.strokeStyle)
    if (!words || faded < GONE) return
    if (g.canvas.hasAttribute?.('data-allow-text-overlap')) return
    const ink = g.measureText(written), squeeze = Math.max(0, Math.min(1, widest / ink.width))
    const left = x - ink.actualBoundingBoxLeft * squeeze, top = y - ink.actualBoundingBoxAscent
    const right = x + ink.actualBoundingBoxRight * squeeze, bottom = y + ink.actualBoundingBoxDescent
    const box = corners(g.getTransform(), left, top, right, bottom)
    const edges = sides(box), low = Math.abs(cross(...edges)) / Math.max(...edges.map(size)), span = spanOf(box)
    if (!(low > 0)) return
    let text = {words, box, low, span, room: [g.canvas.width, g.canvas.height], ink: faded}, met = new Set(), cells = []
    // What is off the canvas, or only touches its edge, is not seen, and no wipe would reach it.
    if (!pointsOf(text).length) return
    text.whole = text.points.length
    const inside = within(g.getTransform(), [left, top, right - left, bottom - top])
    const [first, last, high, deep] = span.map(at => Math.min(LAST_CELL, Math.max(-1, Math.floor(at / CELL))))
    for (let row = high; row <= deep; row++) {
      for (let column = first; column <= last; column++) {
        const key = row * 100 + column, cell = (on.cells.get(key) ?? []).filter(other => on.texts.has(other))
        for (const other of cell) met.add(other)
        on.cells.set(key, cell)
        cells.push(cell)
      }
    }
    // The record of a text drawn again in its place is kept: a clip set since then knows its points.
    const old = [...met].find(other => other.words === words && `${other.box}` === `${box}`)
    if (old) text = again(on, old, text.points)
    else {
      on.texts.add(text)
      for (const cell of cells) cell.push(text)
    }
    if (!shown(text).length) return
    for (const other of met) {
      if (span[0] >= other.span[1] || span[1] <= other.span[0]) continue
      if (span[2] >= other.span[3] || span[3] <= other.span[2]) continue
      if (other.words.includes(words) || words.includes(other.words)) continue
      if (depth(other.box, box) <= DEEP * Math.min(other.low, low)) continue
      // Of a text wiped or faded in part, only what is still seen can be drawn over.
      const left = shown(other)
      if (left.length < other.whole && !left.some(point => inside(point.at))) continue
      note(sceneOf(g), call, `"${words}" is drawn over "${other.words}"`)
    }
  }
  return {
    /** A canvas given a size starts again. */
    emptied(canvas) { canvases.delete(canvas) },
    /** A canvas whose picture was taken away is empty, and keeps what it had saved. */
    taken(canvas) { canvases.get(canvas)?.texts.clear() },
    /** Every canvas starts again: the film is taken to a moment before what its canvases show. */
    forget() { canvases = new WeakMap() },
    /** Reads a call the canvas has just carried out. */
    seen(g, call, args) {
      const kind = g.globalCompositeOperation, masks = MASKS.includes(kind)
      let on = canvases.get(g.canvas)
      // A copy wipes the canvas around what it paints, and a mask of lines leaves no text that can be read.
      if (on && (kind === 'copy' && SHAPES.includes(call) || (kind === 'copy' || masks) && LINES.includes(call))) {
        cover(on, () => true)
      }
      if (!on && ['fillText', 'strokeText', 'save'].includes(call)) canvases.set(g.canvas, on = fresh())
      if (!on) return
      if (call === 'fillText' || call === 'strokeText') return write(g, on, call, args)
      if (call === 'reset') canvases.delete(g.canvas)
      else if (call === 'save') on.saved.push(on.beyond)
      else if (call === 'restore') on.beyond = on.saved.pop() ?? on.beyond
      else if (!on.texts.size) return
      else if (call === 'clip') {
        const holds = withinPath(g, args)
        const points = [...on.texts].flatMap(pointsOf)
        on.beyond = new Set(points.filter(point => on.beyond.has(point) || !holds(point.at)))
      } else if (call === 'clearRect') cover(on, within(g.getTransform(), args))
      else if (call === 'putImageData') {
        // It replaces what stands there, whatever the transform, the clip and the opacity are.
        const [image, x, y, left = 0, top = 0, width = image.width, height = image.height] = args
        const part = within({a: 1, b: 0, c: 0, d: 1, e: x, f: y}, [left, top, width, height])
        const whole = within({a: 1, b: 0, c: 0, d: 1, e: x, f: y}, [0, 0, image.width, image.height])
        cover(on, at => part(at) && whole(at), {clipped: false})
        return
      }
      if (!masks && !HIDES.includes(kind)) return
      if (call === 'drawImage') {
        const {holds, hides} = picture(g, args)
        cover(on, holds, {hides, masks})
      } else if (call === 'fill' || call === 'fillRect') {
        const holds = call === 'fill' ? withinPath(g, args) : within(g.getTransform(), args)
        cover(on, holds, {hides: text => paintOf(g, text), masks})
      }
    },
  }
}

/** Runs in the page before any script: records each canvas call the browser refuses or drops, and each error. */
function installGuard(scope) {
  const seen = new Map(), known = new WeakSet()
  const note = (scene, call, reason) => seen.set(JSON.stringify([scene, call, reason]), {scene, call, reason})
  const sceneOf = target => target.canvas?.closest?.('[data-composition-id]')?.dataset.compositionId ?? 'film'
  const loose = value => typeof value === 'number' && !Number.isFinite(value)
  // One error passes through the canvas call, the timeline and the page: the first to see it names it.
  const noteError = (scene, call, error) => {
    if (error !== null && typeof error === 'object') {
      if (known.has(error)) return
      known.add(error)
    }
    note(scene, call, error?.message ?? String(error))
  }
  const texts = watchTexts(note, sceneOf, scope)
  const watch = (type, name, found) => {
    if (typeof found.value === 'function' && name !== 'constructor') {
      const real = found.value
      found.value = function (...args) {
        const dropped = args.flat().some(loose)
        if (dropped) note(sceneOf(this), name, 'a value is not a finite number')
        let answer
        try { answer = real.apply(this, args) } catch (error) { noteError(sceneOf(this), name, error); throw error }
        if (!dropped) texts.seen(this, name, args)
        return answer
      }
    } else if (found.set) {
      const real = found.set
      found.set = function (value) {
        if (loose(value)) note(sceneOf(this), name, 'the value is not a finite number')
        real.call(this, value)
      }
    } else return
    Object.defineProperty(type.prototype, name, found)
  }
  for (const type of ['CanvasRenderingContext2D', 'OffscreenCanvasRenderingContext2D', 'Path2D']) {
    if (!scope[type]) continue
    for (const [name, found] of Object.entries(Object.getOwnPropertyDescriptors(scope[type].prototype))) {
      watch(scope[type], name, found)
    }
  }
  for (const type of ['HTMLCanvasElement', 'OffscreenCanvas']) {
    for (const side of ['width', 'height']) {
      const found = scope[type] && Object.getOwnPropertyDescriptor(scope[type].prototype, side)
      if (!found) continue
      const real = found.set
      found.set = function (value) { real.call(this, value); texts.emptied(this) }
      Object.defineProperty(scope[type].prototype, side, found)
    }
  }
  for (const name of ['setAttribute', 'removeAttribute']) {
    const real = scope.Element?.prototype[name]
    if (real) scope.Element.prototype[name] = function (...args) {
      // Taking away an attribute that is not there changes nothing.
      const sizes = this instanceof scope.HTMLCanvasElement && /^(width|height)$/i.test(args[0])
        && (name === 'setAttribute' || this.hasAttribute(args[0]))
      real.apply(this, args)
      if (sizes) texts.emptied(this)
    }
  }
  const handOver = scope.OffscreenCanvas?.prototype.transferToImageBitmap
  if (handOver) scope.OffscreenCanvas.prototype.transferToImageBitmap = function () {
    texts.taken(this)
    return handOver.call(this)
  }
  scope.addEventListener('error', event => noteError('film', 'script', event.error ?? event.message))
  scope.addEventListener('unhandledrejection', event => noteError('film', 'script', event.reason))
  // The browser reports a rejected promise in a later task.
  const nextTask = () => new Promise(done => {
    const channel = new MessageChannel()
    channel.port1.onmessage = () => { channel.port1.close(); done() }
    channel.port2.postMessage(0)
  })
  // The engine's own clock asks for an animation frame at every seek, so waiting for the screen would take a minute a
  // film. After each seek what is waiting for a frame is run at once, with what that asks in turn, as two frames would
  // run it. The browser keeps the request too: a seek that waits for a frame gets it, and whichever comes first runs.
  const askFrame = scope.requestAnimationFrame, asked = new Map()
  // Both runs read the browser's clock, taken before a film can replace it, and wait for it to move on. A film may
  // divide by the time between two frames, or take a frame's time from the present one: neither may be negative.
  const now = scope.performance.now.bind(scope.performance)
  let clock = 0, shown = null
  const nextTime = () => {
    const last = clock
    while (clock <= last) clock = now()
    return clock
  }
  // The callbacks of one frame are given the same time.
  const frameTime = stamp => {
    if (stamp === shown) return clock
    shown = stamp
    return nextTime()
  }
  // A request already run or cancelled is not run.
  const fire = (id, run, time) => { if (asked.delete(id)) run(time) }
  if (askFrame) {
    scope.requestAnimationFrame = run => {
      const id = askFrame.call(scope, stamp => fire(id, run, frameTime(stamp)))
      asked.set(id, run)
      return id
    }
    scope.cancelAnimationFrame = id => { asked.delete(id) }
  }
  const runAsked = () => {
    for (let turn = 0; turn < 2; turn++) {
      const time = nextTime()
      for (const [id, run] of [...asked]) {
        try { fire(id, run, time) } catch (error) { noteError('film', 'script', error) }
      }
    }
  }
  const twoFrames = async () => {
    for (let turn = 0; askFrame && turn < 2; turn++) await new Promise(done => askFrame.call(scope, done))
  }
  const take = () => { const rows = [...seen.values()]; seen.clear(); return rows }
  let last = -1
  scope.bymaxFrames = {
    take,
    /** The engine swallows an error a scene's timeline raises, so each timeline reports its own on the way. */
    watchTimelines(timelines) {
      for (const [scene, timeline] of Object.entries(timelines)) {
        for (const name of ['totalTime', 'time', 'seek', 'render']) {
          const real = timeline?.[name]
          if (typeof real !== 'function') continue
          timeline[name] = function (...args) {
            try { return real.apply(this, args) } catch (error) { noteError(scene, 'script', error); throw error }
          }
        }
      }
    },
    /** Seek the film to each frame and return the problems of every frame that had one. */
    async walk(seek, frames, fps) {
      const broken = []
      for (const frame of frames) {
        // Going back, a canvas still shows what a later frame drew: a render, which only goes forward, never does.
        if (frame < last) texts.forget()
        last = frame
        try { await seek(frame / fps) } catch (error) { noteError('film', 'script', error) }
        // A seek may end inside a frame of the browser's, which first runs the rest of that frame.
        await nextTask()
        runAsked()
        await nextTask()
        broken.push(...take().map(row => ({frame, ...row})))
      }
      // What the last frame left for later than that is still reported.
      await twoFrames()
      broken.push(...take().map(row => ({frame: frames.at(-1), ...row})))
      return broken
    },
  }
}

/** The frames in the order they are checked: to the end, then back to the first one. */
function framesOf(duration, fps) {
  // The tolerance keeps a length that falls on a frame from gaining one through a rounding error.
  const count = Math.max(1, Math.ceil(duration * fps - 1e-6))
  const there = Array.from({length: count}, (_, frame) => frame)
  // A timeline standing at its start answers a seek to it without drawing: only the way back draws a scene's first
  // frame.
  return {count, order: [...there, ...there.toReversed()]}
}

/** Neighbouring frames with the same problem, as one row each. What failed before the first frame has none. */
function group(broken) {
  const rows = [], open = new Map(), met = new Set()
  for (const {scene, frame, call, reason} of [...broken].sort((a, b) => a.frame - b.frame)) {
    const key = JSON.stringify([scene, call, reason]), exact = `${frame} ${key}`
    if (met.has(exact)) continue
    met.add(exact)
    const row = open.get(key)
    if (row && row.last !== null && row.last === frame - 1) row.last = frame
    else {
      const fresh = {scene, call, reason, first: frame, last: frame}
      rows.push(fresh)
      open.set(key, fresh)
    }
  }
  return rows
}

/** Runs in the page: the scenes with no timeline, but for those that say so, which is the rule the render waits by. */
function unregistered() {
  return [...document.querySelectorAll('[data-composition-id]:not([data-no-timeline])')]
    .map(scene => scene.dataset.compositionId).filter(id => id && !window.__timelines?.[id])
}

/** Runs in the page: the film's length, and the scene times that are not numbers. */
function readFilm() {
  const faults = []
  for (const {dataset} of document.querySelectorAll('[data-composition-id]')) {
    for (const name of ['start', 'duration']) {
      const text = dataset[name]
      if (text !== undefined && (text.trim() === '' || !Number.isFinite(Number(text)))) {
        faults.push(`${dataset.compositionId}: data-${name} must be a number of seconds`)
      }
    }
  }
  return {duration: window.__player?.getDuration?.(), faults}
}

/** Runs in the page: one seek as the engine's check does it, waited for where the film asks for a wait. */
async function seekFrame(seekInPage, at) {
  seekInPage(at, true, true, false)
  await window.__hfWaitForSeekCompletion?.({videoFrames: false, timeoutMs: 5000})
}

/** Check every frame of the film open in the page. `caught` holds the scene script errors the engine printed. */
async function inspect(page, seekInPage, fps, caught) {
  const loading = []
  const load = async () => {
    loading.push(...await page.evaluate(() => window.bymaxFrames.take()))
    const failed = caught[0] ?? loading.find(row => row.call === 'script')?.reason
    if (failed) throw Error(`the film raised an error while loading: ${failed}`)
  }
  await load()
  // A scene may register its timeline once its data has arrived.
  await page.waitForFunction(`!(${unregistered})().length`, {timeout: REGISTER_MS}).catch(() => {})
  await load()
  const waiting = await page.evaluate(unregistered)
  if (waiting.length) {
    throw Error(`no timeline is registered for ${waiting.map(id => `"${id}"`).join(', ')}; ` +
      'a scene meant to have none says so with data-no-timeline')
  }
  const {duration, faults} = await page.evaluate(readFilm)
  if (!Number.isFinite(duration) || duration <= 0) throw Error('the film has no duration')
  if (faults.length) throw Error(faults.join('; '))
  await page.evaluate(`window.bymaxFrames.watchTimelines(window.__timelines)
    window.bymaxFrames.seek = at => (${seekFrame})(${seekInPage}, at)`)
  const {count, order} = framesOf(duration, fps), broken = loading.map(row => ({frame: null, ...row}))
  for (let from = 0; from < order.length; from += CHUNK) {
    broken.push(...await page.evaluate((frames, rate) =>
      window.bymaxFrames.walk(window.bymaxFrames.seek, frames, rate), order.slice(from, from + CHUNK), fps))
  }
  return {frames: count, broken: group(broken)}
}

/** The engine's folder: the one named, or the nearest `engine` above the project. */
function findEngine(project, named) {
  const has = folder => fs.existsSync(path.join(folder, 'node_modules', 'hyperframes'))
  if (named) {
    if (!has(named)) throw Error(`no engine in ${named}`)
    return path.resolve(named)
  }
  for (let folder = path.resolve(project); ; folder = path.dirname(folder)) {
    if (has(path.join(folder, 'engine'))) return path.join(folder, 'engine')
    if (folder === path.dirname(folder)) throw Error('no engine above the project: pass --engine <folder>')
  }
}

/** One of the engine's own modules, found by its name: the rest of the file name changes with each release. */
async function enginePart(home, name, ...wanted) {
  const folder = path.join(home, 'node_modules', 'hyperframes', 'dist')
  const files = fs.readdirSync(folder).filter(file => file.startsWith(`${name}-`) && file.endsWith('.js'))
  const part = files.length === 1 ? await import(pathToFileURL(path.join(folder, files[0])).href) : {}
  const missing = wanted.find(each => typeof part[each] !== 'function')
  if (missing) {
    throw Error(`the engine in ${home} has no ${missing}: install the release named in references/hyperframes.md`)
  }
  return part
}

/** Open the film as the engine's check opens it, and check it. */
async function check(project, {engine, fps}) {
  const home = findEngine(project, engine), folder = path.resolve(project)
  if (!fs.existsSync(path.join(folder, 'index.html'))) throw Error(`no index.html in ${project}`)
  process.env.HYPERFRAMES_NO_TELEMETRY = '1'
  const {bundleWithLocalizedFonts} = await enginePart(home, 'bundleWithLocalizedFonts', 'bundleWithLocalizedFonts')
  const {serveStaticProjectHtml} = await enginePart(home, 'staticProjectServer', 'serveStaticProjectHtml')
  const {openSettledCompositionPage, seekInPage} =
    await enginePart(home, 'captureCompositionFrame', 'openSettledCompositionPage', 'seekInPage')
  const html = await bundleWithLocalizedFonts(folder), caught = []
  const server = await serveStaticProjectHtml(folder, html)
  try {
    const {browser, page, renderReadyTimedOut} = await openSettledCompositionPage(html, server.url, {
      navigationTimeoutMs: LOAD_MS,
      renderReadyTimeoutMs: READY_MS,
      renderReadyWarningSuffix: 'the film is not checked',
      beforeNavigate: tab => {
        // The engine catches what a scene file's script raises and only prints it.
        tab.on('console', line => {
          const [, reason] = line.text().match(/composition script error: (.*)/) ?? []
          if (reason) caught.push(reason)
        })
        return tab.evaluateOnNewDocument(`(() => { ${watchTexts}\n(${installGuard})(window) })()`)
      },
    })
    try {
      if (renderReadyTimedOut) throw Error('the film did not become ready to render')
      return await inspect(page, seekInPage, fps, caught)
    } finally { await browser.close() }
  } finally { await server.close() }
}

/** The command line, refused when a part of it is not understood. */
function options(args) {
  const found = {fps: 30, json: false}
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--json') found.json = true
    else if (args[i] === '--engine' || args[i] === '--fps') {
      const name = args[i].slice(2), value = args[++i]
      if (value === undefined) throw Error(`--${name} needs a value`)
      found[name] = name === 'fps' ? Number(value) : value
    } else if (args[i].startsWith('--') || found.project) throw Error(`unknown argument ${args[i]}`)
    else found.project = args[i]
  }
  if (!found.project) throw Error('usage: video-frames.cjs <film>/project [--engine <folder>] [--fps 30] [--json]')
  if (!Number.isFinite(found.fps) || found.fps <= 0 || found.fps > 240) throw Error('--fps must be between 1 and 240')
  return found
}

/** Print the result, for a person or as JSON, and set the exit code. */
async function run() {
  const asked = options(process.argv.slice(2))
  const {frames, broken} = await check(asked.project, asked)
  if (asked.json) console.log(JSON.stringify({ok: !broken.length, frames, fps: asked.fps, broken}))
  else if (!broken.length) console.log(`PASS: all ${frames} frames drew to their end`)
  else {
    const at = frame => (frame / asked.fps).toFixed(2)
    for (const row of broken.slice(0, SHOWN)) {
      const span = row.first === null ? 'while the film loads'
        : `${row.first === row.last ? 'frame' : `frames ${row.first} to`} ${row.last} (${at(row.first)} s)`
      console.log(`FAIL: ${row.scene}, ${span}: ${row.call}: ${row.reason}`)
    }
    if (broken.length > SHOWN) console.log(`and ${broken.length - SHOWN} more, listed whole by --json`)
  }
  process.exitCode = broken.length ? 1 : 0
}

if (require.main === module) {
  run().catch(error => { console.error(error.message.split('\n')[0]); process.exitCode = 2 })
} else module.exports = {findEngine, framesOf, group, installGuard, options}
