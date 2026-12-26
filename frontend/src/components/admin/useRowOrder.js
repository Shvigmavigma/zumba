// Moving a row of an editable list by its handle: dragged with a mouse or a
// finger, or with the arrow keys while the handle has the focus. Rows carry
// `data-row` with their place in the list.
import { nextTick, onBeforeUnmount, ref } from 'vue'

const EDGE = 90

/** @param {(from: number, to: number) => void} move */
export function useRowOrder(move) {
  const dragging = ref(-1)
  let list = null
  let pointer = null
  let frame = 0

  function step() {
    if (dragging.value < 0) return
    // Near the edge of the window the page goes along.
    if (pointer.y < EDGE) window.scrollBy(0, -10)
    else if (pointer.y > window.innerHeight - EDGE) window.scrollBy(0, 10)
    // By place, not by what is under the pointer: the rows slide there (v-flow).
    const y = pointer.y - list.getBoundingClientRect().top
    const row = [...list.querySelectorAll(':scope > [data-row]:not([inert])')].find((item) => {
      const top = item.offsetTop - (item.offsetParent === list ? 0 : list.offsetTop)
      return y >= top && y < top + item.offsetHeight
    })
    if (row) {
      const to = Number(row.dataset.row)
      if (to !== dragging.value) {
        move(dragging.value, to)
        dragging.value = to
      }
    }
    frame = requestAnimationFrame(step)
  }

  function track(event) {
    pointer = { x: event.clientX, y: event.clientY }
  }

  function stop() {
    cancelAnimationFrame(frame)
    dragging.value = -1
    window.removeEventListener('pointermove', track)
    window.removeEventListener('pointerup', stop)
    window.removeEventListener('pointercancel', stop)
  }

  function start(event, index) {
    if (event.button) return
    list = event.currentTarget.closest('[data-rows]')
    track(event)
    dragging.value = index
    window.addEventListener('pointermove', track)
    window.addEventListener('pointerup', stop)
    window.addEventListener('pointercancel', stop)
    frame = requestAnimationFrame(step)
  }

  async function onKey(event, index, length) {
    const to = index + ({ ArrowUp: -1, ArrowDown: 1 }[event.key] || 0)
    if (to === index) return
    event.preventDefault()
    if (to < 0 || to >= length) return
    const handle = event.currentTarget
    move(index, to)
    await nextTick()
    handle.focus()
  }

  onBeforeUnmount(stop)
  return { dragging, start, onKey }
}
