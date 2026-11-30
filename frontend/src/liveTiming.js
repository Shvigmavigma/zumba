import { onMounted, onBeforeUnmount, reactive, watch } from 'vue'
import { API_BASE } from './api'

export const timing = reactive({ serverId: '1', active: false, stale: false, loaded: false, session: null, updated: 0, receivedAt: 0, snapshotAgeMs: 0 })
export const servers = reactive({
  '1': { id: '1', active: false, loaded: false },
  '2': { id: '2', active: false, loaded: false }
})

export function selectTimingServer(id) {
  if (timing.serverId === id) return
  Object.assign(timing, { serverId: id, active: false, stale: false, loaded: false, session: null, updated: 0, receivedAt: 0, snapshotAgeMs: 0 })
}

// One poller feeds both the navigation indicator and the open timing page.
export function useTimingPolling(route) {
  let timer
  let controller
  let stop
  const serverTimers = {}
  const serverControllers = {}
  let disposed = false

  async function pollServer(id) {
    clearTimeout(serverTimers[id])
    serverControllers[id]?.abort()
    if (document.hidden || disposed) {
      serverControllers[id] = null
      return
    }
    const controller = new AbortController()
    serverControllers[id] = controller
    const timeout = setTimeout(() => controller.abort(), 8000)
    try {
      const response = await fetch(API_BASE + '/live-timing/ac/servers/' + id, { signal: controller.signal, cache: 'no-store' })
      if (!response.ok) throw new Error(String(response.status))
      const data = await response.json()
      if (serverControllers[id] === controller) Object.assign(servers[id], data, { loaded: true })
    } catch {
      if (serverControllers[id] === controller) Object.assign(servers[id], { active: false, loaded: true, track: null, sessionType: null, clients: null, capacity: null })
    } finally {
      clearTimeout(timeout)
      if (serverControllers[id] === controller && !document.hidden && !disposed) serverTimers[id] = setTimeout(() => pollServer(id), 10000)
    }
  }

  function onVisibilityChange() {
    poll()
    for (const id of Object.keys(servers)) pollServer(id)
  }

  async function poll() {
    clearTimeout(timer)
    controller?.abort()
    if (document.hidden) return
    const current = new AbortController()
    controller = current
    const full = route.path === '/live/ac'
    const timeout = setTimeout(() => current.abort(), 9000)
    try {
      const query = new URLSearchParams({ server_id: timing.serverId })
      if (!full) query.set('status_only', 'true')
      const response = await fetch(API_BASE + '/live-timing/ac?' + query, {
        signal: current.signal, cache: 'no-store'
      })
      if (!response.ok) throw new Error(String(response.status))
      const data = await response.json()
      if (controller !== current) return
      timing.active = data.active
      timing.stale = data.stale
      timing.updated = data.updated
      if (full) Object.assign(timing, { session: data.session, updated: data.updated, receivedAt: Date.now(), snapshotAgeMs: data.snapshotAgeMs || 0, loaded: true })
    } catch {
      if (controller !== current) return
      if (full && !timing.stale && timing.receivedAt) {
        timing.snapshotAgeMs += Math.max(0, Date.now() - timing.receivedAt)
        timing.receivedAt = Date.now()
      }
      timing.active = timing.updated > 0 && Date.now() / 1000 - timing.updated < 60
      timing.stale = timing.active
      if (full) {
        timing.loaded = true
        if (Date.now() / 1000 - timing.updated >= 60) timing.session = null
      }
    } finally {
      clearTimeout(timeout)
      if (controller === current && !document.hidden) timer = setTimeout(poll, full ? 2000 : 15000)
    }
  }

  onMounted(() => {
    stop = watch(() => [route.path === '/live/ac', timing.serverId], poll, { immediate: true, flush: 'sync' })
    for (const id of Object.keys(servers)) pollServer(id)
    document.addEventListener('visibilitychange', onVisibilityChange)
  })
  onBeforeUnmount(() => {
    disposed = true
    stop?.()
    clearTimeout(timer)
    for (const id of Object.keys(servers)) {
      clearTimeout(serverTimers[id])
      serverControllers[id]?.abort()
    }
    controller?.abort()
    controller = null
    document.removeEventListener('visibilitychange', onVisibilityChange)
  })
}
