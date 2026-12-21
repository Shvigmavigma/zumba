// The endurance title. The crew that won the four hours of Spa in December
// 2026 gets a pilot role from the administrators ("Победитель SPA 4H 2026");
// whoever holds it wears the race's night finish in the profile, on the
// licences and in every list, the same way the season champion wears the gold
// (see seasonChampion.js, whose title comes first when a pilot has both).

import { roleList } from './pilotRoles.js'
import { hasWinnerWord } from './seasonChampion.js'

export const ENDURANCE_EVENT = 'SPA 4H 2026'
/** The simulator the race was driven in, unless the role names another (`game`, set by an administrator). */
export const ENDURANCE_GAME = 'AC'

// Typed by hand in the admin panel, so a Cyrillic "Спа", "4Н" or "4 часа" counts too.
const TRACK = /(?<![\p{L}\p{N}])(?:spa|спа)(?![\p{L}\p{N}])/iu
const HOURS = /(?<![\p{L}\p{N}])4\s*(?:h|hours|н|ч|часа)(?![\p{L}\p{N}])/iu
const YEAR = /(?<!\p{N})20\d\d(?!\p{N})/u

/** @param {{ name?: string } | null | undefined} role */
export function isEnduranceTitle(role) {
  const name = String(role?.name || '')
  if (!TRACK.test(name) || !HOURS.test(name) || !hasWinnerWord(name)) return false
  // Another year's race is another title; without a year it is this one.
  const year = name.match(YEAR)
  return !year || ENDURANCE_EVENT.endsWith(year[0])
}

/**
 * The role that makes this pilot a winner of the endurance race, or null.
 * @param {{ pilot_roles?: Array<{ id: number, name: string } | null> } | null | undefined} pilot
 * @returns {{ id: number, name: string } | null}
 */
export function enduranceTitleRole(pilot) {
  return roleList(pilot?.pilot_roles).find(isEnduranceTitle) || null
}
