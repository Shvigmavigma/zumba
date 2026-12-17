// The site's seasonal dress. Administrators switch winter mode on and off
// (one small public setting, /app-settings/season); while it is on, <html>
// carries data-season="winter", every winter style hangs off that attribute,
// and the winter components are separate chunks loaded only then — with the
// mode off, nothing of it is downloaded or run.
//
// Each visitor can still stop the snowfall for themselves (display settings);
// the rest of the dress is still and costs next to nothing.
import { reactive, watch } from 'vue'
import { api } from '../api'
import { syncThemeColor } from '../shell/themeColor'

const SNOW_KEY = 'snowfall'
// The last answer is remembered so a returning visitor's page opens already
// dressed, instead of switching a moment after it loads (public/theme-init.js
// reads the same two keys before the first paint).
const SEASON_KEY = 'seasonWinter'
const PALETTE_KEY = 'seasonPalette'

function read(key) {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Private mode: it lasts for this visit.
  }
}

// The colours the site can wear in winter, chosen by administrators: the
// league's blue, Christmas red, or New Year — red with pine green and snow
// white (data-palette on <html>, see design/tokens.css). The brand blue
// itself never changes.
const PALETTES = ['blue', 'red', 'xmas']
const known = (value) => (PALETTES.includes(value) ? value : 'blue')

export const season = reactive({
  winter: read(SEASON_KEY) === '1',
  palette: known(read(PALETTE_KEY)),
  loaded: false,
  snowfall: read(SNOW_KEY) !== 'off'
})

/** The palette the site is wearing right now ('blue' outside winter). */
export const winterPalette = () => (season.winter ? season.palette : 'blue')

/** Whether it is one of the red ones (red, or New Year). */
export const redWinter = () => winterPalette() !== 'blue'

function remember(data) {
  season.winter = Boolean(data?.winter_mode)
  season.palette = known(data?.winter_palette)
  write(SEASON_KEY, season.winter ? '1' : '0')
  write(PALETTE_KEY, season.palette)
}

let pending = null

export function loadSeason() {
  pending ??= api('/app-settings/season')
    .then(remember)
    .catch(() => {})
    .finally(() => {
      season.loaded = true
      pending = null
    })
  return pending
}

/** Administrators only: switch the dress for everybody. */
export async function saveWinterMode(on) {
  remember(await api('/app-settings/season', { method: 'PATCH', body: { winter_mode: Boolean(on) } }))
  return season.winter
}

/** Administrators only: the winter colours for everybody ('blue', 'red' or 'xmas'). */
export async function saveWinterPalette(palette) {
  remember(await api('/app-settings/season', { method: 'PATCH', body: { winter_palette: known(palette) } }))
  return season.palette
}

export function setSnowfall(on) {
  season.snowfall = Boolean(on)
  write(SNOW_KEY, on ? 'on' : 'off')
}

if (typeof document !== 'undefined') {
  watch(() => [season.winter, season.palette], ([winter, palette]) => {
    const root = document.documentElement
    if (winter) root.dataset.season = 'winter'
    else delete root.dataset.season
    // The palette only means something while it is winter.
    if (winter && palette !== 'blue') root.dataset.palette = palette
    else delete root.dataset.palette
    syncThemeColor()
  }, { immediate: true })
}
