// Crew races: the name rules (the same as the backend's app/crews.py), the
// API paths of a crew event and the messages for the backend's crew errors.
import { api } from './api'

export { crewErrorKey } from './crewErrors'

export const CREW_NAME_MAX_LENGTH = 24
/** The most pilots a crew can be set to hold, the creator included (as app/schemas.py). */
export const CREW_MAX_PILOTS = 6
// Latin and Cyrillic letters, digits and spaces: nothing else.
const CREW_NAME_PATTERN = /^[A-Za-zА-Яа-яЁё0-9 ]+$/

/** The name as the server stores it: spaces folded and trimmed. */
export function normalizeCrewName(value) {
  return String(value || '').replace(/ {2,}/g, ' ').trim()
}

/**
 * Why the name cannot be used, as a messages key under crews.name, or ''.
 * @param {string} value
 * @returns {'' | 'required' | 'tooLong' | 'characters'}
 */
export function crewNameIssue(value) {
  const name = normalizeCrewName(value)
  if (!name) return 'required'
  if (name.length > CREW_NAME_MAX_LENGTH) return 'tooLong'
  if (!CREW_NAME_PATTERN.test(name)) return 'characters'
  return ''
}

/** Base path of a crew event's endpoints. */
export function crewEventPath(kind, id) {
  return kind === 'championship' ? `/championships/${id}` : `/races/${id}`
}

export const crewApi = {
  list: (kind, id) => api(`${crewEventPath(kind, id)}/crews`),
  register: (kind, id, body) => api(`${crewEventPath(kind, id)}/crews`, { method: 'POST', body }),
  registerManually: (kind, id, body) => api(`${crewEventPath(kind, id)}/crews/manual`, { method: 'POST', body }),
  update: (crewId, body) => api(`/crews/${crewId}`, { method: 'PATCH', body }),
  invite: (crewId, userId) => api(`/crews/${crewId}/invitations`, { method: 'POST', body: { user_id: userId } }),
  removeMember: (crewId, userId) => api(`/crews/${crewId}/members/${userId}`, { method: 'DELETE' }),
  remove: (crewId) => api(`/crews/${crewId}`, { method: 'DELETE' }),
  accept: (memberId) => api(`/crew-members/${memberId}/accept`, { method: 'POST' }),
  decline: (memberId) => api(`/crew-members/${memberId}/decline`, { method: 'POST' }),
  moderation: (status) => api(`/crews/moderation${status ? `?status_filter=${status}` : ''}`),
  approve: (crewId) => api(`/crews/${crewId}/approve`, { method: 'POST' }),
  reject: (crewId, reason) => api(`/crews/${crewId}/reject`, { method: 'POST', body: { reason } }),
  staffUpdate: (crewId, body) => api(`/crews/${crewId}/staff`, { method: 'PATCH', body }),
  staffAddMember: (crewId, userId) => api(`/crews/${crewId}/staff/members`, { method: 'POST', body: { user_id: userId } }),
  staffRemoveMember: (crewId, userId) => api(`/crews/${crewId}/staff/members/${userId}`, { method: 'DELETE' })
}

/** A pilot's display name from a crew member's user payload. */
export function crewPilotName(user, fallback = '') {
  if (!user) return fallback
  const full = [user.first_name, user.last_name].filter(Boolean).join(' ').trim()
  return full || user.nickname || user.login || fallback
}
