// How many pilot profiles and crews wait for moderation: the tab counters of
// the moderation page. The pages refresh them after every decision.
import { reactive } from 'vue'
import { api } from './api'
import { crewApi } from './crews'

export const moderationCounts = reactive({ users: null, crews: null })

// The pilot queue allows only 3 requests a minute, and the hub, its counter and
// the pilots tab all need it: they share one answer for this long.
const USERS_TTL_MS = 30_000
let users = null

export function loadPendingUsers() {
  if (users && Date.now() - users.at < USERS_TTL_MS) return users.request
  const entry = { at: Date.now() }
  entry.request = api('/users/moderation/pending').then(
    (list) => {
      moderationCounts.users = list.length
      return list
    },
    (err) => {
      if (users === entry) users = null
      throw err
    },
  )
  users = entry
  return entry.request
}

// A decision is applied to the shared list instead of asking the server again.
export async function dropPendingUser(id) {
  if (!users) return
  const entry = users
  const list = (await entry.request).filter((item) => item.id !== id)
  entry.request = Promise.resolve(list)
  moderationCounts.users = list.length
}

export async function refreshModerationCounts() {
  const [, crews] = await Promise.allSettled([loadPendingUsers(), crewApi.moderation('pending')])
  if (crews.status === 'fulfilled') moderationCounts.crews = crews.value.length
}
