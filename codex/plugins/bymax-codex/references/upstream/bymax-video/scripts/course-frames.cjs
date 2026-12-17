#!/usr/bin/env node
/** Rendering layer for a reviewed, local Canvas lesson. Stdout carries JPEG frames only. */
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const {once} = require('node:events')
const {pathToFileURL} = require('node:url')
const {chromium} = require('playwright')

async function scene(browser, plan) {
  const page = await browser.newPage({viewport:{width:plan.width, height:plan.height}})
  await page.route(/^https?:/, route => route.abort())
  await page.addInitScript({path:path.join(__dirname, 'course-layout.js')})
  await page.goto(pathToFileURL(path.resolve(plan.scene)).href)
  await page.evaluate(async p => {
    await window.course.setup(p)
    await document.fonts.ready
    for (const font of document.fonts)
      if (font.status === 'error') throw Error('Missing font ' + font.family)
    const canvas = document.querySelector('canvas')
    if (canvas.width !== p.width || canvas.height !== p.height) throw Error('Canvas size mismatch')
    window.guard = window.BymaxCourseLayout.create(canvas.getContext('2d'), p.margin)
  }, plan)
  return page
}

async function render(page, from, to, check) {
  let texts = 0
  for (let i=from; i<to; ++i) {
    const row = await page.evaluate(async ({i, check}) => {
      window.guard.begin(i)
      await window.course.draw(i, window.guard)
      const stats = window.guard.end()
      if (!check) stats.jpeg = document.querySelector('canvas').toDataURL('image/jpeg', .95).split(',')[1]
      return stats
    }, {i, check})
    texts += row.texts
    if (!check && !process.stdout.write(Buffer.from(row.jpeg,'base64')))
      await once(process.stdout,'drain')
  }
  console.error(JSON.stringify({frames:to-from, measuredTextRuns:texts}))
}

async function run() {
  const plan = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
  const browser = await chromium.launch({args:['--allow-file-access-from-files']})
  try {
    const page = await scene(browser, plan)
    const first = Number(process.argv[4] ?? 0)
    const end = Number(process.argv[5] ?? plan.frames)
    if (![first,end].every(Number.isInteger) || first < 0 || end > plan.frames || first >= end)
      throw Error('Invalid frame interval')
    await render(page, first, end, process.argv[3] === 'check')
  } finally { await browser.close() }
}
run().catch(error => {console.error(error.message); process.exitCode = 1})
