<script setup>
// Liquid glass in the manner of iOS 26, as a layer: put it in as the first
// child of a positioned, rounded element and it fills it and takes its
// corners. The content stays on top (give it `position: relative`).
//
// The glass is a slab with a rounded, convex rim (a squircle profile, flat in
// the middle). Light passing through the rim is bent towards the inside, so
// what lies behind the element is stretched and curved along its edge, while
// the middle stays clear: lightly blurred, a touch brighter and more vivid.
// Light catches the rim as a thin bright line, strongest on the upper left
// shoulder and fainter on the opposite one. No colour fringes.
//
// How: for the box's size and corners a displacement map is computed on a
// canvas (signed distance to the rounded rectangle, the rim's slope, Snell's
// law with glass's index 1.5) and fed to an SVG filter that the layer uses as
// its backdrop-filter; the rim light is drawn on a canvas above. Only
// Chromium runs SVG filters on the backdrop; Safari and Firefox get the same
// glass without the bending (blur, tint and rim light), and
// prefers-reduced-transparency gets a solid plate.
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'

const props = defineProps({
  /** Width of the curved rim in px; 0 picks one from the box (a pill's is a third of its height). */
  bezel: { type: Number, default: 0 },
  /** How far the rim moves the picture behind it at most, px. */
  refraction: { type: Number, default: 0 },
  /** Blur of the backdrop seen through the glass, px. */
  blur: { type: Number, default: 1.5 },
  /** Strength of the rim light, 0 to 1. */
  specular: { type: Number, default: 1 },
  /** True while the element is pressed or held: the rim lights up a little more. */
  lit: { type: Boolean, default: false }
})

const IOR = 1.5
const LUT_SIZE = 256
const LIGHT = normalize(-0.55, -0.83)

const id = useId()
const filterId = `liquid-glass-${id}`
const root = ref(null)
const rim = ref(null)
const map = ref('')
const mapScale = ref(0)
const refractive = ref(false)
let observer = null
let frame = 0
let lastKey = ''

function normalize(x, y) {
  const length = Math.hypot(x, y) || 1
  return [x / length, y / length]
}

// How far light is moved sideways at each point across the rim, from its
// outer edge (0) to where the glass turns flat (1), normalised to 1 at most.
// The surface is a squircle, f(t) = (1 - (1 - t)^4)^(1/4): steep at the edge,
// flat inside. A ray through a surface tilted by theta leaves bent by
// theta - asin(sin(theta) / n); the shift grows with the glass it crosses.
const SHIFT = (() => {
  const table = new Float32Array(LUT_SIZE)
  let max = 0
  for (let i = 0; i < LUT_SIZE; i += 1) {
    const t = Math.min(0.999, Math.max(0.002, i / (LUT_SIZE - 1)))
    const inner = 1 - (1 - t) ** 4
    const height = inner ** 0.25
    const slope = (1 - t) ** 3 / inner ** 0.75
    const tilt = Math.atan(slope)
    const bend = tilt - Math.asin(Math.sin(tilt) / IOR)
    const shift = Math.tan(bend) * (0.3 + 0.7 * height)
    table[i] = shift
    max = Math.max(max, shift)
  }
  for (let i = 0; i < LUT_SIZE; i += 1) table[i] /= max
  table[LUT_SIZE - 1] = 0
  return table
})()

/**
 * Signed distance to a rounded rectangle (negative inside) and the outward
 * normal of its nearest edge, for a point of the box.
 */
function edgeOf(x, y, box) {
  const dx = x - box.cx
  const dy = y - box.cy
  const qx = Math.abs(dx) - box.ix
  const qy = Math.abs(dy) - box.iy
  const sx = dx < 0 ? -1 : 1
  const sy = dy < 0 ? -1 : 1
  if (qx > 0 && qy > 0) {
    const length = Math.hypot(qx, qy)
    return { distance: length - box.r, nx: (sx * qx) / length, ny: (sy * qy) / length }
  }
  if (qx > qy) return { distance: Math.max(qx, 0) + Math.min(qx, 0) - box.r, nx: sx, ny: 0 }
  return { distance: Math.max(qy, 0) + Math.min(qy, 0) - box.r, nx: 0, ny: sy }
}

function measureBox() {
  const element = root.value
  if (!element) return null
  const width = element.offsetWidth
  const height = element.offsetHeight
  if (!width || !height) return null
  const r = Math.min(parseFloat(getComputedStyle(element).borderTopLeftRadius) || 0, width / 2, height / 2)
  const short = Math.min(width, height)
  const bezel = Math.max(4, Math.min(props.bezel || short * 0.34, short / 2))
  return { width, height, r, bezel, cx: width / 2, cy: height / 2, ix: width / 2 - r, iy: height / 2 - r }
}

// The displacement map, one pixel per CSS pixel: red and green carry the
// shift on x and y (128 = none). Points inside the rim look back towards the
// middle, which stretches the picture outwards like a convex lens.
function drawMap(box) {
  const canvas = document.createElement('canvas')
  canvas.width = box.width
  canvas.height = box.height
  const context = canvas.getContext('2d')
  const image = context.createImageData(box.width, box.height)
  const data = image.data
  for (let y = 0; y < box.height; y += 1) {
    for (let x = 0; x < box.width; x += 1) {
      const i = (y * box.width + x) * 4
      const edge = edgeOf(x + 0.5, y + 0.5, box)
      const depth = -edge.distance
      let vx = 0
      let vy = 0
      if (depth > 0 && depth < box.bezel) {
        const shift = SHIFT[Math.round((depth / box.bezel) * (LUT_SIZE - 1))]
        vx = -edge.nx * shift
        vy = -edge.ny * shift
      }
      data[i] = Math.round(255 * (0.5 + vx / 2))
      data[i + 1] = Math.round(255 * (0.5 + vy / 2))
      data[i + 2] = 128
      data[i + 3] = 255
    }
  }
  context.putImageData(image, 0, 0)
  return canvas.toDataURL()
}

// Light on the rim, drawn at the screen's resolution so the line stays thin.
function drawRim(box) {
  const canvas = rim.value
  if (!canvas) return
  const ratio = Math.min(2, window.devicePixelRatio || 1)
  const width = Math.round(box.width * ratio)
  const height = Math.round(box.height * ratio)
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  const image = context.createImageData(width, height)
  const data = image.data
  const glowReach = box.bezel * 0.55
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const edge = edgeOf((x + 0.5) / ratio, (y + 0.5) / ratio, box)
      const depth = -edge.distance
      if (depth <= -0.6 || depth > box.bezel) continue
      const facing = edge.nx * LIGHT[0] + edge.ny * LIGHT[1]
      const lit = Math.max(0, facing) ** 1.6 + 0.5 * Math.max(0, -facing) ** 1.6
      // A crisp line on the very edge, a soft sheen inside it, and a faint
      // line all the way round so the shape always reads.
      const line = Math.exp(-(((depth - 0.35) / 0.75) ** 2))
      const sheen = Math.exp(-((depth / glowReach) ** 2))
      const alpha = Math.min(1, lit * (0.95 * line + 0.32 * sheen) + 0.16 * line)
      const i = (y * width + x) * 4
      data[i] = 255
      data[i + 1] = 255
      data[i + 2] = 255
      data[i + 3] = Math.round(255 * alpha)
    }
  }
  context.putImageData(image, 0, 0)
}

function render() {
  frame = 0
  const box = measureBox()
  if (!box) return
  const key = `${box.width}x${box.height}r${box.r}b${box.bezel}`
  if (key === lastKey) return
  lastKey = key
  drawRim(box)
  if (!refractive.value) return
  const reach = props.refraction || box.bezel * 0.9
  map.value = drawMap(box)
  mapScale.value = reach * 2
}

function schedule() {
  if (!frame) frame = requestAnimationFrame(render)
}

function supportsBackdropSvg() {
  const agent = navigator.userAgent
  // WebKit and Gecko accept the syntax but do not render SVG backdrop filters.
  if ((/Safari/.test(agent) && !/Chrome|Chromium|Edg/.test(agent)) || /Firefox/.test(agent)) return false
  const probe = document.createElement('div')
  probe.style.backdropFilter = `url(#${filterId})`
  return probe.style.backdropFilter !== ''
}

const style = computed(() => ({
  '--glass-filter-url': `url(#${filterId})`,
  '--glass-rim': props.specular * (props.lit ? 1.25 : 1)
}))

watch(() => [props.bezel, props.refraction], () => {
  lastKey = ''
  schedule()
})

onMounted(() => {
  refractive.value = supportsBackdropSvg()
  render()
  observer = new ResizeObserver(schedule)
  observer.observe(root.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  if (frame) cancelAnimationFrame(frame)
})
</script>

<template>
  <span ref="root" class="liquid-glass" :class="refractive && map ? 'is-refractive' : 'is-frosted'" :style="style" aria-hidden="true">
    <svg class="liquid-glass__defs" xmlns="http://www.w3.org/2000/svg" focusable="false">
      <defs>
        <filter :id="filterId" color-interpolation-filters="sRGB" x="0%" y="0%" width="100%" height="100%">
          <feGaussianBlur in="SourceGraphic" :stdDeviation="blur" edgeMode="duplicate" result="soft" />
          <feImage x="0" y="0" width="100%" height="100%" preserveAspectRatio="none" :href="map" result="map" />
          <feDisplacementMap in="soft" in2="map" :scale="mapScale" xChannelSelector="R" yChannelSelector="G" />
        </filter>
      </defs>
    </svg>
    <canvas ref="rim" class="liquid-glass__rim"></canvas>
  </span>
</template>

<style scoped>
.liquid-glass {
  /* A thin wash keeps words on the glass readable over any picture: a touch
     of light on the dark site, a veil of white on the light one. */
  --glass-tint: rgba(255, 255, 255, 0.06);
  --glass-shade: rgba(0, 0, 0, 0.1);
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  border-radius: inherit;
  background: linear-gradient(180deg, var(--glass-tint), transparent 60%), var(--glass-shade);
  pointer-events: none;
}

:root[data-theme='light'] .liquid-glass {
  --glass-tint: rgba(255, 255, 255, 0.5);
  --glass-shade: rgba(255, 255, 255, 0.14);
}

.liquid-glass__defs {
  position: absolute;
  width: 0;
  height: 0;
  overflow: hidden;
}

.is-refractive {
  -webkit-backdrop-filter: var(--glass-filter-url) saturate(1.8) brightness(1.06);
  backdrop-filter: var(--glass-filter-url) saturate(1.8) brightness(1.06);
}

.is-frosted {
  -webkit-backdrop-filter: blur(6px) saturate(1.8) brightness(1.06);
  backdrop-filter: blur(6px) saturate(1.8) brightness(1.06);
}

.liquid-glass__rim {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border-radius: inherit;
  opacity: calc(0.85 * var(--glass-rim));
  transition: opacity var(--dur-2) var(--ease-out);
}

:root[data-theme='light'] .liquid-glass__rim {
  opacity: var(--glass-rim);
}

@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .is-frosted {
    background: light-dark(rgba(255, 255, 255, 0.82), rgba(16, 22, 36, 0.82));
  }
}

/* People who ask for less transparency get a solid plate with the same rim. */
@media (prefers-reduced-transparency: reduce) {
  .liquid-glass {
    background: var(--c-surface-solid);
    -webkit-backdrop-filter: none;
    backdrop-filter: none;
  }
}
</style>
