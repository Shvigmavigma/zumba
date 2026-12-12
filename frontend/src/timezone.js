import { state } from './store'

// The picker intentionally exposes one fixed UTC offset for every hour from
// -24 through +24.  JavaScript's IANA database does not contain all of those
// offsets (and some offsets change with DST), so the fixed options use a small
// `UTC+HH`/`UTC-HH` identifier and are formatted by the helpers below.
const fixedUtcOffsets = Array.from({ length: 49 }, (_, index) => index - 24)
  .filter((offset) => offset !== 3)

const fixedTimeZoneOptions = fixedUtcOffsets.map((offset) => {
  const sign = offset < 0 ? '-' : '+'
  const hours = String(Math.abs(offset)).padStart(2, '0')
  const value = `UTC${sign}${hours}`
  return { value, shortLabel: value, label: value }
})

// Keep the two real +03 zones as separate choices, since Kyiv observes DST
// while Moscow stays on UTC+03 year-round.
const cityTimeZoneOptions = [
  { value: 'Europe/Kyiv', shortLabel: 'Kyiv', label: 'Kyiv UTC+03' },
  { value: 'Europe/Moscow', shortLabel: 'MSK', label: 'MSK UTC+03' }
]

const supportedTimeZoneValues = new Set([
  ...fixedTimeZoneOptions.map((item) => item.value),
  ...cityTimeZoneOptions.map((item) => item.value)
])

function fixedOffsetMinutes(timeZone) {
  const match = /^UTC([+-])(\d{2})(?::?(\d{2}))?$/.exec(timeZone || '')
  if (!match) return null
  const hours = Number(match[2])
  const minutes = Number(match[3] || 0)
  if (hours > 24 || minutes > 59 || (hours === 24 && minutes !== 0)) return null
  const total = (hours * 60) + minutes
  return match[1] === '-' ? -total : total
}

function dateForTimeZone(value, timeZone) {
  const date = parseInstant(value) || new Date(Number.NaN)
  const offset = fixedOffsetMinutes(timeZone)
  return offset === null ? date : new Date(date.getTime() + (offset * 60 * 1000))
}

const scheduleTimeZone = 'Europe/Moscow'

function timeZoneDateParts(value, timeZone) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).formatToParts(new Date(value))
  return Object.fromEntries(parts.filter((part) => part.type !== 'literal').map((part) => [part.type, part.value]))
}

function timeZoneOffsetMinutes(value, timeZone) {
  const fixedOffset = fixedOffsetMinutes(timeZone)
  if (fixedOffset !== null) return fixedOffset
  const rawOffset = new Intl.DateTimeFormat('en-US', {
    timeZone,
    timeZoneName: 'shortOffset',
    hour: '2-digit'
  }).formatToParts(new Date(value)).find((part) => part.type === 'timeZoneName')?.value || 'GMT'
  const match = /^GMT([+-])(\d{1,2})(?::?(\d{2}))?$/.exec(rawOffset)
  if (!match) return 0
  const minutes = (Number(match[2]) * 60) + Number(match[3] || 0)
  return match[1] === '-' ? -minutes : minutes
}

function clockTimeDate(value, referenceDate) {
  const match = /^(\d{1,2}):(\d{2})/.exec(String(value || ''))
  if (!match) return null
  const hours = Number(match[1])
  const minutes = Number(match[2])
  if (hours > 23 || minutes > 59) return null
  const parts = timeZoneDateParts(referenceDate || new Date(), scheduleTimeZone)
  const localDate = Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day), hours, minutes)
  return new Date(localDate - (timeZoneOffsetMinutes(referenceDate || new Date(), scheduleTimeZone) * 60 * 1000))
}

function formatterTimeZone(timeZone) {
  return fixedOffsetMinutes(timeZone) === null ? timeZone : 'UTC'
}

function offsetLabel(timeZone) {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone,
      timeZoneName: 'shortOffset',
      hour: '2-digit'
    }).formatToParts(new Date())
    const rawOffset = parts.find((part) => part.type === 'timeZoneName')?.value || 'GMT+0'
    const normalized = rawOffset.replace(/^GMT/, 'UTC')
    if (normalized === 'UTC' || normalized === 'UTC+0') return 'UTC+00'
    return normalized.replace(/UTC([+-])(\d{1,2})(?::(\d\d))?$/, (_, sign, hour, minutes = '') => `UTC${sign}${hour.padStart(2, '0')}${minutes ? `:${minutes}` : ''}`)
  } catch {
    return ''
  }
}

const beforeKyivAndMoscow = fixedTimeZoneOptions.filter((item) => fixedOffsetMinutes(item.value) < 180)
const afterKyivAndMoscow = fixedTimeZoneOptions.filter((item) => fixedOffsetMinutes(item.value) > 180)

// Keep the list in chronological offset order, with the two +03 choices next
// to each other instead of hiding them at the bottom of the select.
export const timeZoneOptions = [
  ...beforeKyivAndMoscow,
  ...cityTimeZoneOptions,
  ...afterKyivAndMoscow
]

export function isSupportedTimeZone(value) {
  return supportedTimeZoneValues.has(value)
}

export function localeCode() {
  return state.locale === 'ru' ? 'ru-RU' : 'en-US'
}

export function activeTimeZone() {
  return state.timeZone || 'Europe/Moscow'
}

// Building an Intl.DateTimeFormat is far slower than using one, and long lists
// format hundreds of dates per render: keep one formatter per option set.
const formatterCache = new Map()

function cachedFormatter(locale, options) {
  const key = `${locale}|${JSON.stringify(options)}`
  let formatter = formatterCache.get(key)
  if (!formatter) {
    formatter = new Intl.DateTimeFormat(locale, options)
    if (formatterCache.size > 200) formatterCache.clear()
    formatterCache.set(key, formatter)
  }
  return formatter
}

export function formatInTimeZone(value, options = {}) {
  if (!value && value !== 0) return ''
  const timeZone = activeTimeZone()
  const date = dateForTimeZone(value, timeZone)
  if (Number.isNaN(date.getTime())) return ''
  return cachedFormatter(localeCode(), {
    hourCycle: 'h23',
    ...options,
    timeZone: formatterTimeZone(timeZone)
  }).format(date)
}

export function formatDateTime(value, options = {}) {
  if (options.dateStyle || options.timeStyle) {
    return formatInTimeZone(value, {
      dateStyle: 'medium',
      timeStyle: 'short',
      ...options
    })
  }
  return formatInTimeZone(value, {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    ...options
  })
}

export function formatShortDate(value, options = {}) {
  return formatInTimeZone(value, {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    ...options
  })
}

export function formatDayPart(value) {
  return formatInTimeZone(value, { day: '2-digit' })
}

export function formatMonthPart(value) {
  return formatInTimeZone(value, { month: 'short' })
}

export function formatTimeOnly(value) {
  return formatInTimeZone(value, {
    hour: '2-digit',
    minute: '2-digit'
  })
}

export function formatTimeRangeInTimeZone(start, end, referenceDate) {
  if (!start || !end) return '—'
  const formatClock = (value) => {
    const date = clockTimeDate(value, referenceDate)
    return date ? formatTimeOnly(date) : ''
  }
  const startLabel = formatClock(start)
  const endLabel = formatClock(end)
  return startLabel && endLabel ? `${startLabel} - ${endLabel}` : '—'
}

export function dateKeyInTimeZone(value) {
  const timeZone = activeTimeZone()
  const date = dateForTimeZone(value, timeZone)
  if (Number.isNaN(date.getTime())) return ''
  const parts = cachedFormatter('en-CA', {
    timeZone: formatterTimeZone(timeZone),
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).formatToParts(date)
  const data = Object.fromEntries(parts.filter((part) => part.type !== 'literal').map((part) => [part.type, part.value]))
  return `${data.year}-${data.month}-${data.day}`
}

/** Short name of the active time zone, e.g. "GMT+3" or "МСК". */
export function timeZoneShortName(value = Date.now()) {
  const timeZone = activeTimeZone()
  // "UTC+05" and the other fixed offsets are not IANA names: Intl throws a
  // RangeError for them, which used to break the home page and race pages.
  if (fixedOffsetMinutes(timeZone) !== null) return timeZone
  try {
    const part = new Intl.DateTimeFormat(localeCode(), { timeZone, timeZoneName: 'short' })
      .formatToParts(parseInstant(value) || new Date())
      .find((item) => item.type === 'timeZoneName')
    return part?.value || ''
  } catch {
    return ''
  }
}

/** Label of the zone that form inputs are read in, e.g. "MSK UTC+03" or "UTC+05". */
export function timeZoneLabel(timeZone = activeTimeZone()) {
  return timeZoneOptions.find((item) => item.value === timeZone)?.label || timeZone
}

// ---------------------------------------------------------------------------
// Form input <-> instant.
//
// <input type="datetime-local"> holds a wall-clock time with no zone. Pages
// show every date in the pilot's chosen zone, so forms must read and write the
// wall clock in that same zone too, not in the browser's zone: an admin in
// Los Angeles with MSK chosen sees and types Moscow time.
// ---------------------------------------------------------------------------

const WALL_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/
const NAIVE_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/
const MINUTE = 60 * 1000

/**
 * Parses an API timestamp. Microseconds are cut to milliseconds, and a value
 * without an offset (legacy rows) is read as UTC, like the backend does.
 * @returns {Date | null}
 */
export function parseInstant(value) {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value
  if (typeof value === 'number') return Number.isFinite(value) ? new Date(value) : null
  if (!value) return null
  let text = String(value).trim().replace(/(\.\d{3})\d+/, '$1')
  if (NAIVE_RE.test(text)) text += 'Z'
  const date = new Date(text)
  return Number.isNaN(date.getTime()) ? null : date
}

const partsFormatters = new Map()

function wallParts(epoch, timeZone) {
  const offset = fixedOffsetMinutes(timeZone)
  if (offset !== null) {
    const date = new Date(epoch + (offset * MINUTE))
    return [date.getUTCFullYear(), date.getUTCMonth() + 1, date.getUTCDate(), date.getUTCHours(), date.getUTCMinutes()]
  }
  let formatter = partsFormatters.get(timeZone)
  if (!formatter) {
    formatter = new Intl.DateTimeFormat('en-US', {
      timeZone,
      hourCycle: 'h23',
      year: 'numeric',
      month: 'numeric',
      day: 'numeric',
      hour: 'numeric',
      minute: 'numeric'
    })
    partsFormatters.set(timeZone, formatter)
  }
  const parts = Object.fromEntries(formatter.formatToParts(new Date(epoch)).map((part) => [part.type, part.value]))
  return [Number(parts.year), Number(parts.month), Number(parts.day), Number(parts.hour) % 24, Number(parts.minute)]
}

function wallString([year, month, day, hour, minute]) {
  const pad = (number) => String(number).padStart(2, '0')
  return `${String(year).padStart(4, '0')}-${pad(month)}-${pad(day)}T${pad(hour)}:${pad(minute)}`
}

/** Instant → "YYYY-MM-DDTHH:mm" for a datetime-local input, in `timeZone`. */
export function toDateTimeInput(value, timeZone = activeTimeZone()) {
  const date = parseInstant(value)
  return date ? wallString(wallParts(date.getTime(), timeZone)) : ''
}

/** Every instant (ISO, oldest first) that reads as `wall` in `timeZone`. */
function wallCandidates(wall, timeZone) {
  const match = WALL_RE.exec(wall || '')
  if (!match) return []
  const [year, month, day, hour, minute] = match.slice(1).map(Number)
  const asUtc = Date.UTC(year, month - 1, day, hour, minute)
  if (Number.isNaN(asUtc)) return []
  const fixed = fixedOffsetMinutes(timeZone)
  const offsets = fixed !== null
    ? [fixed]
    : [...new Set([-36, -12, 0, 12, 36].map((hours) => timeZoneOffsetMinutes(asUtc + (hours * 60 * MINUTE), timeZone)))]
  const target = wallString([year, month, day, hour, minute])
  const found = new Set()
  for (const offset of offsets) {
    const epoch = asUtc - (offset * MINUTE)
    if (wallString(wallParts(epoch, timeZone)) === target) found.add(epoch)
  }
  return [...found].sort((a, b) => a - b).map((epoch) => new Date(epoch).toISOString())
}

function sameMinute(iso, original) {
  const date = parseInstant(original)
  if (!date) return false
  return Math.floor(date.getTime() / MINUTE) * MINUTE === new Date(iso).getTime()
}

/**
 * What a typed wall time means in `timeZone`: its candidate instants (none in
 * a DST gap, two in the repeated hour) and the one that is chosen, if any.
 * An untouched value keeps the occurrence of `original`.
 */
export function dateTimeInputState(wall, timeZone = activeTimeZone(), { original, choice } = {}) {
  const candidates = wallCandidates(wall, timeZone)
  let chosen = null
  if (candidates.includes(choice)) chosen = choice
  else if (candidates.length === 1) chosen = candidates[0]
  else if (original) chosen = candidates.find((item) => sameMinute(item, original)) || null
  return { candidates, choice: chosen, status: candidates.length === 0 ? 'gap' : candidates.length > 1 ? 'ambiguous' : 'ok' }
}

/**
 * Wall time typed in `timeZone` → ISO instant for the API.
 * An untouched value returns `original` byte for byte (its offset and its
 * seconds survive any number of saves). A wall time that does not exist (DST
 * gap) throws "formTime.gap"; a repeated one needs a valid `choice` or throws
 * "formTime.ambiguous".
 * @returns {string | null}
 */
export function dateTimeToIso(wall, timeZone = activeTimeZone(), { original, choice } = {}) {
  if (!wall) return null
  const candidates = wallCandidates(wall, timeZone)
  if (!candidates.length) throw new Error('formTime.gap')
  if (original && toDateTimeInput(original, timeZone) === wall) {
    const kept = candidates.find((item) => sameMinute(item, original))
    if (kept && (choice === undefined || choice === null || choice === kept || !candidates.includes(choice))) return original
  }
  if (candidates.length === 1) return candidates[0]
  if (candidates.includes(choice)) return choice
  throw new Error('formTime.ambiguous')
}

/** Today's calendar date ("YYYY-MM-DD") in the active zone. */
export function todayKeyInTimeZone(now = Date.now()) {
  return dateKeyInTimeZone(now)
}
