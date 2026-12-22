import assert from 'node:assert/strict'
import test from 'node:test'
import {
  draftFromConfig, draftSnapshot, findProblem, formatLap, isOwnFolder, modGroups, modsAfterRenames,
  moveItem, newCar, newClass, newModel, newTrack, parseLap, payloadFromDraft, splitNames
} from '../src/raceAssetsDraft.js'

const config = () => ({
  car_model_ids: { 'BMW M4 GT3': 30, 'Audi R8 LMS': 3 },
  ac_car_mods: { 'Audi V8': { folder: 'audi_v8' }, 'Old car': { folder: 'old_car' } },
  games: {
    ACC: {
      tracks: ['Imola', 'Monza', 'Spa'],
      track_ids: { Imola: 'imola-2020', Monza: 'monza', Spa: 'spa' },
      track_images: { Monza: '/monza.jpg' },
      expected_average_lap_ms: { Monza: 108500 },
      classes: [{ name: 'GT3', cars: ['BMW M4 GT3', 'Audi R8 LMS'] }]
    },
    AC: { tracks: [], classes: [{ name: 'DTM', cars: ['Audi V8', 'BMW M3'] }, { name: 'Retro', cars: ['BMW M3'] }] }
  }
})

test('lap times are read and written as m:ss.mmm', () => {
  assert.equal(formatLap(108500), '1:48.500')
  assert.equal(formatLap(undefined), '')
  assert.equal(parseLap('1:48.500'), 108500)
  assert.equal(parseLap('1:48,5'), 108500)
  assert.equal(parseLap(' '), null)
  for (const wrong of ['abc', '1:', '0', '-5', '1:2:3:4']) assert.equal(parseLap(wrong), undefined, wrong)
})

test('an untouched draft saves what it was loaded from', () => {
  const payload = payloadFromDraft(draftFromConfig(config()))
  const { track_images: _, ...acc } = config().games.ACC
  assert.deepEqual(payload.games.ACC, acc)
  assert.deepEqual(payload.tracks, acc.tracks)
  assert.deepEqual(payload.track_ids, acc.track_ids)
  assert.deepEqual(payload.car_model_ids, config().car_model_ids)
  assert.equal('track_images' in payload, false)
  assert.equal('ac_car_mods' in payload, false)
})

test('a renamed or moved track keeps its id, a new one has none', () => {
  const draft = draftFromConfig(config())
  draft.games.ACC.tracks[1].name = 'Monza GP'
  draft.games.ACC.tracks = moveItem([...draft.games.ACC.tracks, newTrack('Suzuka')], 3, 0)
  const { tracks, track_ids, expected_average_lap_ms } = payloadFromDraft(draft).games.ACC
  assert.deepEqual(tracks, ['Suzuka', 'Imola', 'Monza GP', 'Spa'])
  assert.deepEqual(track_ids, { Imola: 'imola-2020', 'Monza GP': 'monza', Spa: 'spa' })
  assert.deepEqual(expected_average_lap_ms, { 'Monza GP': 108500 })
})

test('rows that were added and left empty are not an error and are not saved', () => {
  const draft = draftFromConfig(config())
  draft.games.LMU.tracks.push(newTrack())
  draft.games.ACC.classes[0].cars.push(newCar())
  draft.games.LMU.classes.push(newClass())
  draft.models.push(newModel())
  assert.equal(findProblem(draft), null)
  assert.deepEqual(payloadFromDraft(draft), payloadFromDraft(draftFromConfig(config())))
})

test('what the server would drop in silence is found, with its place', () => {
  const find = (change) => {
    const draft = draftFromConfig(config())
    change(draft.games, draft)
    const { code, game, view, name } = findProblem(draft)
    return [code, game, view, name]
  }
  assert.deepEqual(find((games) => { games.ACC.tracks[0].name = ' ' }), ['nameMissing', 'ACC', 'tracks', 'Imola'])
  assert.deepEqual(find((games) => { games.ACC.tracks[0].name = 'spa' }), ['duplicate', 'ACC', 'tracks', 'Spa'])
  assert.deepEqual(find((games) => { games.ACC.tracks[0].lap = 'fast' }), ['lapInvalid', 'ACC', 'tracks', 'Imola'])
  assert.deepEqual(find((games) => { games.AC.classes[1].name = 'dtm' }), ['duplicate', 'AC', 'cars', 'dtm'])
  assert.deepEqual(find((games) => { games.AC.classes[0].cars[0].name = 'BMW M3' }), ['duplicate', 'AC', 'cars', 'BMW M3'])
  assert.deepEqual(find((games) => { games.AC.classes[1].cars = [] }), ['classEmpty', 'AC', 'cars', 'Retro'])
  assert.deepEqual(find((_, draft) => { draft.models[0].id = 101 }), ['modelIdInvalid', 'ACC', 'models', 'Audi R8 LMS'])
  assert.deepEqual(find((_, draft) => { draft.models[0].id = '' }), ['modelIdInvalid', 'ACC', 'models', 'Audi R8 LMS'])
})

test('a change is noticed, a new picture is not one', () => {
  const draft = draftFromConfig(config())
  const before = draftSnapshot(draft)
  draft.games.ACC.tracks[0].image = '/new.jpg'
  assert.equal(draftSnapshot(draft), before)
  draft.games.ACC.tracks[0].lap = '1:40'
  assert.notEqual(draftSnapshot(draft), before)
})

test('a mod folder follows its renamed car, and stays when another class has the old name', () => {
  const draft = draftFromConfig(config())
  assert.equal(modsAfterRenames(draft, config().ac_car_mods), null)
  draft.games.AC.classes[0].cars[0].name = 'Audi V8 Evo'
  assert.deepEqual(modsAfterRenames(draft, config().ac_car_mods), { 'Audi V8 Evo': { folder: 'audi_v8' }, 'Old car': { folder: 'old_car' } })
  draft.games.AC.classes[1].cars.push(newCar('Audi V8'))
  assert.deepEqual(Object.keys(modsAfterRenames(draft, config().ac_car_mods)).sort(), ['Audi V8', 'Audi V8 Evo', 'Old car'])
})

test('mods are grouped by the catalogue classes, the rest apart', () => {
  const { classes, others } = modGroups(config())
  assert.deepEqual(classes.map((item) => item.name), ['DTM', 'Retro'])
  assert.deepEqual(others, ['Old car'])
  assert.equal(isOwnFolder('RSS_GTM_HONDA'), true)
  assert.equal(isOwnFolder('Audi V8'), false)
  assert.equal(isOwnFolder('TBD'), false)
})

test('a pasted list becomes names', () => {
  assert.deepEqual(splitNames('Spa\r\n\n  Monza \n'), ['Spa', 'Monza'])
})
