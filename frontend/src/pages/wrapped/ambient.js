import { onMounted, onUnmounted } from 'vue'
import { frameThrottle } from '../../ui/motion/env'
import { motion } from './motion'

/** Stops every running animation while the tab is hidden and resumes the same ones. */
export function usePauseWhenHidden() {
  let paused = []
  function sync() {
    if (document.hidden) {
      paused = document.getAnimations().filter(a => a.playState === 'running')
      paused.forEach(a => a.pause())
    } else {
      paused.filter(a => a.playState === 'paused').forEach(a => a.play())
      paused = []
    }
  }
  onMounted(() => document.addEventListener('visibilitychange', sync))
  onUnmounted(() => document.removeEventListener('visibilitychange', sync))
}

/** Shifts the target a few pixels after a pointer, a finger or the phone's tilt. */
export function useParallax(target, reach = 16) {
  let origin
  const move = frameThrottle((x, y) => {
    if (!target.value) return
    const clamp = n => Math.max(-1, Math.min(1, n)) * reach
    target.value.style.translate = motion.value ? clamp(x) + 'px ' + clamp(y) + 'px' : ''
  })
  const pointer = e => move(1 - 2 * e.clientX / innerWidth, 1 - 2 * e.clientY / innerHeight)
  const touch = e => pointer(e.touches[0])
  function tilt(e) {
    if (e.gamma == null || e.beta == null) return
    origin ??= e
    move((e.gamma - origin.gamma) / 22, (e.beta - origin.beta) / 22)
  }
  const passive = { passive: true }
  // iOS shows a permission prompt for the gyroscope. Touch is enough there.
  const gyro = window.DeviceOrientationEvent && !DeviceOrientationEvent.requestPermission
  onMounted(() => {
    window.addEventListener('mousemove', pointer, passive)
    window.addEventListener('touchmove', touch, passive)
    if (gyro) window.addEventListener('deviceorientation', tilt, passive)
  })
  onUnmounted(() => {
    window.removeEventListener('mousemove', pointer)
    window.removeEventListener('touchmove', touch)
    window.removeEventListener('deviceorientation', tilt)
  })
}
