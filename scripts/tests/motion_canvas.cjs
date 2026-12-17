/** Test harness for generated scenes. Records drawing commands without a browser or GPU. */
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
let digest = createHash('sha256');
let clock;
let depth = 0;

function record(...values) {
  for (const n of values) {
    if (typeof n === 'number') assert(Number.isFinite(n));
  }
  digest.update(values.join(','));
}

function makeCanvas() {
  const context = {
    save() { depth++; },
    restore() { assert(depth > 0); depth--; },
    createLinearGradient: () => ({addColorStop: record}),
    createRadialGradient: () => ({addColorStop: record}),
    getImageData: () => ({data: new Uint8ClampedArray(90 * 120 * 4).fill(222)}),
  };
  const commands = ['beginPath','closePath','clearRect','fillRect','translate','rotate','scale',
    'transform','arc','roundRect','fill','stroke','fillText','moveTo','lineTo','drawImage','clip'];
  for (const name of commands) context[name] = (...args) => record(name,...args);
  context.canvas = {getContext: () => context};
  return context.canvas;
}

global.document = {getElementById: makeCanvas, createElement: makeCanvas};
global.window = {__timelines:{}};
global.gsap = {timeline: () => ({to(target) { clock = target; }})};

function sample(t) {
  digest = createHash('sha256');
  clock.phase = t;
  assert.equal(depth,0);
  return digest.digest('hex');
}

process.once('beforeExit', () => {
  const first = sample(.12);
  const later = sample(.68);
  assert.notEqual(first,later);
  assert.equal(sample(.12),first);
});
