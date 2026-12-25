import assert from 'node:assert/strict'
import test from 'node:test'
import { carWithClass, classOfCar, defaultCar, inRaceOrder, multiclassErrorKey, raceClassLabel } from '../src/carClasses.js'

const classes = [{ name: 'GTP', cars: ['Cadillac', 'BMW'] }, { name: 'LMP2', cars: ['Dallara'] }]

test('a car tells its class', () => {
  assert.equal(classOfCar(classes, 'Dallara'), 'LMP2')
  assert.equal(classOfCar(classes, 'Ferrari'), '')
  assert.equal(classOfCar([], 'BMW'), '')
})

test('classes of the results follow the order of the race, unknown ones go last', () => {
  const race = { car_classes: [{ name: 'GT3' }, { name: 'GT4' }, { name: 'GT2' }] }
  const names = (list) => inRaceOrder(race, list.map((class_name) => ({ class_name }))).map((item) => item.class_name)
  assert.deepEqual(names(['Old', 'GT2', 'GT4', 'GT3']), ['GT3', 'GT4', 'GT2', 'Old'])
  assert.deepEqual(names([]), [])
})

test('only a race with one class starts with a car chosen', () => {
  assert.equal(defaultCar(['Cadillac', 'BMW', 'Dallara'], classes), '')
  assert.equal(defaultCar(['Cadillac', 'BMW'], []), 'Cadillac')
  assert.equal(defaultCar(['Cadillac'], undefined), 'Cadillac')
  assert.equal(defaultCar(undefined, undefined), '')
})

test('a multiclass race names all its classes and an entry its own', () => {
  assert.equal(raceClassLabel({ car_class: 'GTP', car_classes: classes }), 'GTP / LMP2')
  assert.equal(raceClassLabel({ car_class: 'GT3', car_classes: [] }), 'GT3')
  assert.equal(raceClassLabel({ car_class: 'GT3' }), 'GT3')
  assert.equal(carWithClass(classes, 'BMW'), 'GTP · BMW')
  assert.equal(carWithClass([], 'BMW'), 'BMW')
})

test('only the class errors have a class message', () => {
  assert.equal(multiclassErrorKey('multiclass_ac_only'), 'carField.errors.multiclass_ac_only')
  assert.equal(multiclassErrorKey('iracing_id_taken'), null)
  assert.equal(multiclassErrorKey(undefined), null)
})
