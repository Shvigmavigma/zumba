<script setup>
// Snow falling behind the page, in place of the background's light trails.
// Three depths: far flakes small, faint and slow; near ones larger, some of
// them six-armed crystals, falling faster and swaying more. A soft wind
// leans the whole fall now and then.
//
// Cost: one 2D canvas at no more than 1.5× pixel density, 30 frames a
// second like the background, flakes pre-drawn once as sprites and stamped,
// their number scaled to the screen (about 60 on a phone, 220 at most). It
// stops while the tab is hidden and does not run with reduced motion.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { state } from '../store'
import { reducedMotion } from '../ui/motion/env'

const canvas = ref(null)
const FRAME_INTERVAL = 1000 / 30
const MAX_FLAKES = 220
const AREA_PER_FLAKE = 9500
const LAYERS = [
  { share: 0.5, size: [1.2, 2.4], speed: [16, 28], sway: 10, alpha: [0.28, 0.5], crystal: 0 },
  { share: 0.35, size: [2.4, 3.8], speed: [28, 44], sway: 18, alpha: [0.45, 0.75], crystal: 0.08 },
  { share: 0.15, size: [3.4, 5.6], speed: [44, 68], sway: 26, alpha: [0.6, 0.95], crystal: 0.5 }
]

let context = null
let flakes = []
let sprites = null
let frame = 0
let lastFrame = 0
let width = 0
let height = 0
let ratio = 1
let wind = 0
let windTarget = 0
let nextGust = 0

const random = (min, max) => min + Math.random() * (max - min)

// White on the dark site; on the light one white flakes would vanish, so
// they are a cool grey-blue with a lighter heart.
function paletteFor(theme) {
  return theme === 'light'
    ? { core: 'rgba(255,255,255,1)', edge: 'rgba(120,148,205,0.95)', arm: 'rgba(110,140,200,1)' }
    : { core: 'rgba(255,255,255,1)', edge: 'rgba(214,230,255,0.9)', arm: 'rgba(235,244,255,1)' }
}

function drawSprites(theme) {
  const colors = paletteFor(theme)
  const size = 64
  const dot = document.createElement('canvas')
  dot.width = dot.height = size
  const d = dot.getContext('2d')
  const glow = d.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  glow.addColorStop(0, colors.core)
  glow.addColorStop(0.45, colors.edge)
  glow.addColorStop(1, 'rgba(255,255,255,0)')
  d.fillStyle = glow
  d.fillRect(0, 0, size, size)

  const crystal = document.createElement('canvas')
  crystal.width = crystal.height = size
  const c = crystal.getContext('2d')
  c.translate(size / 2, size / 2)
  c.strokeStyle = colors.arm
  c.lineCap = 'round'
  for (let arm = 0; arm < 6; arm += 1) {
    c.rotate(Math.PI / 3)
    c.lineWidth = 3.2
    c.beginPath()
    c.moveTo(0, 0)
    c.lineTo(0, -26)
    c.stroke()
    c.lineWidth = 2.4
    for (const [at, len] of [[-11, 8], [-19, 6]]) {
      c.beginPath()
      c.moveTo(0, at)
      c.lineTo(len, at - len * 0.9)
      c.moveTo(0, at)
      c.lineTo(-len, at - len * 0.9)
      c.stroke()
    }
  }
  c.fillStyle = colors.core
  c.beginPath()
  c.arc(0, 0, 4, 0, Math.PI * 2)
  c.fill()
  return { dot, crystal }
}

function makeFlake(layer, anywhere) {
  const size = random(...layer.size)
  return {
    layer,
    x: random(-20, width + 20),
    y: anywhere ? random(-20, height) : random(-60, -10),
    size: Math.random() < layer.crystal ? size * 2.1 : size,
    crystal: Math.random() < layer.crystal,
    speed: random(...layer.speed),
    phase: random(0, Math.PI * 2),
    swayRate: random(0.4, 1.1),
    spin: random(-0.6, 0.6),
    angle: random(0, Math.PI * 2),
    alpha: random(...layer.alpha)
  }
}

function populate() {
  const total = Math.min(MAX_FLAKES, Math.round((width * height) / AREA_PER_FLAKE))
  flakes = LAYERS.flatMap((layer) => Array.from({ length: Math.round(total * layer.share) }, () => makeFlake(layer, true)))
}

function resize() {
  const element = canvas.value
  if (!element) return
  ratio = Math.min(window.devicePixelRatio || 1, 1.5)
  width = window.innerWidth
  height = window.innerHeight
  element.width = Math.round(width * ratio)
  element.height = Math.round(height * ratio)
  context.setTransform(ratio, 0, 0, ratio, 0, 0)
  populate()
  draw(0)
}

function draw(dt) {
  if (!context) return
  context.clearRect(0, 0, width, height)
  const now = performance.now() / 1000
  if (now > nextGust) {
    windTarget = random(-14, 22)
    nextGust = now + random(5, 11)
  }
  wind += (windTarget - wind) * Math.min(1, dt * 0.4)
  for (const flake of flakes) {
    if (dt) {
      flake.y += flake.speed * dt
      flake.x += (Math.sin(now * flake.swayRate + flake.phase) * flake.layer.sway * 0.35 + wind * (flake.speed / 50)) * dt
      flake.angle += flake.spin * dt
      if (flake.y > height + 12) Object.assign(flake, makeFlake(flake.layer, false))
      if (flake.x > width + 24) flake.x = -20
      else if (flake.x < -24) flake.x = width + 20
    }
    const size = flake.size
    context.globalAlpha = flake.alpha
    if (flake.crystal) {
      context.save()
      context.translate(flake.x, flake.y)
      context.rotate(flake.angle)
      context.drawImage(sprites.crystal, -size / 2, -size / 2, size, size)
      context.restore()
    } else {
      context.drawImage(sprites.dot, flake.x - size, flake.y - size, size * 2, size * 2)
    }
  }
  context.globalAlpha = 1
}

function loop(now) {
  frame = requestAnimationFrame(loop)
  if (now - lastFrame < FRAME_INTERVAL) return
  const dt = Math.min(0.1, (now - (lastFrame || now)) / 1000)
  lastFrame = now
  draw(dt)
}

function start() {
  if (frame || reducedMotion.value || document.hidden || !context) return
  lastFrame = 0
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
  sprites = drawSprites(state.theme)
  resize()
  window.addEventListener('resize', resize)
  document.addEventListener('visibilitychange', handleVisibility)
  start()
})

watch(() => state.theme, (theme) => {
  if (!context) return
  sprites = drawSprites(theme)
  draw(0)
})

watch(reducedMotion, (reduce) => (reduce ? stop() : start()))

onBeforeUnmount(() => {
  stop()
  window.removeEventListener('resize', resize)
  document.removeEventListener('visibilitychange', handleVisibility)
})
</script>

<template>
  <canvas v-show="!reducedMotion" ref="canvas" class="snowfall" aria-hidden="true"></canvas>
</template>

<style scoped>
.snowfall {
  position: fixed;
  inset: 0;
  z-index: -1;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>
