#!/usr/bin/env node
/**
 * Draw every frame of a film and refuse one that stops half way or is asked to draw a value that is not a number.
 *
 * Layer: plugin helper script of /bymax-video:compose (checking the scenes before the render).
 * A canvas scene that passes a negative radius stops drawing there: the rest of that frame is missing, the engine goes
 * on, and its check looks at a few moments only. A value that is not a number is dropped with no error at all. Both
 * last a frame or two, so neither shows on a sheet of spaced frames.
 *
 * The film's own pages run in the browser the engine downloaded, each timeline is sought to every frame the render
 * will ask for, and each canvas call is watched. What it sees: an error raised while a frame is drawn, and a canvas
 * call or property given a value that is not finite. It does not judge the picture, nor what WebGL draws.
 *
 * Usage: video-frames.cjs <film>/project [--engine <folder>] [--fps 30] [--json]
 *        The engine folder is `.claude/video/engine`, found above the project when it is not named.
 * Exit:  0 every frame drew to its end, 1 broken frames, 2 the film could not be checked.
 */
'use strict'
const {execFileSync} = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')
const {createRequire} = require('node:module')
const {pathToFileURL} = require('node:url')

const CHUNK = 120
const SHOWN = 20
const LOAD_MS = 60000

/** Runs in the page before any script: records, per frame, each canvas call the browser refuses or drops. */
function installGuard(scope) {
  const seen = new Map()
  const note = (call, reason) => seen.set(`${call}: ${reason}`, {call, reason})
  const loose = value => typeof value === 'number' && !Number.isFinite(value)
  const watch = (type, name, found) => {
    if (typeof found.value === 'function' && name !== 'constructor') {
      const real = found.value
      found.value = function (...args) {
        if (args.flat().some(loose)) note(name, 'a value is not a finite number')
        try { return real.apply(this, args) } catch (error) { note(name, error.message); throw error }
      }
    } else if (found.set) {
      const real = found.set
      found.set = function (value) {
        if (loose(value)) note(name, 'the value is not a finite number')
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
  scope.bymaxFrames = {
    /** Leave the timeline at its end: one already standing at 0 answers a seek to 0 without drawing it. */
    wind(timeline) {
      timeline.pause()
      // What fails here is met again, and reported, when the walk reaches the last frame.
      try { timeline.totalTime(timeline.totalDuration(), true) } catch { /* reported by walk */ }
    },
    /** Seek one timeline to each time and return the problems of every frame that had one. */
    walk(timeline, frames) {
      const broken = []
      for (const {frame, at} of frames) {
        seen.clear()
        try { timeline.totalTime(at, false) } catch (error) {
          if (![...seen.values()].some(row => row.reason === error.message)) note('script', error.message)
        }
        if (seen.size) broken.push({frame, problems: [...seen.values()]})
      }
      return broken
    },
  }
}

/** The frames of the film a scene is on screen for, each with the time inside the scene. */
function framesOf({start, end}, fps) {
  const frames = []
  // The tolerance keeps a cut that falls on a frame from moving to its neighbour through a rounding error.
  for (let frame = Math.ceil(start * fps - 1e-6); frame < end * fps - 1e-6; frame++) {
    frames.push({frame, at: Math.max(0, frame / fps - start)})
  }
  return frames
}

/** Neighbouring frames with the same problem, as one row each. */
function group(broken) {
  const rows = [], open = new Map()
  for (const {scene, frame, problems} of broken) {
    for (const {call, reason} of problems) {
      const key = JSON.stringify([scene, call, reason])
      const row = open.get(key)
      if (row && row.last === frame - 1) row.last = frame
      else {
        const fresh = {scene, call, reason, first: frame, last: frame}
        rows.push(fresh)
        open.set(key, fresh)
      }
    }
  }
  return rows
}

/** Runs in the page: the timed scenes it holds, where each one starts, and the file of those kept in one. */
function readScenes() {
  const number = (element, name) => {
    const text = element.dataset[name]
    if (text === undefined || text.trim() === '' || !Number.isFinite(Number(text))) {
      throw Error(`${element.dataset.compositionId}: data-${name} must be a number of seconds`)
    }
    return Number(text)
  }
  return [...document.querySelectorAll('[data-composition-id]')].map(element => {
    let start = 0
    // A scene's start counts from the scene that holds it.
    for (let box = element; box; box = box.parentElement.closest('[data-composition-id]')) {
      start += box.dataset.start === undefined ? 0 : number(box, 'start')
    }
    const length = element.dataset.duration === undefined ? null : number(element, 'duration')
    return {id: element.dataset.compositionId, start, length, file: element.dataset.compositionSrc ?? null}
  })
}

/** Runs in the page: puts one scene file in the place of the film's body and runs its scripts, as the engine does. */
async function mountScene(html) {
  const holder = document.createElement('div')
  holder.innerHTML = html
  const template = holder.querySelector('template')
  if (!template) throw Error('the scene file has no <template>')
  window.__timelines = {}
  document.body.replaceChildren(template.content)
  for (const old of [...document.body.querySelectorAll('script')]) {
    const script = document.createElement('script')
    if (old.src) {
      script.src = old.src
      await new Promise((done, fail) => {
        script.onload = done
        script.onerror = () => fail(Error('could not load ' + old.src))
        old.replaceWith(script)
      })
    } else {
      // Two scenes may each declare `const tl`: a function of its own keeps them apart.
      script.textContent = `(function () {${old.textContent}\n})()`
      old.replaceWith(script)
    }
  }
}

/** Runs in the page: a picture still loading is skipped by the canvas, so nothing is measured before it is there. */
async function settle() {
  await document.fonts.ready
  await Promise.all([...document.images].map(image => image.decode().catch(() => {})))
}

/** Check the scenes of the page that is open, then the files they name. `errors` collects what a page raised. */
async function inspect(page, project, fps, errors) {
  const broken = []
  let frames = 0
  async function look(name, offset, limit) {
    await page.evaluate(settle)
    if (errors.length) throw Error(`${name} raised an error while loading: ${errors[0]}`)
    const scenes = await page.evaluate(readScenes)
    if (!scenes.length) throw Error(`${name} has no scene (data-composition-id)`)
    const [root] = scenes
    if (offset === null && root.length === null) throw Error(`${name}: the film has no data-duration`)
    const base = offset ?? 0, close = limit ?? root.length
    for (const scene of scenes) {
      const start = base + scene.start
      const end = scene.length === null || scene === root ? close : Math.min(close, start + scene.length)
      if (scene.file) continue
      const times = framesOf({start, end}, fps)
      const known = await page.evaluate(id => Boolean(window.__timelines?.[id]), scene.id)
      if (!known) throw Error(`${name}: no timeline is registered for "${scene.id}"`)
      await page.evaluate(id => window.bymaxFrames.wind(window.__timelines[id]), scene.id)
      for (let from = 0; from < times.length; from += CHUNK) {
        const rows = await page.evaluate((id, list) => window.bymaxFrames.walk(window.__timelines[id], list),
          scene.id, times.slice(from, from + CHUNK))
        broken.push(...rows.map(row => ({scene: scene.id, ...row})))
      }
      frames += times.length
    }
    for (const scene of scenes.filter(row => row.file)) {
      const file = path.resolve(project, scene.file)
      await page.evaluate(mountScene, fs.readFileSync(file, 'utf8'))
      const start = base + scene.start
      await look(scene.file, start, scene.length === null ? close : Math.min(close, start + scene.length))
    }
  }
  await look('index.html', null, null)
  if (!frames) throw Error('the film has no frame to check')
  return {frames, broken: group(broken)}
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

/** Open the film in the engine's own browser and check it. */
async function check(project, {engine, fps}) {
  const home = findEngine(project, engine)
  const index = path.resolve(project, 'index.html')
  if (!fs.existsSync(index)) throw Error(`no index.html in ${project}`)
  // Run from the engine's folder: started in the project, the command reads that project's `.env`.
  const browserPath = execFileSync(path.join(home, 'node_modules', '.bin', 'hyperframes'), ['browser', 'path'],
    {cwd: home, encoding: 'utf8', env: {...process.env, HYPERFRAMES_NO_TELEMETRY: '1'}}).trim().split('\n').at(-1)
  const load = createRequire(path.join(home, 'node_modules', 'hyperframes', 'package.json'))
  const puppeteer = await import(pathToFileURL(load.resolve('puppeteer-core')).href)
  const browser = await puppeteer.default.launch({executablePath: browserPath, headless: true,
    args: ['--allow-file-access-from-files']})
  try {
    const page = await browser.newPage(), errors = []
    page.on('pageerror', error => errors.push(error.message))
    await page.evaluateOnNewDocument(`(${installGuard})(window)`)
    await page.goto(pathToFileURL(index).href, {waitUntil: 'load', timeout: LOAD_MS})
    return await inspect(page, path.resolve(project), fps, errors)
  } finally { await browser.close() }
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
      const span = row.first === row.last ? `frame ${row.first}` : `frames ${row.first} to ${row.last}`
      console.log(`FAIL: ${row.scene}, ${span} (${at(row.first)} s): ${row.call}: ${row.reason}`)
    }
    if (broken.length > SHOWN) console.log(`and ${broken.length - SHOWN} more, listed whole by --json`)
  }
  process.exitCode = broken.length ? 1 : 0
}

if (require.main === module) {
  run().catch(error => { console.error(error.message.split('\n')[0]); process.exitCode = 2 })
} else module.exports = {findEngine, framesOf, group, inspect, installGuard, options}
