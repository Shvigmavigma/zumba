// On-site notifications: the unread count the header shows, kept fresh while
// the site is open (every minute and whenever the tab comes back), and the
// text of each kind of notification from its stored parameters.
import { reactive } from 'vue'
import { api } from './api'
import { state } from './store'

const POLL_MS = 60_000

export const notificationState = reactive({ unread: 0 })

let timer = null
let started = false

export async function refreshUnread() {
  if (!state.user) {
    notificationState.unread = 0
    return
  }
  try {
    const result = await api('/notifications/unread-count')
    notificationState.unread = Number(result?.unread) || 0
  } catch {
    // The badge keeps its last count; the next poll tries again.
  }
}

function onVisible() {
  if (document.visibilityState === 'visible') refreshUnread()
}

/** Starts the polling once for the whole app. */
export function startNotificationPolling() {
  if (started) return
  started = true
  refreshUnread()
  timer = window.setInterval(() => {
    if (document.visibilityState === 'visible') refreshUnread()
  }, POLL_MS)
  document.addEventListener('visibilitychange', onVisible)
  window.addEventListener('focus', refreshUnread)
}

export function stopNotificationPolling() {
  if (!started) return
  started = false
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', onVisible)
  window.removeEventListener('focus', refreshUnread)
}

/** Where a notification leads: the race or championship of the crew. */
export function notificationLink(notification) {
  const params = notification?.params || {}
  if (!params.event_id) return null
  return params.event_kind === 'championship' ? `/championships?id=${params.event_id}` : `/races/${params.event_id}`
}
