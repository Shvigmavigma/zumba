// Mini sectors of the lap a car is on, as on F1 timing screens: each sector
// is cut into short stretches of track (the server sends where they start and
// end as shares of the lap) and each stretch, once the car has driven it, is
// coloured by its time — purple, the best anyone has done there this session;
// green, the driver's own best; yellow, slower than that.
//
// Times come from the live position stream: every update says how far round
// the lap the car is (0..1) and when it was measured, and the moment a car
// crossed a line between two updates is found by interpolating between them.
// The references are the server's (each driver's best lap cut the same way)
// and get better as faster stretches are seen here.

export const MINI = Object.freeze({
  SESSION: 'session',
  PERSONAL: 'personal',
  SLOWER: 'slower',
  PIT: 'pit'
})

// A car that moves back more than this along the lap was put back (to the
// pits, after a reset); one that jumps further forward than this between two
// updates rejoined somewhere else. Either way the lap is no longer timed.
const BACK_JUMP = 0.02
const FORWARD_JUMP = 0.3
// Longer than this, a stretch was not driven at racing pace (stopped, menu).
const LONGEST_MINI_MS = 120000

function blank(size) {
  return Array.from({ length: size }, () => null)
}

function lower(a, b) {
  if (!(a > 0)) return b > 0 ? b : null
  if (!(b > 0)) return a
  return Math.min(a, b)
}

/**
 * @param {number[]} bounds ascending shares of the lap, first 0, last 1
 */
export function createMiniTracker(bounds = []) {
  let edges = []
  let size = 0
  let sessionBest = []
  const personalBest = new Map()
  const cars = new Map()

  function setBounds(next) {
    const valid = Array.isArray(next) && next.length > 2 && next[0] === 0 && next.at(-1) === 1
      && next.every((value, index) => index === 0 || value > next[index - 1])
    edges = valid ? [...next] : []
    size = Math.max(0, edges.length - 1)
    sessionBest = blank(size)
    personalBest.clear()
    cars.clear()
  }

  function carOf(slot) {
    let car = cars.get(slot)
    if (!car) {
      car = { s: null, t: null, cross: blank(size + 1), minis: blank(size), ghost: blank(size), delta: null, rev: 0 }
      cars.set(slot, car)
    }
    return car
  }

  function activeOf(car) {
    if (car?.s === null || car?.s === undefined) return -1
    return edges.findIndex((edge, index) => index < size && car.s >= edge && car.s < edges[index + 1])
  }

  function personal(slot) {
    if (!personalBest.has(slot)) personalBest.set(slot, blank(size))
    return personalBest.get(slot)
  }

  function startOver(car) {
    car.cross = blank(size + 1)
    car.ghost = car.minis.map((mini, index) => mini || car.ghost[index])
    car.minis = blank(size)
    car.delta = null
    car.rev += 1
  }

  function complete(slot, car, index, time, pit) {
    if (!(time > 0) || time > LONGEST_MINI_MS) return
    car.rev += 1
    if (pit) {
      car.minis[index] = { time, state: MINI.PIT }
      return
    }
    const own = personal(slot)
    const pb = own[index]
    const sb = sessionBest[index]
    const state = !(sb > 0) || time <= sb ? MINI.SESSION : !(pb > 0) || time <= pb ? MINI.PERSONAL : MINI.SLOWER
    car.minis[index] = { time, state }
    if (pb > 0) car.delta = (car.delta ?? 0) + (time - pb)
    own[index] = lower(pb, time)
    sessionBest[index] = lower(sb, time)
  }

  function newLap(car, time) {
    car.ghost = car.minis.map((mini, index) => mini || car.ghost[index])
    car.minis = blank(size)
    car.cross = blank(size + 1)
    car.cross[0] = time
    car.delta = 0
    car.rev += 1
  }

  // From (s0, t0) to (s1, t1); s1 is above 1 when the car crossed the line.
  function advance(slot, car, s0, t0, s1, t1, pit) {
    const at = share => t0 + (share - s0) / (s1 - s0) * (t1 - t0)
    for (let lap = 0; lap <= 1; lap += 1) {
      for (let index = 1; index <= size; index += 1) {
        const share = edges[index] + lap
        if (share <= s0 || share > s1) continue
        const time = at(share)
        const start = car.cross[index - 1]
        if (start !== null) complete(slot, car, index - 1, time - start, pit)
        car.cross[index] = time
        if (index === size) newLap(car, time)
      }
    }
  }

  setBounds(bounds)

  return {
    get size() { return size },
    get bounds() { return edges },

    /**
     * Server data on every poll: where the minis are and the best of each.
     * New bounds (another track or session) start everything over.
     * @param {{ bounds?: number[], best?: (number|null)[] }} minis
     * @param {{ slot: number, miniBest?: (number|null)[] | null }[]} drivers
     */
    configure(minis, drivers = []) {
      const next = minis?.bounds || []
      if (next.length !== edges.length || next.some((value, index) => value !== edges[index])) setBounds(next)
      if (!size) return
      ;(minis?.best || []).forEach((value, index) => { sessionBest[index] = lower(sessionBest[index], value) })
      for (const driver of drivers) {
        if (!Array.isArray(driver?.miniBest)) continue
        const own = personal(driver.slot)
        driver.miniBest.forEach((value, index) => { own[index] = lower(own[index], value) })
      }
    },

    /**
     * One position update. Returns true when something on screen changes: a
     * mini sector completed, the lap started over, or the car moved into the
     * next mini.
     */
    update(slot, share, time, { pit = false } = {}) {
      if (!size || !Number.isFinite(share) || !Number.isFinite(time)) return false
      const car = carOf(slot)
      if (car.s === null) {
        Object.assign(car, { s: share, t: time })
        return true
      }
      if (time <= car.t) return false
      const rev = car.rev
      const active = activeOf(car)
      const moved = share - car.s
      if (moved < -0.5) advance(slot, car, car.s, car.t, share + 1, time, pit)
      else if (moved < -BACK_JUMP || moved > FORWARD_JUMP) startOver(car)
      else if (moved > 0) advance(slot, car, car.s, car.t, share, time, pit)
      // A little backwards (a spin) is ignored until the car is past where it was.
      if (moved >= 0 || moved < -BACK_JUMP) Object.assign(car, { s: share, t: time })
      return car.rev !== rev || activeOf(car) !== active
    },

    /**
     * The lap a car is on: each mini's state (null until driven), the one it
     * is in now, the last lap's states to show faintly ahead of it, and the
     * time gained (−) or lost (+) against its own best so far this lap.
     */
    lap(slot) {
      const car = cars.get(slot)
      return {
        minis: car ? car.minis : blank(size),
        ghost: car ? car.ghost : blank(size),
        active: activeOf(car),
        delta: car?.delta ?? null
      }
    },

    forget(slot) {
      cars.delete(slot)
    }
  }
}
