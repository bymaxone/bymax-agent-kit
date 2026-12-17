#!/usr/bin/env node
/** Compile one local HyperFrames scene for the video composition skill. */
const fs = require('node:fs');
const stage = require('./motion-stage.cjs');
const scenes = require('./motion-scenes.cjs');

function check(ok, message) {
  if (!ok) throw new Error(message);
}

function validateTrack({effect,track,overlay,seconds}) {
  if (track === undefined && effect !== 'tracked-lenses') return;
  if (!overlay && track === undefined) return;
  check(effect === 'tracked-lenses' && overlay && track, 'Lenses need a track on an overlay');
  check(Number.isFinite(track.fps) && track.fps > 0 && Array.isArray(track.face) &&
    track.face.length >= Math.ceil(seconds*track.fps) && track.face.length <= 72000 &&
    track.face.every(row => Array.isArray(row) && row.length === 4 &&
      row.every(v => Number.isFinite(v) && v >= 0 && v <= 1920)) &&
    track.face.some(row => row[2] && row[3]), 'Provide face boxes covering the scene at the sampling rate');
}

function validateOverlay({overlay,effect,take,background,subject,cards}) {
  check(typeof overlay === 'boolean', 'overlay must be a boolean');
  if (take !== undefined) {
    check(overlay && typeof take === 'string' && /^assets\/(?:[\w-]+\/)*[\w-]+\.mp4$/i.test(take),
      'Use a project MP4 under assets/ with overlay enabled');
  }
  if (!overlay) return;
  const supported = ['tracked-lenses','comment-rain','camera-hud','glass-crack','callout-labels',
    'sound-trails','headline-rain','growth-curve','map-route','edit-timeline'];
  check(supported.includes(effect), 'This effect requires a standalone scene');
  check(!background && !subject && !cards.length, 'Use a take or a separate lower track under an overlay');
}

function validate(config) {
  validateTrack(config);
  const { id, seconds, effect, labels, accent, cards, subject, background, values, points } = config;
  check(Object.hasOwn(scenes, effect) && typeof effect === 'string', 'Choose an effect from list');
  check(typeof id === 'string' && /^[a-z][a-z0-9-]{0,55}$/.test(id) && !['main','root'].includes(id), 'Invalid scene id');
  check(Number.isFinite(seconds) && seconds > 0 && seconds <= 600, 'Invalid duration in seconds');
  check(typeof accent === 'string' && /^#[\da-f]{6}$/i.test(accent), 'Use #rrggbb for accent');
  check(Array.isArray(labels) && labels.length > 0 && labels.length <= 40 &&
    labels.every(s => typeof s === 'string' && s.trim() && s.length <= 90), 'Use short nonempty labels');
  check(Array.isArray(cards) && cards.length <= 16, 'Use up to 16 cards');
  for (const path of [...[subject, background].filter(v => v !== undefined), ...cards]) {
    check(typeof path === 'string' && /^assets\/(?:[\w-]+\/)*[\w-]+\.(png|webp|jpe?g)$/i.test(path),
      'Use local PNG, WebP or JPEG files under assets/');
  }
  const unit = v => Number.isFinite(v) && v >= 0 && v <= 1;
  check(Array.isArray(values) && values.length >= 2 && values.length <= 4096 && values.every(unit),
    'Use 2 to 4096 normalised values');
  check(Array.isArray(points) && points.length >= 2 && points.length <= 4096 &&
    points.every(p => Array.isArray(p) && p.length === 2 && p.every(unit)), 'Use normalised [x,y] points');
  check(Number.isInteger(config.floors) && config.floors >= 1 && config.floors <= 40, 'Use 1 to 40 floors');
  validateOverlay(config);
}

function prepare(input) {
  const config = { id: input.effect, seconds: 3, accent: '#b6fa59', labels: ['EDIT','MIX','PLAY'],
    cards: [], values: [0.1, 0.29, 0.21, 0.38, 0.45, 0.71, 0.64, 0.95],
    points: [[0.24,0.62],[0.52,0.56],[0.45,0.39],[0.72,0.33]], floors: 12, overlay: false, ...input };
  if (config.effect === 'magnifier' && input.points === undefined) {
    config.points = [[.41,.48],[.59,.48],[.5,.34]];
  }
  const fields = ['effect','id','seconds','accent','labels','cards','values','points','floors',
    'overlay','subject','background','track','take'];
  check(Object.keys(input).every(k => fields.includes(k)), 'Unknown motion field');
  validate(config);
  return config;
}

function scene(config) {
  const { id, subject, background, cards, effect } = config;
  const images = [subject, background, ...cards].map((src, i) => src ?
    `<img id="${id}-image-${i}" src="${src}" style="display:none" alt="">` : '').join('\n');
  const take = config.take ? `<div id="${id}-camera" style="position:absolute;inset:0">
    <video id="${id}-source" class="clip" muted playsinline data-start="0" data-duration="${config.seconds}"
      data-track-index="0" src="${config.take}" style="width:1080px;height:1920px;object-fit:cover"></video>
  </div>` : '';
  const zoom = take && effect === 'camera-hud' ?
    `tl.to("#${id}-camera", { scale:1.36, duration:${config.seconds/1.7}, ease:"power2.out" }, 0);` : '';
  const data = JSON.stringify(config).replaceAll('<', '\\u003c');
  return `<template>
<div id="root" data-composition-id="${id}" data-width="1080" data-height="1920">
  ${images}
  ${take}
  <canvas id="${id}-art" width="1080" height="1920" style="position:absolute;inset:0"></canvas>
</div>
<script>
  const tl = gsap.timeline({ paused: true });
  (${stage})(${data}, ${scenes[effect]}, tl);
  ${zoom}
  window.__timelines["${id}"] = tl;
</script>
</template>`;
}

try {
  const [, , action, path] = process.argv;
  if (action === 'list') console.log(JSON.stringify(Object.keys(scenes)));
  else if (action === 'build' || action === 'preview') {
    const input = JSON.parse(fs.readFileSync(path ?? 0, 'utf8'));
    console.log(action === 'build' ? scene(prepare(input)) :
      require('./motion-preview.cjs')(input, prepare, stage, scenes));
  }
  else throw new Error('Usage: video-motion.cjs list | build [scene.json] | preview [choices.json]');
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
