// Crew errors the backend sends (app/routers/crews.py, app/crews.py and the
// crew guards of the race and championship routers) and the messages key
// each one is shown as. api.js uses it, so it imports nothing.

const CREW_ERROR_KEYS = {
  'This event is not a crew event': 'notCrewEvent',
  'Register the crew in the championship': 'registerInChampionship',
  'Crew registration is closed': 'registrationClosed',
  'Crew changes are closed': 'changesClosed',
  'You are already in a crew in this event': 'alreadyInCrew',
  'Pilot is already in another crew in this event': 'pilotInOtherCrew',
  'Pilot is already in this crew': 'pilotInThisCrew',
  'The crew is full': 'crewFull',
  'The event has no free places for crews': 'eventFull',
  'Only the crew creator can change the crew': 'notCreator',
  'Pilot is not found': 'pilotNotFound',
  'Race number is already taken': 'numberTaken',
  'Invitation is not active': 'invitationInactive',
  'The crew creator cannot be removed': 'creatorNotRemovable',
  'Crew is not waiting for moderation': 'notPending',
  'The crew did not pass moderation': 'crewRejected',
  'Crew not found': 'crewNotFound',
  'You are already in this crew': 'inviteSelf',
  'Crew name is required': 'nameRequired',
  'Crew name must be at most 24 characters': 'nameTooLong',
  'Crew name may contain only letters, digits and spaces': 'nameCharacters',
  'Use crew registration for this race': 'useCrewRegistration',
  'Use crew registration for this championship': 'useCrewRegistration',
  'Remove the crews before changing the championship format': 'formatHasCrews',
  'Remove the crews before changing the race format': 'formatHasCrews',
  'A crew already has more pilots than the new limit': 'limitBelowCrew',
  'Set the crew format on the championship': 'formatOnChampionship',
  'Crew races use crew numbers': 'crewNumbers',
  'Set the maximum number of pilots in a crew': 'maxPilotsRequired',
  'A race cannot be both a team race and a crew race': 'teamAndCrew',
  'This race is not a crew race': 'notCrewRace',
  'Use crew results for this race': 'useCrewResults',
  'ACSM results can only be uploaded for Assetto Corsa races': 'acsmNotAc',
  'Livery must be the name of a skin folder': 'livery',
  'Livery name must be at most 160 characters': 'liveryLong',
  'Invalid ACSM result JSON: Cars and Laps are required': 'acsmInvalid',
  'The ACSM result has no laps': 'acsmNoLaps'
}

const CREW_ERROR_PATTERNS = [
  [/^Pilot is not in this crew: \d+$/, 'driverNotInCrew'],
  [/^Crew is not registered for this race: \d+$/, 'crewNotInRace'],
  [/^Duplicate crew in results: \d+$/, 'duplicateCrew'],
  [/^Expected an ACSM \w+ result JSON$/, 'acsmWrongSession']
]

/** The messages key of a backend crew error, or null for any other text. */
export function crewErrorKey(text) {
  // Schema validators reach the client as "Value error, <message>".
  const message = String(text || '').replace(/^Value error, /, '')
  const key = CREW_ERROR_KEYS[message] || CREW_ERROR_PATTERNS.find(([pattern]) => pattern.test(message))?.[1]
  return key ? `crews.errors.${key}` : null
}
