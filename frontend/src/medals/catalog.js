// The medals administrators can award (backend: MedalCode in app/models.py).
// Each one's artwork is a chunk of its own, loaded only where a medal shows.
// A new medal: its code in MedalCode, its artwork here, its name in
// i18n/pages/medals.js.
import { defineAsyncComponent, h } from 'vue'

// The ACC medals share one artwork, drawn for the season it is given.
const accSeason = (season) => defineAsyncComponent(() =>
  import('./MedalAcc.vue').then(({ default: MedalAcc }) => () => h(MedalAcc, { season })))

export const MEDALS = {
  f4_s2_champion: defineAsyncComponent(() => import('./MedalF4S2.vue')),
  nascar_champion: defineAsyncComponent(() => import('./MedalNascar.vue')),
  acc_s1_champion: accSeason(1),
  acc_s2_champion: accSeason(2)
}

export const MEDAL_CODES = Object.keys(MEDALS)

/** The medal's name in the current language. */
export const medalName = (t, code) => t(`medals.names.${code}`)
