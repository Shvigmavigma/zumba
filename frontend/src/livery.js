// The livery of an Assetto Corsa entry: the name of the skin folder, as the
// pilot sees it in Explorer. It goes into entry_list.ini as it is typed, so it
// is checked by the same rules as on the server (app/ac_entrylist.py).

export const LIVERY_MAX_LENGTH = 160
const FORBIDDEN = /[\\/:*?"<>|;]|\p{C}/u

/** The value to send: null when the pilot named no livery. */
export function liveryValue(value) {
  return String(value || '').trim() || null
}

/** Why the name cannot be a folder, as a messages key under liveryField, or ''. */
export function liveryIssue(value) {
  const name = liveryValue(value)
  if (!name) return ''
  if ([...name].length > LIVERY_MAX_LENGTH) return 'tooLong'
  return name === '.' || name === '..' || FORBIDDEN.test(name) ? 'invalid' : ''
}

/**
 * The draft after another car is picked in an edit form. A skin belongs to one
 * car: the saved one is dropped with its car and comes back with it. What the
 * pilot typed themselves stays.
 */
export function liveryForCar(draft, saved, isSavedCar) {
  const typed = liveryValue(draft)
  if (isSavedCar) return typed ? draft : saved || ''
  return typed === liveryValue(saved) ? '' : draft
}
