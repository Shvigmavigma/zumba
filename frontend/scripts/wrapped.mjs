import medalCopy from '../src/i18n/pages/medals.js'

// The public pilot analytics endpoint stops at 50 results. Read the race protocols instead.
// Track labels are the calendar names (the raw sim names and track IDs can disagree).
// Approximate layout lengths in metres, see docs/wrapped.md.
const metres = new Map(Object.entries({
  Macau: 6120, 'Long Beach': 3167, Imola: 4909, 'Road Atlanta': 4088,
  'Hockenheimring 2001': 6823, 'Circuit Of The Americas': 5513,
  'Sebring International Raceway': 6019, 'Spa-Francorchamps': 7004,
  'Autódromo Interlagos': 4309, 'Bahrain International Circuit': 5412,
  Silverstone: 5891, 'Sachsenring 2022': 3645, Barcelona: 4655,
  'Red Bull Ring': 4318, Nurburgring: 5137, 'Watkins Glen International': 5470,
  'Daytona International Speedway': 4023
}))

const moscow = date => new Date(Date.parse(date) + 3 * 3600000)

/** A crew holds one place, so each driver takes it with their own laps and rating. */
function perDriver(row) {
  if (!row?.drivers) return [row]
  return row.drivers.map(({ user_id, laps, best_lap_ms, rating_old, rating_new, exclude_from_rer }) =>
    ({ ...row, user_id, lap_count: laps, best_lap_ms, rating_old, rating_new, exclude_from_rer }))
}

function favorite(values) {
  const counts = new Map()
  for (const name of values.filter(Boolean)) counts.set(name, (counts.get(name) || 0) + 1)
  // Stable sort preserves the earliest appearance in a tie.
  const [name, count] = [...counts].sort((a, b) => b[1] - a[1])[0] || []
  return name ? { name, count } : null
}

// First matching title wins. Store the evidence together with the award.
// Every title is for something done on the track: the league sets the schedule, not the pilot.
function award({ pilot, starts, finishes, wins, podiums, ratings }) {
  const poles = starts.filter(s => s.grid === 1).length
  const comeback = Math.max(0, ...starts.map(s => s.grid && s.position ? s.grid - s.position : 0))
  const fastest = finishes.filter(s => s.lap > 0 && s.fieldResults.every(o => !(o.lap > 0) || s.lap <= o.lap)).length
  // Crew times are often entered by hand.
  const duels = finishes.filter(s => s.crew === null && s.fieldResults.some(o => o.pilot.id !== pilot.id && o.laps === s.laps &&
    Math.abs(o.position - s.position) === 1 && Math.abs(o.time - s.time) < 1000)).length
  const rise = ratings.length >= 2 ? ratings.at(-1) - ratings[0] : 0
  const places = finishes.map(s => s.position)
  const spread = Math.max(...places) - Math.min(...places)
  const cars = new Set(starts.map(s => s.car).filter(Boolean)).size
  if (starts.length < 3) return { key: 'spark', value: starts.length }
  if (poles >= 2) return { key: 'pole', value: poles }
  if (wins >= 2) return { key: 'winner', value: wins }
  if (fastest >= 2) return { key: 'fastlap', value: fastest }
  if (podiums >= 3) return { key: 'podium', value: podiums }
  if (comeback >= 10) return { key: 'comeback', value: comeback }
  if (duels >= 2) return { key: 'duel', value: duels }
  if (starts.length >= 10) return { key: 'endurance', value: starts.length }
  if (rise >= 1000) return { key: 'rise', value: rise }
  if (places.length >= 4 && spread <= 6) return { key: 'steady', value: spread }
  if (cars >= 4) return { key: 'cars', value: cars }
  return { key: 'racer', value: starts.length }
}

function summarize(pilot, starts, year, honours) {
  const finishes = starts.filter(s => s.position)
  const wins = finishes.filter(s => s.position === 1).length
  const podiums = finishes.filter(s => s.position <= 3).length
  const short = starts.length < 3
  const best = finishes.sort((a, b) => a.position - b.position || b.field - a.field)[0]
  const laps = starts.reduce((total, s) => total + s.laps, 0)
  const km = starts.every(s => metres.has(s.track))
    ? Math.round(starts.reduce((total, s) => total + s.laps * metres.get(s.track), 0) / 1000)
    : null
  const rated = starts.filter(s => Number.isFinite(s.rating))
  const game = favorite(rated.map(s => s.game))?.name
  const points = rated.filter(s => s.game === game)
  const ratings = points.map(s => Math.round(s.rating))
  if (Number.isFinite(points[0]?.before)) ratings.unshift(Math.round(points[0].before))
  const title = award({ pilot, starts, finishes, wins, podiums, ratings })

  const opponents = new Map()
  for (const start of finishes) {
    for (const other of start.fieldResults) {
      if (other.pilot.id === pilot.id || (start.crew !== null && other.crew === start.crew)) continue
      const record = opponents.get(other.pilot.id) || { pilot: other.pilot, meetings: 0, ahead: 0, spread: 0 }
      record.meetings++
      record.ahead += Number(start.position < other.position)
      record.spread += Math.abs(start.position - other.position)
      opponents.set(other.pilot.id, record)
    }
  }
  // The closest finisher, not the most frequent one. But a few close finishes do not
  // outweigh somebody met twice as often.
  const most = Math.max(0, ...[...opponents.values()].map(r => r.meetings))
  const enough = Math.max(2, Math.min(3, most), most / 2)
  const gap = r => r.spread / r.meetings
  const uneven = r => Math.abs(2 * r.ahead - r.meetings) / r.meetings
  const [closest, ...others] = [...opponents.values()].filter(r => r.meetings >= enough)
    .sort((a, b) => gap(a) - gap(b) || uneven(a) - uneven(b) || b.meetings - a.meetings || a.pilot.id - b.pilot.id)
  // A fight needs a score: the loser of the pair has won at least a third of the races.
  // Beyond three more places apart it is not a fight either, so the closest one stays.
  const fair = r => Math.min(r.ahead, r.meetings - r.ahead) * 3 >= r.meetings
  const rival = closest && !fair(closest) && others.find(r => fair(r) && gap(r) - gap(closest) <= 3) || closest
  return {
    year, pilot, short, races: starts.length, wins, podiums, laps, km, title, honours,
    track: favorite(starts.map(s => s.track)),
    car: favorite(starts.map(s => s.car)),
    best: best ? { race: best.race, position: best.position, grid: best.grid } : null,
    rival: short ? null : rival || null,
    trend: !short && ratings.length >= 2 ? { game, ratings } : null
  }
}

export function wrapped({ year, users, races, carIds = {}, exclude = [] }) {
  // Whitelist only public display fields. In particular, login can be an email.
  const pilots = new Map(users.filter(u => u.status === 'active' && !exclude.includes(u.id)).map(u => {
    const name = [u.first_name, u.last_name].map(part => part?.trim())
      .filter(part => part && !part.includes('@')).join(' ')
    return [u.id, { id: u.id, name: name || 'BMRL #' + u.pilot_number, number: u.pilot_number }]
  }))
  // Medals are given for championship titles and special races, some of them without a protocol on the site.
  const honours = new Map(users.map(u => [u.id, (u.medals || [])
    .filter(m => m.medal in medalCopy.ru.medals.names && moscow(m.awarded_at).getUTCFullYear() === year)
    .sort((a, b) => Date.parse(a.awarded_at) - Date.parse(b.awarded_at)).map(m => m.medal)]))
  const excludedRer = new Set(users.filter(u => u.exclude_from_rer).map(u => u.id))
  const models = new Map(Object.entries(carIds).map(([name, id]) => [String(id), name]))
  const history = new Map()
  const tracks = []
  const close = []
  let largest = null
  const seen = new Set()
  for (const event of [...races].sort((a, b) => Date.parse(a.datetime_start) - Date.parse(b.datetime_start) || a.id - b.id)) {
    if (event.status !== 'finished' || seen.has(event.id)) continue
    seen.add(event.id)
    const local = moscow(event.datetime_start)
    if (local.getUTCFullYear() !== year) continue
    const rows = (Array.isArray(event.results) ? event.results : event.results?.rows || []).flatMap(perDriver)
    const race = { name: event.name, track: event.track.trim(), date: local.toISOString().slice(0, 10) }
    const starters = new Map()
    for (const row of rows) {
      const pilot = pilots.get(Number(row?.user_id))
      if (!pilot || row.status === 'missing' || !(row.lap_count > 0) || starters.has(pilot.id)) continue
      const time = row.adjusted_finish_ms ?? row.finish_ms
      const position = row.position ?? row.raw_position
      const classified = time > 0 && position > 0 && !row.disqualified && !row.steward_dq && !['dnf', 'dsq'].includes(row.status?.toLowerCase())
      const model = String(row.car_model ?? '').trim()
      starters.set(pilot.id, {
        pilot, race, crew: row.crew_id ?? null, track: race.track, game: event.game,
        laps: row.lap_count, lap: row.best_lap_ms, time, position: classified ? position : null,
        grid: row.qualification_position > 0 ? row.qualification_position : null,
        car: /^\d+$/.test(model) ? models.get(model) : model,
        rating: excludedRer.has(pilot.id) || row.exclude_from_rer ? null : row.rating_new,
        before: row.rating_old
      })
    }
    if (!starters.size) continue
    tracks.push(race.track)
    if (!largest || starters.size > largest.count) largest = { race, count: starters.size }
    const finishers = [...starters.values()].filter(s => s.position).sort((a, b) => a.position - b.position)
    for (const start of starters.values()) {
      if (!history.has(start.pilot)) history.set(start.pilot, [])
      history.get(start.pilot).push({ ...start, field: starters.size, fieldResults: finishers })
    }
    for (let i = 1; i < finishers.length; i++) {
      const a = finishers[i - 1], b = finishers[i]
      const gap = b.time - a.time
      if (a.crew === null && a.laps === b.laps && b.position === a.position + 1 && gap >= 0) {
        close.push({ race, first: a.pilot, second: b.pilot, gap })
      }
    }
  }
  const stories = [...history].map(([pilot, starts]) => summarize(pilot, starts, year, honours.get(pilot.id)))
  const leaderboard = stories.map(({ pilot, wins, podiums, races }) => ({ ...pilot, wins, podiums, races }))
    .sort((a, b) => b.wins - a.wins || b.podiums - a.podiums || b.races - a.races || a.id - b.id)
  return { stories, league: {
    year, pilots: leaderboard, races: tracks.length, largest, track: favorite(tracks),
    laps: stories.reduce((total, s) => total + s.laps, 0),
    close: close.sort((a, b) => a.gap - b.gap).slice(0, 3)
  } }
}
