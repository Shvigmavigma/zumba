// The medals administrators can award (backend: MedalCode in app/models.py).
// Each one's artwork is a chunk of its own, loaded only where a medal shows.
// The medals are the user's own pictures: images with a transparent
// background (src/medals/pictures), shown by MedalPicture.vue. A drawn SVG
// component still fits (MedalArt gives it a 200 × 280 box). A new medal:
// its code in MedalCode, its artwork here, its name in i18n/pages/medals.js.
import { defineAsyncComponent, h } from 'vue'

// The medal itself (not its ribbon) takes this share of its box's width,
// whatever its shape, so the medals in a row come out alike in size.
const BODY = 0.76

// A picture medal: the picture's width over its height, the share of that
// width the medal fills, and where the medal starts (its handle), as a share
// of the height. Its box is as wide as a drawn medal's and as tall as the
// picture at that scale (MedalArt), the picture in the middle of it; a
// looped ribbon ends in its loop, so it shows whole (no fade at its top).
const box = (ratio, fill, body) => ({ ratio: (ratio * fill) / BODY, body, loop: true })

export const MEDAL_BOXES = {
  f4_s2_champion: box(320 / 618, 0.981, 0.43),
  nascar_champion: box(320 / 603, 0.982, 0.42),
  acc_s1_champion: box(320 / 666, 0.986, 0.43),
  acc_s2_champion: box(320 / 666, 0.986, 0.43),
  spa_4h_2026_winner: box(320 / 588, 1, 0.41),
  le_mans_2_4h_winner: box(320 / 580, 1, 0.41)
}

const loaders = {}
const picture = (code, load) => {
  loaders[code] = () => Promise.all([import('./MedalPicture.vue'), load()])
  return defineAsyncComponent(() => loaders[code]().then(([{ default: MedalPicture }, { default: src }]) =>
    () => h(MedalPicture, { src, ratio: MEDAL_BOXES[code].ratio, body: MEDAL_BOXES[code].body })))
}

export const MEDALS = {
  f4_s2_champion: picture('f4_s2_champion', () => import('./pictures/f4-s2.webp')),
  nascar_champion: picture('nascar_champion', () => import('./pictures/nascar.webp')),
  acc_s1_champion: picture('acc_s1_champion', () => import('./pictures/acc-s1.webp')),
  acc_s2_champion: picture('acc_s2_champion', () => import('./pictures/acc-s2.webp')),
  spa_4h_2026_winner: picture('spa_4h_2026_winner', () => import('./pictures/spa-4h.webp')),
  le_mans_2_4h_winner: picture('le_mans_2_4h_winner', () => import('./pictures/le-mans-2-4h.webp'))
}

export const MEDAL_CODES = Object.keys(MEDALS)

/** Loads a medal ahead, so that it is there when its place comes on screen. */
export async function preloadMedal(code) {
  if (!loaders[code]) return
  const [, { default: src }] = await loaders[code]()
  const image = new Image()
  image.src = src
  await image.decode()
}

/** The medal's name in the current language. */
export const medalName = (t, code) => t(`medals.names.${code}`)
