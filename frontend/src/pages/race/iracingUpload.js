// The questions an iRacing file leaves open and the answers staff give, before
// the results are stored (docs/iracing-api.md, section 4).

/** An answer that is not a pilot or a crew: the driver stays without a profile, the car is not a crew of the site. */
export const LEAVE_OUT = 'none'

/** Drivers of the file nobody on the site is known for. */
export function unknownDrivers(preview) {
  return (preview?.rows || []).flatMap((row) => row.drivers
    .filter((driver) => !driver.user)
    .map((driver) => ({ custId: driver.cust_id, name: driver.name, laps: driver.laps, rowId: row.row_id, car: row.car_model, className: row.class_name })))
}

/** Cars of a crew race to tell the crew of: those without one, those staff answered for, and those the file is unsure about. */
export function crewQuestions(preview, answers = {}) {
  if (!preview?.is_crew_event) return []
  const doubtful = new Set((preview.warnings || []).flatMap(({ code, params }) => (code === 'crew_conflict' ? [params.row_id] : code === 'crew_in_two_cars' ? params.row_ids || [] : [])))
  return preview.rows
    .filter((row) => !row.crew || answers[row.row_id] || doubtful.has(row.row_id))
    .map((row) => ({ row, answered: Boolean(answers[row.row_id] || row.crew) }))
}

/** The other iRacing ID of a pilot, confirmed or in review: such a pilot can be linked to the driver for this race only. */
export function otherIracingId(pilot, custId) {
  return pilot?.iracing_id && String(pilot.iracing_id) !== String(custId) ? pilot.iracing_id : null
}

/** The `links` field: what staff chose, without the answers the backend refused. */
export function linksPayload(pilots, crews, refused = {}, candidates = []) {
  return {
    pilots: Object.entries(pilots)
      .filter(([custId, answer]) => answer && answer !== LEAVE_OUT && !refused[custId])
      .map(([custId, userId]) => ({
        cust_id: Number(custId),
        user_id: Number(userId),
        race_only: Boolean(otherIracingId(candidates.find((pilot) => pilot.user_id === Number(userId)), custId))
      })),
    crews: Object.entries(crews)
      .filter(([, answer]) => answer)
      .map(([rowId, crewId]) => ({ row_id: Number(rowId), crew_id: crewId === LEAVE_OUT ? null : Number(crewId) }))
  }
}

/** The driver a refused link is about, or null when the error is about something else. */
export function refusedDriver(error, pilots) {
  const params = error?.params || {}
  if (['iracing_link_conflict', 'iracing_pilot_twice'].includes(error?.code)) return params.cust_id ?? null
  if (error?.code === 'iracing_id_taken') return params.iracing_id ?? null
  if (error?.code === 'iracing_link_not_registered') return Object.keys(pilots).find((custId) => Number(pilots[custId]) === Number(params.user_id)) ?? null
  return null
}

/** What stands in the time column before penalties: the leader's time, a gap in time or in laps. */
export function previewGap(row, rows) {
  if (row.disqualified) return { kind: 'dq' }
  if (!row.lap_count) return { kind: 'noLaps' }
  const leader = rows.find((item) => item.class_id === row.class_id && item.position === 1) || row
  if (leader === row) return { kind: 'time', ms: row.finish_ms }
  const down = leader.lap_count - row.lap_count
  return down > 0 ? { kind: 'laps', laps: down } : { kind: 'gap', ms: Math.max(0, row.finish_ms - leader.finish_ms) }
}
