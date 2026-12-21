import { onUnmounted, ref, watch } from 'vue'

const TIME = 760
const STEPS = 40
const REST = 1300

// Minimum-jerk path that takes over the speed the edge already has, so a change
// of mind brakes and returns instead of starting again.
function path(from, speed, to, time) {
  const d = to - from
  const v = speed * time
  const [a, b, c] = [10 * d - 6 * v, 8 * v - 15 * d, 6 * d - 3 * v]
  return t => ({
    at: Math.min(1, Math.max(0, from + v * t + a * t ** 3 + b * t ** 4 + c * t ** 5)),
    speed: (v + 3 * a * t ** 2 + 4 * b * t ** 3 + 5 * c * t ** 4) / time
  })
}

/**
 * Slides lie in a pile by their number. Going forward pulls the next one in from
 * the right, going back pushes it out the same way, so both are one reversible move.
 * A slide is in place at 0 and completely off the screen at 1.
 *
 * Building a slide takes longer than a frame. So the slides are built one by one while the
 * page rests, and `kept` ones only show and hide: CSS restarts their entrance by itself.
 */
export function useSweep(root, index, motion, count) {
  const panes = ref([index()])
  const kept = ref([index()])
  const moving = ref([])
  // Slides called up while others still move.
  const rushed = ref([])
  const moves = new Map()

  function keep(i) {
    if (!kept.value.includes(i)) kept.value = [...kept.value, i].sort((a, b) => a - b)
  }

  // Nearest slides first. A press starts the wait again, so nothing is built during a move.
  let timer
  function build() {
    clearTimeout(timer)
    if (!motion.value) return
    const left = Array.from({ length: count() }, (_, i) => i).filter(i => !kept.value.includes(i))
    if (!left.length) return
    timer = setTimeout(() => {
      if (!moving.value.length) keep(left.sort((a, b) => Math.abs(a - index()) - Math.abs(b - index()))[0])
      build()
    }, performance.now() - pressed > REST ? 80 : REST)
  }
  let pressed = performance.now()
  watch(count, () => {
    pressed = performance.now()
    build()
  }, { immediate: true })

  function drop(gone) {
    for (const i of panes.value.filter(gone)) {
      moves.get(i)?.run?.forEach(run => run.cancel())
      moves.delete(i)
      moving.value = moving.value.filter(n => n !== i)
    }
    panes.value = panes.value.filter(i => !gone(i))
  }

  function steer(i, to) {
    const move = moves.get(i) || { to: 0, rest: 0 }
    if (move.to === to) return
    const t = move.run ? Math.min(1, (move.run[0].currentTime || 0) / move.time) : 0
    const now = move.run ? move.path(t) : { at: move.rest, speed: 0 }
    const time = TIME * Math.max(.6, Math.sqrt(Math.abs(to - now.at)))
    const next = { to, time, path: path(now.at, now.speed, to, time) }
    const pane = root.value.querySelector(`.pane[data-slide="${i}"]`)
    const stops = Array.from({ length: STEPS + 1 }, (_, n) => next.path(n / STEPS).at.toFixed(5))
    const options = { duration: time, fill: 'both' }
    next.run = [
      pane.querySelector('.sweep').animate(stops.map(p => ({ transform: `translateX(calc(var(--travel) * ${p})) skewX(-25deg)` })), options),
      pane.querySelector('.plate').animate(stops.map(p => ({ transform: `skewX(25deg) translateX(calc(var(--travel) * ${-p}))` })), options)
    ]
    // Without an exact start the new run waits for a paint, and slides flicked through slip for a frame.
    next.run.forEach(run => { run.startTime = document.timeline.currentTime })
    move.run?.forEach(run => run.cancel())
    moves.set(i, next)
    if (!moving.value.includes(i)) moving.value = [...moving.value, i]
    next.run[0].onfinish = () => {
      if (to) return drop(n => n === i)
      // In place: whatever lies under this slide is covered.
      drop(n => n < i)
      next.run.forEach(run => run.cancel())
      moves.delete(i)
      moving.value = moving.value.filter(n => n !== i)
    }
  }

  watch(index, target => {
    if (!panes.value.includes(target)) {
      const rush = moving.value.length || performance.now() - pressed < TIME
      rushed.value = [...rushed.value.filter(i => i !== target), ...(rush ? [target] : [])]
    }
    pressed = performance.now()
    build()
    if (!motion.value) {
      moves.clear()
      moving.value = []
      panes.value = [target]
      kept.value = [target]
    } else if (!panes.value.includes(target)) {
      if (panes.value.some(i => i < target)) moves.set(target, { to: 1, rest: 1 })
      panes.value = [...panes.value, target].sort((a, b) => a - b)
      keep(target)
    }
  })
  watch(index, target => {
    if (motion.value) panes.value.slice().forEach(i => steer(i, i > target ? 1 : 0))
  }, { flush: 'post' })
  onUnmounted(() => {
    clearTimeout(timer)
    moves.clear()
  })

  return { panes, kept, moving, rushed }
}
