// What the rest of the site knows about the published season.
export const YEAR = __WRAPPED_YEAR__

// The plate leaves the home page after this day of the following year, Moscow time.
const LAST_DAY = '01-31'

export const hasStory = id => __WRAPPED_PILOTS__.includes(id)
export const link = (id, year = YEAR) => '/wrapped/' + year + (id ? '/' + id : '')
export const onHome = (now = Date.now(), year = YEAR) =>
  Boolean(year) && now <= Date.parse(`${year + 1}-${LAST_DAY}T23:59:59+03:00`)
