// The race catalogue while an admin edits it: rows with keys of their own, so a
// track can be renamed or moved and still be the same track, and back to what
// the server stores. No Vue here; tests/raceAssetsDraft.test.mjs covers it.

export const RACE_ASSET_GAMES = ['ACC', 'AC', 'iRacing', 'LMU']
export const MAX_CAR_MODEL_ID = 100

let lastKey = 0
const nextKey = () => ++lastKey
const clean = (value) => String(value ?? '').trim()
const fold = (value) => clean(value).toLowerCase()

export function formatLap(value) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return ''
  const total = Math.max(0, Math.round(Number(value)))
  const seconds = String(Math.floor((total % 60000) / 1000)).padStart(2, '0')
  return `${Math.floor(total / 60000)}:${seconds}.${String(total % 1000).padStart(3, '0')}`
}

/** @returns {number | null | undefined} milliseconds, null for an empty field, undefined for one that is not a time */
export function parseLap(value) {
  const raw = clean(value)
  if (!raw) return null
  const parts = raw.split(':').map((part) => (part.trim() ? Number(part.replace(',', '.')) : NaN))
  if (parts.length > 3 || parts.some((part) => !Number.isFinite(part) || part < 0)) return undefined
  const ms = Math.round(parts.reduce((total, part) => total * 60 + part, 0) * 1000)
  return ms > 0 ? ms : undefined
}

/** The names in a pasted list, one per line. */
export function splitNames(text) {
  return String(text || '').split(/\r?\n/).map(clean).filter(Boolean)
}

export function newTrack(name = '') {
  return { key: nextKey(), id: '', savedName: '', name, lap: '', image: '' }
}

export function newCar(name = '') {
  return { key: nextKey(), savedName: '', name }
}

export function newClass() {
  return { key: nextKey(), saved: false, name: '', cars: [] }
}

export function newModel() {
  return { key: nextKey(), saved: false, id: '', name: '' }
}

function gameDraft(config = {}) {
  return {
    tracks: (config.tracks || []).map((name) => ({
      key: nextKey(),
      id: config.track_ids?.[name] || '',
      savedName: name,
      name,
      lap: formatLap(config.expected_average_lap_ms?.[name]),
      image: config.track_images?.[name] || ''
    })),
    classes: (config.classes || []).map((item) => ({
      key: nextKey(),
      saved: true,
      name: item.name,
      cars: (item.cars || []).map((name) => ({ key: nextKey(), savedName: name, name }))
    }))
  }
}

export function draftFromConfig(config = {}) {
  const games = config.games || {}
  return {
    games: Object.fromEntries(RACE_ASSET_GAMES.map((game) => [game, gameDraft(games[game] || (game === 'ACC' ? config : {}))])),
    models: Object.entries(config.car_model_ids || {})
      .map(([name, id]) => ({ key: nextKey(), saved: true, id: Number(id), name }))
      .sort((a, b) => a.id - b.id || a.name.localeCompare(b.name))
  }
}

// A row that was added and never filled in is not worth an error.
const isUntouched = {
  track: (row) => !row.savedName && !clean(row.name) && !clean(row.lap),
  car: (row) => !row.savedName && !clean(row.name),
  class: (row) => !row.saved && !clean(row.name) && row.cars.every(isUntouchedCar),
  model: (row) => !row.saved && !clean(row.name) && clean(row.id) === ''
}
function isUntouchedCar(row) {
  return isUntouched.car(row)
}

function nameProblem(rows, kind) {
  const seen = new Set()
  for (const row of rows) {
    if (isUntouched[kind](row)) continue
    if (!clean(row.name)) return { code: 'nameMissing', key: row.key, field: 'name', name: row.savedName || '' }
    if (seen.has(fold(row.name))) return { code: 'duplicate', key: row.key, field: 'name', name: clean(row.name) }
    seen.add(fold(row.name))
  }
  return null
}

/**
 * The first thing that keeps the catalogue from being saved, and where it is.
 * The server drops repeated and unnamed items without a word, so they stop here.
 * @returns {null | { code: string, game: string, view: string, key: number, field: string, name: string, classKey?: number }}
 */
export function findProblem(draft) {
  for (const game of RACE_ASSET_GAMES) {
    const { tracks, classes } = draft.games[game]
    const track = nameProblem(tracks, 'track')
    if (track) return { ...track, game, view: 'tracks' }
    const lap = tracks.find((row) => parseLap(row.lap) === undefined)
    if (lap) return { code: 'lapInvalid', key: lap.key, field: 'lap', name: clean(lap.name), game, view: 'tracks' }
    const group = nameProblem(classes, 'class')
    if (group) return { ...group, classKey: group.key, field: 'class', game, view: 'cars' }
    for (const item of classes) {
      if (isUntouched.class(item)) continue
      const car = nameProblem(item.cars, 'car')
      if (car) return { ...car, classKey: item.key, game, view: 'cars' }
      if (item.cars.every(isUntouched.car)) return { code: 'classEmpty', key: item.key, classKey: item.key, field: 'class', name: clean(item.name), game, view: 'cars' }
    }
  }
  const model = nameProblem(draft.models, 'model')
  if (model) return { ...model, game: 'ACC', view: 'models' }
  const id = draft.models.find((row) => !isUntouched.model(row) && !isModelId(row.id))
  if (id) return { code: 'modelIdInvalid', key: id.key, field: 'id', name: clean(id.name), game: 'ACC', view: 'models' }
  return null
}

function isModelId(value) {
  const id = clean(value) === '' ? NaN : Number(value)
  return Number.isInteger(id) && id >= 0 && id <= MAX_CAR_MODEL_ID
}

/**
 * What the server is sent. Pictures are left out: they are saved on their own,
 * and the server keeps the ones it has.
 */
export function payloadFromDraft(draft) {
  const games = Object.fromEntries(RACE_ASSET_GAMES.map((game) => {
    const tracks = draft.games[game].tracks.filter((row) => clean(row.name))
    return [game, {
      tracks: tracks.map((row) => clean(row.name)),
      track_ids: Object.fromEntries(tracks.filter((row) => row.id).map((row) => [clean(row.name), row.id])),
      expected_average_lap_ms: Object.fromEntries(tracks.map((row) => [clean(row.name), parseLap(row.lap)]).filter(([, lap]) => lap)),
      classes: draft.games[game].classes.filter((item) => clean(item.name)).map((item) => ({
        name: clean(item.name),
        cars: item.cars.map((row) => clean(row.name)).filter(Boolean)
      }))
    }]
  }))
  return {
    ...games.ACC,
    games,
    car_model_ids: Object.fromEntries(draft.models.filter((row) => clean(row.name) && isModelId(row.id)).map((row) => [clean(row.name), Number(row.id)]))
  }
}

/** The draft as text, to tell whether anything in it was changed. */
export function draftSnapshot(draft) {
  return JSON.stringify([
    RACE_ASSET_GAMES.map((game) => [
      draft.games[game].tracks.map((row) => [row.id, row.name, row.lap]),
      draft.games[game].classes.map((item) => [item.name, item.cars.map((row) => row.name)])
    ]),
    draft.models.map((row) => [String(row.id), row.name])
  ])
}

/** A copy of the list with one item in another place. */
export function moveItem(list, from, to) {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return list
  const next = [...list]
  next.splice(to, 0, ...next.splice(from, 1))
  return next
}

/** The Assetto Corsa cars that got another name in the draft. */
export function carRenames(draft) {
  return draft.games.AC.classes.flatMap((item) => item.cars)
    .filter((row) => row.savedName && clean(row.name) && fold(row.name) !== fold(row.savedName))
    .map((row) => ({ from: row.savedName, to: clean(row.name) }))
}

/**
 * The mod folders after cars were renamed in the draft: a folder follows its car.
 * @returns {object | null} the whole new map, or null when nothing changes
 */
export function modsAfterRenames(draft, mods = {}) {
  const cars = draft.games.AC.classes.flatMap((item) => item.cars)
  const names = new Set(cars.map((row) => fold(row.name)))
  const next = { ...mods }
  let changed = false
  for (const { from, to } of carRenames(draft)) {
    const oldKey = Object.keys(mods).find((name) => fold(name) === fold(from))
    if (!oldKey || Object.keys(next).some((name) => fold(name) === fold(to))) continue
    next[to] = mods[oldKey]
    // Another class may still have the car under its old name.
    if (!names.has(fold(from))) delete next[oldKey]
    changed = true
  }
  return changed ? next : null
}

/** A car named like a content folder needs no folder of its own (see backend ac_entrylist.py). */
export function isOwnFolder(name) {
  return Boolean(clean(name)) && !/\s/.test(clean(name)) && clean(name).toUpperCase() !== 'TBD'
}

/** The Assetto Corsa classes with their cars, and the mods of cars that are in none of them. */
export function modGroups(config = {}) {
  const classes = (config.games?.AC?.classes || []).map((item) => ({ name: item.name, cars: [...(item.cars || [])] }))
  const known = new Set(classes.flatMap((item) => item.cars.map(fold)))
  return { classes, others: Object.keys(config.ac_car_mods || {}).filter((name) => !known.has(fold(name))) }
}

export { fold as foldName }
