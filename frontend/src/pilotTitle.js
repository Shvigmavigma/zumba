// The title a pilot is shown in: a finish of their own instead of the RER
// rank's. The season's title comes before a single race's.

import { ENDURANCE_EVENT, enduranceTitleRole } from './enduranceWinner.js'
import { seasonTitleEvent, seasonTitleRole } from './seasonChampion.js'

/** The finish lists give the season champion instead of an RER rank's (see seasonChampion.js). */
export const SEASON_FINISH = 'season'
/** The same for the winners of the endurance race (see enduranceWinner.js). */
export const ENDURANCE_FINISH = 'endurance'

/** True for a finish that is a title, not an RER rank. */
export const isTitleFinish = (finish) => finish === SEASON_FINISH || finish === ENDURANCE_FINISH

/**
 * @param {{ pilot_roles?: Array<{ id: number, name: string } | null> } | null | undefined} pilot
 * @returns {{ finish: string, event: string } | null}
 */
export function pilotTitle(pilot) {
  const season = seasonTitleRole(pilot)
  if (season) return { finish: SEASON_FINISH, event: seasonTitleEvent(season) }
  return enduranceTitleRole(pilot) ? { finish: ENDURANCE_FINISH, event: ENDURANCE_EVENT } : null
}
