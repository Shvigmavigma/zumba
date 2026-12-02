<script setup>
// Christmas lights strung along the home page's racing lines: in winter
// every one of the fourteen lines becomes a wire. The back ones are fine
// strings of warm micro-LEDs; three of the front ones carry proper coloured
// bulbs — a socket, a glass drop lit from inside, a sheen, a halo.
//
// The moment: the wires come out of the left side of the screen one after
// another and run along their lines, slack at first, sagging, and when the
// end arrives they snap taut and settle with a little spring; each light
// flashes on as the wire reaches it and swings on its wire until it rests.
// Then the lights play the way real garland controllers do — steady glow,
// running chase, twinkle, colour waves — each blending into the next, never
// faster than a slow breath. Lights behind the league's numbers dim
// themselves so the numbers stay legible.
//
// Cost: one canvas over the hero, sprites drawn once, 60 fps during the
// entrance and 30 after; it stops when the hero is off screen or the tab is
// hidden, and with reduced motion it is simply there, lit, still.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { racingCurves, walkCurve } from '../ui/fx/racingPaths'
import { state } from '../store'
import { reducedMotion } from '../ui/motion/env'
import { season } from './season'
import { seeded } from './snowShapes'

const canvas = ref(null)

const BULBS = [
  { lit: '#ff3d52', core: '#ffd4d8', dark: '#6e0a17' },
  { lit: '#ffc83d', core: '#fff4cf', dark: '#6b4300' },
  { lit: '#2fd47f', core: '#d8ffe9', dark: '#0b4a29' },
  { lit: '#4a92ff', core: '#dbe9ff', dark: '#10306b' },
  { lit: '#ff8a2b', core: '#ffe2c8', dark: '#6e2d05' }
]
const LEDS = ['#ffe7b4', '#ffd277', '#fff4dc']
// Three of the lines that cross the whole hero carry the bulbs; spacing is
// in screen pixels, so a phone gets as airy a string as a wide screen.
const BULB_LINES = new Set([6, 9, 12])
const BULB_GAP = 56
const LED_GAP = 22
const MODE_SECONDS = 9
const IDLE_FPS = 30

let context = null
let width = 0
let height = 0
let ratio = 1
let k = 1
let ox = 0
let oy = 0
let strands = []
let sprites = null
let textRects = []
let frame = 0
let lastFrame = 0
let born = 0
let visible = true
let observer = null
let intersection = null
const timers = []
// The micro-LED wires are drawn in the accent colour, as the lines were
// (the blue, or the red winter palette's coral), or in pine green where the
// palette sets one (New Year: --garland-wire): read from the tokens.
let wire = [141, 177, 255]

function readWire() {
  const style = getComputedStyle(document.documentElement)
  const value = (style.getPropertyValue('--garland-wire') || style.getPropertyValue('--c-accent-text')).trim()
  const hex = value.match(/^#([0-9a-f]{6})$/i)
  if (hex) wire = [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16))
}

const lerp = (a, b, t) => a + (b - a) * t
const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
const easeOutCubic = (p) => 1 - (1 - p) ** 3
const easeOutCubicInverse = (y) => 1 - Math.cbrt(1 - y)
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a), 0, 1)
  return t * t * (3 - 2 * t)
}

function sprite(w, h, scale, draw) {
  const c = document.createElement('canvas')
  c.width = Math.ceil(w * scale)
  c.height = Math.ceil(h * scale)
  const g = c.getContext('2d')
  g.scale(scale, scale)
  draw(g)
  return c
}

// A bulb hangs from (5, 1): socket on top, glass drop pointing down. Drawn
// at 4× and stamped smaller.
function bulbSprite(color, lit) {
  return sprite(10, 21, 4, (g) => {
    g.translate(5, 1)
    const socket = g.createLinearGradient(-2.6, 0, 2.6, 0)
    socket.addColorStop(0, '#2f6247')
    socket.addColorStop(0.45, '#183d2a')
    socket.addColorStop(1, '#08190f')
    g.fillStyle = socket
    g.beginPath()
    g.roundRect(-2.5, 0, 5, 4.6, 0.9)
    g.fill()
    g.strokeStyle = 'rgba(0,0,0,0.45)'
    g.lineWidth = 0.35
    for (const y of [1.6, 3]) {
      g.beginPath()
      g.moveTo(-2.4, y)
      g.lineTo(2.4, y)
      g.stroke()
    }
    const glass = new Path2D('M -2.8 4.3 C -4.7 6.6, -4.5 11.2, -1.3 16.4 Q 0 18.6, 1.3 16.4 C 4.5 11.2, 4.7 6.6, 2.8 4.3 Z')
    if (lit) {
      const fill = g.createRadialGradient(-0.5, 8.6, 0.2, 0, 9.5, 9.5)
      fill.addColorStop(0, '#fffdf7')
      fill.addColorStop(0.16, color.core)
      fill.addColorStop(0.5, color.lit)
      fill.addColorStop(1, color.dark)
      g.fillStyle = fill
    } else {
      const fill = g.createLinearGradient(-4, 0, 4, 0)
      fill.addColorStop(0, color.dark)
      fill.addColorStop(0.45, color.lit)
      fill.addColorStop(1, color.dark)
      g.globalAlpha = 0.55
      g.fillStyle = fill
    }
    g.fill(glass)
    g.globalAlpha = 1
    g.strokeStyle = 'rgba(0,0,0,0.3)'
    g.lineWidth = 0.3
    g.stroke(glass)
    g.fillStyle = `rgba(255,255,255,${lit ? 0.75 : 0.4})`
    g.beginPath()
    g.ellipse(-1.55, 8.4, 0.62, 2.5, -0.12, 0, Math.PI * 2)
    g.fill()
  })
}

function haloSprite(color) {
  return sprite(64, 64, 1, (g) => {
    const fill = g.createRadialGradient(32, 32, 0, 32, 32, 32)
    fill.addColorStop(0, color)
    fill.addColorStop(0.22, `${color}aa`)
    fill.addColorStop(0.55, `${color}33`)
    fill.addColorStop(1, `${color}00`)
    g.fillStyle = fill
    g.fillRect(0, 0, 64, 64)
  })
}

function ledSprite(color) {
  return sprite(24, 24, 1, (g) => {
    const fill = g.createRadialGradient(12, 12, 0, 12, 12, 12)
    fill.addColorStop(0, '#ffffff')
    fill.addColorStop(0.14, color)
    fill.addColorStop(0.4, `${color}66`)
    fill.addColorStop(1, `${color}00`)
    g.fillStyle = fill
    g.fillRect(0, 0, 24, 24)
  })
}

function buildSprites() {
  sprites = {
    bulbsLit: BULBS.map((color) => bulbSprite(color, true)),
    bulbsDark: BULBS.map((color) => bulbSprite(color, false)),
    halos: BULBS.map((color) => haloSprite(color.lit)),
    leds: LEDS.map(ledSprite)
  }
}

function buildStrands() {
  strands = racingCurves(14).map((curve) => {
    const bulbs = BULB_LINES.has(curve.index)
    const depth = curve.index / 13
    return {
      index: curve.index,
      depth,
      bulbs,
      walk: walkCurve(curve.segments, 3),
      lights: [],
      width: curve.width,
      // Back to front (the first few lines run above the hero on a wide
      // screen, so they do not hold the others up), the bulb wires last.
      start: Math.max(0, curve.index - 3) * 70 + (bulbs ? 260 : 0),
      duration: bulbs ? 1750 : 1450,
      sag: bulbs ? 30 : 18 + depth * 8
    }
  })
}

// The lights along a wire, at even steps of the size it is shown at.
function hang(strand) {
  const random = seeded(1225 + strand.index * 97)
  const gap = (strand.bulbs ? BULB_GAP : LED_GAP * lerp(1.4, 1, strand.depth)) / k
  const lights = []
  let n = 0
  for (let s = gap * lerp(0.3, 1, random()); s < strand.walk.total; s += gap * lerp(0.9, 1.1, random())) {
    lights.push({
      s,
      n,
      color: strand.bulbs ? (n + strand.index) % BULBS.length : Math.floor(random() * LEDS.length),
      phase: random() * Math.PI * 2,
      rate: lerp(0.6, 1.4, random()),
      swing: (random() < 0.5 ? -1 : 1) * lerp(9, 18, random()),
      tilt: (random() - 0.5) * 14
    })
    n += 1
  }
  strand.lights = lights
}

function layout() {
  const element = canvas.value
  if (!element || !context) return
  const box = element.getBoundingClientRect()
  width = box.width
  height = box.height
  ratio = Math.min(window.devicePixelRatio || 1, 2)
  element.width = Math.round(width * ratio)
  element.height = Math.round(height * ratio)
  k = Math.max(width / 1200, height / 520)
  ox = (width - 1200 * k) / 2
  oy = (height - 520 * k) / 2
  for (const strand of strands) {
    hang(strand)
    // How far along the wire the right edge of the screen is: the slack is
    // pulled out over the part that can be seen.
    const out = strand.walk.points.find((p) => ox + p.x * k > width + 30)
    strand.reach = out ? out.s : strand.walk.total
    for (const light of strand.lights) {
      light.birth = strand.start + strand.duration * easeOutCubicInverse(Math.min(1, light.s / strand.reach))
    }
  }
  measureText(box)
}

// The league's numbers and their labels, as tight boxes around the glyphs
// (the cells themselves are as wide as their columns): lights near them dim.
function measureText(box = canvas.value?.getBoundingClientRect()) {
  // The kept shapes carry the dimming (and the layout): work them out again.
  for (const strand of strands) strand.shape = null
  const hero = canvas.value?.parentElement
  if (!hero || !box) return
  const range = document.createRange()
  textRects = [...hero.querySelectorAll('.hero__stat dt, .hero__stat dd')].flatMap((node) => {
    range.selectNodeContents(node)
    const r = range.getBoundingClientRect()
    return r.width ? [{ l: r.left - box.left, t: r.top - box.top, r: r.right - box.left, b: r.bottom - box.top }] : []
  })
}

function pointAt(strand, s) {
  const points = strand.walk.points
  const i = clamp(Math.floor(s / strand.walk.step), 0, points.length - 2)
  const a = points[i]
  const b = points[i + 1]
  const f = clamp((s - a.s) / strand.walk.step, 0, 1)
  return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, nx: a.nx, ny: a.ny }
}

// How slack the wire is at time t (ms since the start): sagging while it
// is pulled out, then a damped snap once it is taut.
function slack(strand, t) {
  const p = (t - strand.start) / strand.duration
  if (p <= 0) return { head: 0, amount: 0 }
  if (p < 1) return { head: strand.reach * easeOutCubic(p), amount: strand.sag * (0.38 + 0.62 * (1 - p) ** 1.2) }
  const after = t - strand.start - strand.duration
  return { head: strand.reach, amount: after > 2200 ? 0 : strand.sag * 0.38 * Math.exp(-after / 260) * Math.cos((2 * Math.PI * after) / 560) }
}

function lightAt(strand, s, sl) {
  const base = pointAt(strand, s)
  const bend = sl.head > 0 && sl.amount ? sl.amount * Math.sin(Math.PI * clamp(s / sl.head, 0, 1)) : 0
  return { x: ox + (base.x + base.nx * bend) * k, y: oy + (base.y + base.ny * bend) * k, nx: base.nx, ny: base.ny }
}

// The controller: four ways of playing the lights, blended in turn.
function intensity(strand, light, seconds) {
  const modes = [
    () => 0.86 + 0.14 * Math.sin(seconds * 1.9 * light.rate + light.phase),
    () => 0.3 + 0.7 * (0.5 + 0.5 * Math.sin(seconds * 2.4 - light.n * (Math.PI / 2))) ** 2,
    () => 0.4 + 0.6 * Math.max(0, Math.sin(seconds * 1.3 * light.rate + light.phase) * Math.sin(seconds * 0.71 * light.rate + light.phase * 1.7)) ** 0.6,
    () => 0.28 + 0.72 * (0.5 + 0.5 * Math.sin(seconds * 1.25 - light.color * ((2 * Math.PI) / BULBS.length))) ** 1.5
  ]
  if (!strand.bulbs) return 0.32 + 0.68 * (0.5 + 0.5 * Math.sin(seconds * 1.1 * light.rate + light.phase)) ** 3
  const cycle = seconds / MODE_SECONDS
  const now = Math.floor(cycle) % modes.length
  const next = (now + 1) % modes.length
  const blend = smoothstep(0.82, 1, cycle % 1)
  return lerp(modes[now](), modes[next](), blend)
}

// 1 in the clear, falling smoothly to 0.2 right behind a number or a label.
function dimmed(x, y) {
  let near = Infinity
  for (const r of textRects) {
    near = Math.min(near, Math.hypot(Math.max(r.l - x, 0, x - r.r), Math.max(r.t - y, 0, y - r.b)))
  }
  return lerp(0.2, 1, smoothstep(2, 22, near))
}

const bulbScale = (strand) => lerp(0.95, 1.12, strand.depth) * clamp(k * 0.9, 0.85, 1.25)

// Where a wire runs at time t and where its lights hang on it, each with how
// much it dims for the numbers nearby. Once a wire has settled this no
// longer changes, so it is worked out once and kept (until the next layout).
function trace(strand, t) {
  const settled = reducedMotion.value || t > strand.start + strand.duration + 2200
  if (settled && strand.shape) return strand.shape
  const sl = settled ? { head: strand.reach, amount: 0 } : slack(strand, t)
  const shape = { path: null, lights: [] }
  if (sl.head > 0) {
    const path = new Path2D()
    let started = false
    for (const p of strand.walk.points) {
      if (p.s > sl.head) break
      const q = lightAt(strand, p.s, sl)
      if (q.x < -40) continue
      if (!started) path.moveTo(q.x, q.y)
      else path.lineTo(q.x, q.y)
      started = true
      if (q.x > width + 40) break
    }
    shape.path = started ? path : null
    // A bulb's glass hangs below the wire: dim it by where the glass is.
    const below = strand.bulbs ? 10 * bulbScale(strand) : 0
    for (const item of strand.lights) {
      if (item.s > sl.head) break
      const p = lightAt(strand, item.s, sl)
      if (p.x < -30 || p.x > width + 30 || p.y < -30 || p.y > height + 40) continue
      shape.lights.push({ item, p, dim: dimmed(p.x + p.nx * below, p.y + p.ny * below) })
    }
  }
  if (settled) strand.shape = shape
  return shape
}

function draw(t) {
  if (!context || !sprites) return
  const g = context
  const light = state.theme === 'light'
  const still = reducedMotion.value
  const seconds = t / 1000
  g.setTransform(ratio, 0, 0, ratio, 0, 0)
  g.clearRect(0, 0, width, height)
  for (const strand of strands) {
    const shape = trace(strand, t)
    if (!shape.path) continue
    // The wire, up to where it has got.
    if (strand.bulbs) {
      g.strokeStyle = light ? '#143322' : '#0d2a1b'
      g.lineWidth = 1.5 * Math.max(1, k * 0.85)
      g.stroke(shape.path)
      g.strokeStyle = light ? 'rgba(120,190,150,0.35)' : 'rgba(150,230,180,0.2)'
      g.lineWidth = 0.6
      g.stroke(shape.path)
    } else {
      g.strokeStyle = `rgba(${wire[0]}, ${wire[1]}, ${wire[2]}, ${0.1 + strand.depth * (light ? 0.18 : 0.2)})`
      g.lineWidth = strand.width * k * 0.75
      g.stroke(shape.path)
    }

    // Halos first (light adds up), then the lights themselves.
    const drawn = []
    for (const { item, p, dim } of shape.lights) {
      const age = still ? 10000 : t - item.birth
      if (age < 0) continue
      const pop = still ? 1 : 1 - Math.exp(-age / 110) * Math.cos(age / 70)
      const flash = still ? 1 : 1 + 1.1 * Math.exp(-age / 260)
      const level = (still ? 0.9 : intensity(strand, item, seconds)) * flash
      drawn.push({ item, p, dim, pop, level, age })
    }
    if (strand.bulbs) {
      const scale = bulbScale(strand)
      g.globalCompositeOperation = light ? 'source-over' : 'lighter'
      for (const { item, p, pop, level, dim } of drawn) {
        const cx = p.x + p.nx * 10 * scale
        const cy = p.y + p.ny * 10 * scale
        const r = 22 * scale * pop
        g.globalAlpha = clamp(level * (light ? 0.3 : 0.72), 0, 1) * dim * dim
        g.drawImage(sprites.halos[item.color], cx - r, cy - r, r * 2, r * 2)
      }
      g.globalCompositeOperation = 'source-over'
      for (const { item, p, pop, level, age, dim } of drawn) {
        const size = scale * pop
        const swingDeg = still ? 0 : item.swing * Math.exp(-age / 750) * Math.sin((2 * Math.PI * age) / 640)
          + 1.6 * Math.sin(seconds * 0.8 * item.rate + item.phase)
        const angle = Math.atan2(p.ny, p.nx) - Math.PI / 2 + ((item.tilt + swingDeg) * Math.PI) / 180
        g.save()
        g.translate(p.x, p.y)
        g.rotate(angle)
        g.scale(size, size)
        g.globalAlpha = lerp(0.4, 1, dim)
        g.drawImage(sprites.bulbsDark[item.color], -5, -1, 10, 21)
        g.globalAlpha = clamp(level, 0, 1) * dim
        g.drawImage(sprites.bulbsLit[item.color], -5, -1, 10, 21)
        g.restore()
      }
    } else {
      g.globalCompositeOperation = light ? 'source-over' : 'lighter'
      for (const { item, p, pop, level, dim } of drawn) {
        const r = lerp(3.4, 5.6, strand.depth) * pop * Math.max(0.9, k * 0.85)
        g.globalAlpha = clamp(level * (light ? 0.5 : 0.85) * lerp(0.55, 1, strand.depth), 0, 1) * dim
        g.drawImage(sprites.leds[item.color], p.x - r, p.y - r, r * 2, r * 2)
      }
      g.globalCompositeOperation = 'source-over'
    }
    g.globalAlpha = 1
  }
}

function loop(now) {
  frame = requestAnimationFrame(loop)
  const t = now - born
  const entering = t < 5200
  if (!entering && now - lastFrame < 1000 / IDLE_FPS) return
  lastFrame = now
  draw(t)
}

function start() {
  if (frame || !visible || document.hidden || reducedMotion.value || !context) return
  frame = requestAnimationFrame(loop)
}

function stop() {
  cancelAnimationFrame(frame)
  frame = 0
}

function handleVisibility() {
  if (document.hidden) stop()
  else start()
}

onMounted(() => {
  context = canvas.value?.getContext('2d')
  if (!context) return
  readWire()
  buildSprites()
  buildStrands()
  layout()
  born = performance.now()
  observer = new ResizeObserver(() => {
    layout()
    if (!frame) draw(performance.now() - born)
  })
  observer.observe(canvas.value)
  intersection = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting
    if (visible) start()
    else stop()
  })
  intersection.observe(canvas.value)
  document.addEventListener('visibilitychange', handleVisibility)
  // The numbers fade in and count up after the hero mounts: measure them
  // again as they settle.
  for (const delay of [1600, 4200]) {
    timers.push(window.setTimeout(() => {
      measureText()
      if (!frame) draw(performance.now() - born)
    }, delay))
  }
  if (reducedMotion.value) draw(0)
  else start()
})

// After the theme or the winter palette has changed the tokens on <html>.
watch(() => [state.theme, season.palette, season.winter], () => {
  readWire()
  if (!frame) draw(performance.now() - born)
}, { flush: 'post' })

watch(reducedMotion, (reduce) => {
  if (reduce) {
    stop()
    draw(0)
  } else {
    start()
  }
})

onBeforeUnmount(() => {
  stop()
  timers.forEach(window.clearTimeout)
  observer?.disconnect()
  intersection?.disconnect()
  document.removeEventListener('visibilitychange', handleVisibility)
})
</script>

<template>
  <canvas ref="canvas" class="garland" aria-hidden="true"></canvas>
</template>

<style scoped>
.garland {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>
