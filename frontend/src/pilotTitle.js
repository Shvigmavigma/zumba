// The title a pilot is shown in: a finish of their own instead of the RER
// rank's. Until the pilot chooses, the season's title comes before a single race's.
// A title belongs to the simulator it was won in: a licence, a race or a list
// of one simulator shows only that simulator's titles. Where all of them come
// together (the banner, the overall standings) the pilot's choice decides.

import { ENDURANCE_EVENT, ENDURANCE_GAME, isEnduranceTitle } from './enduranceWinner.js'
import { roleList } from './pilotRoles.js'
import { OVERALL_RATING_GAME } from './pilotDisplay.js'
import { SEASON_GAME, isSeasonTitle, seasonTitleEvent } from './seasonChampion.js'

/** The finish lists give the season champion instead of an RER rank's (see seasonChampion.js). */
export const SEASON_FINISH = 'season'
/** The same for the winners of the endurance race (see enduranceWinner.js). */
export const ENDURANCE_FINISH = 'endurance'

/** True for a finish that is a title, not an RER rank. */
export const isTitleFinish = (finish) => finish === SEASON_FINISH || finish === ENDURANCE_FINISH

/**
 * Every title a pilot's roles give, the one shown by default first.
 * @param {{ pilot_roles?: Array<{ id: number, name: string } | null> } | null | undefined} pilot
 * @returns {Array<{ finish: string, event: string, game: string, role: { id: number, name: string, on_card?: boolean | null } }>}
 */
export function pilotTitles(pilot) {
  const roles = roleList(pilot?.pilot_roles)
  return [
    ...roles.filter(isSeasonTitle).map((role) => ({ finish: SEASON_FINISH, event: seasonTitleEvent(role), game: role.game || SEASON_GAME, role })),
    ...roles.filter(isEnduranceTitle).map((role) => ({ finish: ENDURANCE_FINISH, event: ENDURANCE_EVENT, game: role.game || ENDURANCE_GAME, role }))
  ]
}

/**
 * The simulator a role's title belongs to, or null for a role that is no title.
 * @param {{ name?: string, game?: string | null } | null | undefined} role
 * @returns {string | null}
 */
export function titleGame(role) {
  return pilotTitles({ pilot_roles: [role] })[0]?.game || null
}

/**
 * The title a pilot is shown in, or null for their RER rank. The pilot's own
 * choice (CardLookPicker) comes with the roles as `on_card`: true on the chosen
 * one, false on all of them when they chose the rank, which then holds in every simulator.
 * @param {{ pilot_roles?: Array<{ id: number, name: string } | null> } | null | undefined} pilot
 * @param {string | null} [game]  the simulator of the place; none or OVERALL_RATING_GAME where they come together
 * @returns {{ finish: string, event: string } | null}
 */
export function pilotTitle(pilot, game = null) {
  const inOneGame = Boolean(game) && game !== OVERALL_RATING_GAME
  const titles = pilotTitles(pilot).filter((title) => !inOneGame || title.game === game)
  const title = titles.find(({ role }) => role.on_card === true) || (titles.some(({ role }) => role.on_card === false) ? null : titles[0])
  return title ? { finish: title.finish, event: title.event } : null
}

/** The pilot's current RER rank instead of a title. Never an earlier rank: it is always counted from the rating. */
export const RANK_LOOK = 'rank'

/** The stored value (users.card_look) for a title's role. */
export const roleLook = (role) => `role:${role.id}`

/**
 * The looks a pilot can choose between; none without a title, when only the rank is left.
 * @param {object | null | undefined} pilot
 * @returns {Array<{ look: string, finish: string | null, event: string, game: string | null }>}
 */
export function cardLooks(pilot) {
  const titles = pilotTitles(pilot)
  if (!titles.length) return []
  return [
    ...titles.map(({ finish, event, game, role }) => ({ look: roleLook(role), finish, event, game })),
    { look: RANK_LOOK, finish: null, event: '', game: null }
  ]
}

/**
 * The stored choice as it takes effect: a look that is gone (the role was taken away) is no choice.
 * @param {object | null | undefined} pilot
 * @param {string | null | undefined} look
 * @returns {string | null}
 */
export function validCardLook(pilot, look) {
  return cardLooks(pilot).some((item) => item.look === look) ? look : null
}

/**
 * The pilot as others will see them with this choice, for previews before saving.
 * @template {object} P
 * @param {P} pilot
 * @param {string | null} look
 * @returns {P}
 */
export function withCardLook(pilot, look) {
  const mark = (role) => (look === RANK_LOOK ? false : look === roleLook(role) ? true : null)
  return { ...pilot, pilot_roles: roleList(pilot?.pilot_roles).map((role) => ({ ...role, on_card: mark(role) })) }
}
