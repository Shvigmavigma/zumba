// Which stored result rows make the classification the race page shows.
// Pilots staff took out of the rating (exclude_from_rer) drive the race but
// are not classified: their rows are left out and everybody behind moves up.
import { classOfCar } from '../../carClasses.js'
import { validTimeMs } from './raceTime.js'

/**
 * True when the row's pilot is outside the rating: by the row's own flag, or
 * by the flag of the registered pilot. A car without an account never is.
 * @param {{ user_id?: number | string | null, exclude_from_rer?: boolean } | null | undefined} row
 * @param {Array<{ user_id?: number | string, exclude_from_rer?: boolean }>} [participants]
 * @returns {boolean}
 */
export function isRowOutsideRating(row, participants = []) {
  if (row?.exclude_from_rer === true) return true
  const userId = Number(row?.user_id)
  if (!Number.isInteger(userId) || userId <= 0) return false
  return participants.find((item) => Number(item.user_id) === userId)?.exclude_from_rer === true
}

function finiteOrNull(value) {
  return value !== null && value !== undefined && Number.isFinite(Number(value)) ? Number(value) : null
}

/**
 * The classification, as a new list: rows of pilots outside the rating are
 * dropped, places are renumbered and gaps are counted from the new leader.
 * @template {{ position?: number, gap_ms?: number | null }} T
 * @param {T[] | null | undefined} rows  stored rows, best first
 * @param {object[]} [participants]
 * @returns {T[]}
 */
export function classifiedRows(rows, participants = []) {
  const shown = (rows || []).filter((row) => !isRowOutsideRating(row, participants))
  const leaderGap = finiteOrNull(shown[0]?.gap_ms) ?? 0
  return shown.map((row, index) => {
    const gap = finiteOrNull(row.gap_ms)
    return { ...row, position: index + 1, gap_ms: gap === null ? row.gap_ms ?? null : Math.max(0, gap - leaderGap) }
  })
}

/** Results read from an iRacing file: places are per class and lapped cars have a gap in laps (docs/iracing-api.md). */
export function isIracingFile(results) {
  return ['iracing', 'iracing_crew'].includes(results?.format)
}

/**
 * The classification of an iRacing file: as above, but within each class.
 * Pilots who did not take part have no class and no place.
 * @param {object[]} rows  stored rows, class by class
 * @param {object[]} [participants]
 * @returns {object[]}
 */
export function classifiedByClass(rows, participants = []) {
  const groups = new Map()
  for (const row of rows || []) groups.set(row.class_id ?? null, [...(groups.get(row.class_id ?? null) || []), row])
  return [...groups.values()].flatMap((group) => {
    const shown = group.filter((row) => !isRowOutsideRating(row, participants))
    const leader = shown[0]
    const leaderChanged = leader !== group[0]
    return shown.map((row, index) => {
      if (row.status === 'missing') return row
      const place = { ...row, position: index + 1 }
      // Gaps of the file are counted from a leader who is no longer shown.
      if (!leaderChanged || row.laps_down === null || row.laps_down === undefined) return place
      const lapsDown = row.laps_down - (leader.laps_down || 0)
      return { ...place, laps_down: lapsDown, gap_ms: lapsDown > 0 ? null : Math.max(0, row.adjusted_finish_ms - leader.adjusted_finish_ms) }
    })
  })
}

/** The class id of cars that belong to no class of the race: guests, entries whose car left the list. */
export const NO_CLASS = -1

/**
 * The results of a multiclass Assetto Corsa race, split by class. The server keeps
 * one overall order there: the class comes from the car, and places and gaps are
 * counted anew within it. Null for any other race.
 * @param {object | null | undefined} race
 * @param {object[]} [participants]
 * @returns {{ rows: object[], classes: Array<{ class_id: number, class_name: string }> } | null}
 */
export function carClassResults(race, participants = []) {
  const classes = race?.car_classes || []
  if (race?.game !== 'AC' || classes.length < 2) return null
  const stored = Array.isArray(race.results) ? race.results : race.results?.rows || []
  const rows = stored.map((row) => {
    // The server file names a crew's car by its mod folder, so the entry says which car it is.
    const car = race.crew_entries?.find((crew) => crew.id === row.crew_id)?.car_model || row.car_model
    const index = classes.findIndex((item) => item.name === classOfCar(classes, car))
    return { ...row, class_id: index < 0 ? NO_CLASS : index }
  })
  const groups = [...classes.map((item, index) => ({ class_id: index, class_name: item.name })), { class_id: NO_CLASS, class_name: '' }]
  return {
    rows: groups.flatMap((group) => {
      const shown = classifiedRows(rows.filter((row) => row.class_id === group.class_id), participants)
      const time = (row) => finiteOrNull(row.adjusted_finish_ms ?? row.finish_ms)
      const leader = shown[0]
      return shown.map((row) => ({
        ...row,
        gap_ms: time(row) !== null && time(leader) !== null && (row.lap_count || 0) === (leader.lap_count || 0) ? Math.max(0, time(row) - time(leader)) : null
      }))
    }),
    classes: groups.filter((group) => rows.some((row) => row.class_id === group.class_id))
  }
}

/** A car of an AC race with a result: not disqualified and with a race time. Laps may be left out in results entered by hand. */
export function hasFinished(row) {
  return !row?.disqualified && validTimeMs(row?.adjusted_finish_ms ?? row?.finish_ms) !== null
}

/** How a car of an iRacing file ended: 'classified', 'dq', 'noLaps' or 'missing'. */
export function iracingOutcome(row) {
  if (row?.status === 'missing') return 'missing'
  if (row?.disqualified) return 'dq'
  return Number(row?.lap_count) > 0 ? 'classified' : 'noLaps'
}

/**
 * An ACC leaderboard line of a car that actually drove: entries that never
 * left the pits are not part of the session's result.
 * @param {{ timing?: { lapCount?: number } } | null | undefined} line
 * @returns {boolean}
 */
export function accLineHasActivity(line) {
  return Number(line?.timing?.lapCount || 0) > 0
}

/**
 * The rows of a hand-entered qualifying in grid order: by the stored position and,
 * where the results keep lap times only (a simulator without a result file), by the
 * lap time. A pilot without a qualifying lap is not in it.
 * @param {object[]} rows  result rows
 * @returns {object[]}
 */
export function qualificationOrder(rows) {
  const place = (row) => Number(row.qualification_position) || Infinity
  const lap = (row) => Number(row.qualification_best_lap_ms)
  return rows
    .filter((row) => lap(row) > 0)
    .sort((left, right) => (place(left) - place(right)) || (lap(left) - lap(right)))
}

/**
 * The stewards annulled this pilot's laps: their best laps and sector times do not count
 * for the fastest lap, the track records or the sector holders. The result itself stands.
 * @param {object | null | undefined} row  result row
 * @returns {boolean}
 */
export function lapsAnnulled(row) {
  return row?.laps_annulled === true
}

/**
 * The best lap of a race weekend: the fastest of the race and qualifying laps,
 * with the session it was set in. Laps the stewards annulled do not count.
 * @param {object[]} rows  result rows
 * @returns {{ row: object, ms: number, session: 'race' | 'qualification' } | null}
 */
export function bestLapOf(rows) {
  let best = null
  for (const row of rows || []) {
    if (lapsAnnulled(row)) continue
    for (const [session, value] of [['race', row.best_lap_ms], ['qualification', row.qualification_best_lap_ms]]) {
      const ms = validTimeMs(value)
      if (ms !== null && (best === null || ms < best.ms)) best = { row, ms, session }
    }
  }
  return best
}
