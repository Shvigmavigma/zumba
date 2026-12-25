// Classes of a multiclass race or championship, [{ name, cars }]: the pilot picks
// a class first, then one of its cars. An entry stores the car only.

/** The class a car belongs to, '' when there is none. */
export function classOfCar(classes, car) {
  return classes.find((item) => item.cars.includes(car))?.name || ''
}

/** The car a form starts with. Between several classes nothing is chosen for the pilot. */
export function defaultCar(cars, classes) {
  return classes?.length > 1 ? '' : cars?.[0] || ''
}

/** The classes of a race: a multiclass race keeps only the first one in car_class. */
export function raceClassNames(race) {
  return race?.car_classes?.length ? race.car_classes.map((item) => item.name) : [race?.car_class].filter(Boolean)
}

/** Classes of a results file, [{ class_name }], in the order the race lists them; the others keep theirs at the end. */
export function inRaceOrder(race, classes) {
  const names = raceClassNames(race)
  const place = (item) => (names.includes(item.class_name) ? names.indexOf(item.class_name) : names.length)
  return [...classes].sort((left, right) => place(left) - place(right))
}

export function raceClassLabel(race) {
  return raceClassNames(race).join(' / ')
}

/** A car of an entry, with its class first in a multiclass race. */
export function carWithClass(classes, car) {
  return [classOfCar(classes || [], car), car].filter(Boolean).join(' · ')
}

/** The messages key of an error about the classes of a race or null for any other code. */
export function multiclassErrorKey(code) {
  return /^multiclass_[a-z_]+$/.test(code || '') ? `carField.errors.${code}` : null
}
