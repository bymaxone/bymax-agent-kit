/**
 * Course composition layer. Measure Canvas ink after font loading and transforms.
 * Containers and highlights are explicit because a pixel has no semantic role.
 */
(function (root) {
  'use strict'

  function corners(matrix, x, y, w, h) {
    return [[x,y], [x+w,y], [x,y+h], [x+w,y+h]].map(([u,v]) =>
      [matrix.a*u + matrix.c*v + matrix.e, matrix.b*u + matrix.d*v + matrix.f])
  }

  function bounds(matrix, x, y, w, h) {
    const points = corners(matrix, x, y, w, h)
    const xs = points.map(point => point[0])
    const ys = points.map(point => point[1])
    const box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
    if (!box.every(Number.isFinite) || box[2] <= box[0] || box[3] <= box[1])
      throw Error('Empty or invalid drawing bounds')
    return box
  }

  function inside(a, b, pad) {
    return a[0] >= b[0]+pad && a[1] >= b[1]+pad && a[2] <= b[2]-pad && a[3] <= b[3]-pad
  }

  /** A bounding box of a rotated or skewed panel holds space outside it, so corners are
   *  mapped back into the panel's own coordinates and compared with its padded interior. */
  function within(points, panel) {
    const {a, b, c, d, e, f} = panel.matrix
    const det = a*d - b*c
    const [left, top, right, bottom] = panel.inner
    const slack = 1e-6
    return points.every(([x, y]) => {
      const u = (d*(x-e) - c*(y-f)) / det
      const v = (a*(y-f) - b*(x-e)) / det
      return u >= left-slack && v >= top-slack && u <= right+slack && v <= bottom+slack
    })
  }

  function overlaps(a, b) {
    return a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]
  }

  /** Install once on the scene context. Use begin/end around each frame. */
  function create(ctx, margin = 0) {
    const {width, height} = ctx.canvas
    const frame = [0, 0, width, height]
    if (!Number.isFinite(margin) || margin < 0) throw Error('Invalid frame margin')
    let items, parent, index, texts
    const fail = reason => {throw Error('Frame ' + index + ' — ' + reason)}

    function register(name, box) {
      if (!inside(box, frame, margin)) fail('outside safe frame: ' + name)
      for (const other of items) {
        if (other === parent) continue
        if (overlaps(box, other.box)) fail('overlap: ' + name + ' / ' + other.name)
      }
      const item = {name, box}
      items.push(item)
      return item
    }

    function measure(value, x, y, limit) {
      const m = ctx.measureText(value)
      if (limit !== undefined && m.width > limit) fail('compressed text: ' + value)
      return [x-m.actualBoundingBoxLeft, y-m.actualBoundingBoxAscent,
        m.actualBoundingBoxLeft + m.actualBoundingBoxRight,
        m.actualBoundingBoxAscent + m.actualBoundingBoxDescent]
    }

    const draw = ctx.fillText.bind(ctx)
    ctx.fillText = function (value, x, y, ...rest) {
      if (items && ctx.globalAlpha > 0 && String(value).trim()) {
        const ink = measure(value, x, y, rest[0])
        const matrix = ctx.getTransform()
        const box = bounds(matrix, ...ink)
        if (parent && !within(corners(matrix, ...ink), parent))
          fail('overflow: ' + value + ' / ' + parent.name + ' ' + JSON.stringify({ink:box, panel:parent.box}))
        register(String(value), box)
        texts++
      }
      draw(value, x, y, ...rest)
    }

    if (typeof ctx.strokeText === 'function') {
      const stroke = ctx.strokeText.bind(ctx)
      ctx.strokeText = function (value, x, y, ...rest) {
        if (items && ctx.globalAlpha > 0 && String(value).trim())
          fail('strokeText is not measured, draw text with fillText: ' + value)
        stroke(value, x, y, ...rest)
      }
    }

    return {
      /** Reset all occupied regions before drawing a new frame. */
      begin(i) { index = i; items = []; texts = 0; parent = null },
      /** Reserve a screenshot, foreground box or other non-text area, in local coordinates. */
      reserve(name, x, y, w, h) {
        register(name, bounds(ctx.getTransform(), x, y, w, h))
      },
      /** Check a synchronous block of text against its padded background and its siblings. */
      panel(name, box, pad, paint) {
        const [left, top, w, h] = box
        if (parent || !Number.isFinite(pad) || pad < 0 || !(2*pad < w && 2*pad < h))
          fail('invalid panel: ' + name)
        const before = texts
        const {a, b, c, d, e, f} = ctx.getTransform()
        const matrix = {a, b, c, d, e, f}
        if (!(Number.isFinite(a*d - b*c) && a*d - b*c !== 0)) fail('invalid panel: ' + name)
        parent = register(name, bounds(matrix, left, top, w, h))
        Object.assign(parent, {matrix, inner:[left+pad, top+pad, left+w-pad, top+h-pad]})
        try { paint() } finally { parent = null }
        if (texts === before) fail('empty panel: ' + name)
      },
      /** Return the measured advance plus breathing room in local pixels. */
      width(text, pad) {
        const m = ctx.measureText(text)
        return Math.ceil(Math.max(m.width, m.actualBoundingBoxRight + m.actualBoundingBoxLeft) + 2*pad)
      },
      /** End the frame and report coverage to the encoder. */
      end() {
        const result = {items:items.length, texts}
        items = null
        return result
      }
    }
  }

  if (typeof module !== 'undefined') module.exports = {create}
  else root.BymaxCourseLayout = {create}
})(globalThis)
