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
