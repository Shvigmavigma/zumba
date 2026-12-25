import assert from 'node:assert/strict'
import test from 'node:test'
import { classOfCar, defaultCar } from '../src/carClasses.js'

const classes = [{ name: 'GTP', cars: ['Cadillac', 'BMW'] }, { name: 'LMP2', cars: ['Dallara'] }]

test('a car tells its class', () => {
  assert.equal(classOfCar(classes, 'Dallara'), 'LMP2')
  assert.equal(classOfCar(classes, 'Ferrari'), '')
  assert.equal(classOfCar([], 'BMW'), '')
})

test('only a race with one class starts with a car chosen', () => {
  assert.equal(defaultCar(['Cadillac', 'BMW', 'Dallara'], classes), '')
  assert.equal(defaultCar(['Cadillac', 'BMW'], []), 'Cadillac')
  assert.equal(defaultCar(['Cadillac'], undefined), 'Cadillac')
  assert.equal(defaultCar(undefined, undefined), '')
})
