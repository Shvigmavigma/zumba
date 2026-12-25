// iRacing Customer ID: its states in a profile, and the backend's iRacing
// errors (docs/iracing-api.md). api.js uses it, so it imports nothing.

export const IRACING_GAME = 'iRacing'
/** Digits only, no leading zero: the rule of the backend, also as an input's `pattern`. */
export const IRACING_ID_PATTERN = '[1-9][0-9]{0,11}'
const VALID_ID = new RegExp(`^${IRACING_ID_PATTERN}$`)

/** An empty field is valid: the ID is optional. */
export function iracingIdIsValid(value) {
  const text = String(value ?? '').trim()
  return !text || VALID_ID.test(text)
}

/**
 * Where a pilot's ID stands.
 * @param {Record<string, any> | null | undefined} user the pilot's own profile, or a request in moderation
 * @returns {{ confirmed: string, pending: string, removing: boolean, rejected: string, reason: string, status: string }}
 */
export function iracingIdState(user) {
  const confirmed = user?.iracing_id || ''
  const changes = user?.pending_profile_changes || {}
  const waiting = 'iracing_id' in changes
  const pending = changes.iracing_id || ''
  const removing = waiting && !pending && Boolean(confirmed)
  const rejection = user?.last_rejection
  const refused = !waiting && rejection?.request_type === 'profile' ? rejection.request_snapshot?.iracing_id || '' : ''
  // A number approved after the refusal leaves nothing to report.
  const rejected = refused === confirmed ? '' : refused
  const status = confirmed ? 'confirmed' : pending ? 'pending' : rejected ? 'rejected' : 'empty'
  return { confirmed, pending, removing, rejected, reason: rejected ? rejection.reason || '' : '', status }
}

/**
 * Why this pilot cannot enter: 'required', 'pending' or '' when nothing is in
 * the way. Championships, their stages and team races do not ask for the ID, and a profile
 * without the field (saved before the site knew it) is left to the backend.
 */
export function iracingEntryBlock(race, user) {
  if (race?.game !== IRACING_GAME || race.championship_id || race.is_team_event || !user || user.iracing_id === undefined) return ''
  const { confirmed, pending } = iracingIdState(user)
  return confirmed ? '' : pending ? 'pending' : 'required'
}

/** The messages key of an iRacing error or null for any other code. */
export function iracingErrorKey(code) {
  return /^iracing_[a-z_]+$/.test(code || '') ? `iracing.errors.${code}` : null
}

/**
 * Who of a crew has no ID or still waits for it, by name.
 * @param {{ code?: string, params?: Record<string, any> }} error
 * @param {(userId: number) => string} nameOf
 */
export function iracingBlockedPilots(error, nameOf) {
  if (!['iracing_id_required', 'iracing_id_pending'].includes(error?.code)) return null
  const names = (ids) => (ids || []).map(Number).map(nameOf).filter(Boolean).join(', ')
  return { missing: names(error.params?.missing_user_ids), pending: names(error.params?.pending_user_ids) }
}

/** "1 lap", "5 laps" in the language's own plural form. */
export function lapsText(t, locale, laps) {
  return t(`iracing.laps.${new Intl.PluralRules(locale === 'en' ? 'en' : 'ru').select(laps)}`, { laps })
}

/**
 * The races behind the iRating shown now. iRacing keeps an iRating per licence
 * category, so races of another or an unknown category are not comparable.
 */
export function iratingHistory(stats) {
  if (!stats?.license_category || stats.irating === null) return []
  return stats.history.filter((item) => item.license_category === stats.license_category)
}

/** Races that still read as separate points on the small line. */
const LINE_RACES = 8
/** Smallest iRating range the line's height stands for: a few points must not look like a cliff. */
const LINE_MIN_SPREAD = 50

/**
 * The iRating line of a profile: the latest races, oldest first, placed as
 * percents of its box, each with its change since the league race before it.
 * @param {{ irating: number }[]} history
 * @returns {{ irating: number, change: number | null, x: number, y: number }[]} empty until there are two races to join
 */
export function iratingLine(history) {
  if (!history || history.length < 2) return []
  const races = history.map((item, index) => ({ ...item, change: index ? item.irating - history[index - 1].irating : null })).slice(-LINE_RACES)
  const values = races.map((item) => item.irating)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const spread = Math.max(LINE_MIN_SPREAD, max - min)
  return races.map((item, index) => ({ ...item, x: (index / (races.length - 1)) * 100, y: 50 - ((item.irating - (min + max) / 2) / spread) * 100 }))
}
