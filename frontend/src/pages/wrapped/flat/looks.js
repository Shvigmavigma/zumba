// Flat league colours only. A layer is a ground and the colour of everything on it.
export const BLUE = '#0340f6'
export const NIGHT = '#030719'
export const WHITE = '#ffffff'

const blue = { bg: BLUE, fg: WHITE }
const white = { bg: WHITE, fg: BLUE }
const night = { bg: NIGHT, fg: WHITE }
const paper = { bg: WHITE, fg: NIGHT }

// `at` is the left edge of a stripe at mid-height and `wide` its width, both in % of the screen.
const stripe = (layer, at, wide) => ({ ...layer, at, wide })

const slash = {
  cover: { ground: blue, cuts: [stripe(white, 41, 20)] },
  distance: { ground: night, cuts: [stripe(blue, 61, 24)] },
  favorites: { ground: paper, cuts: [stripe(blue, 76, 15)] },
  best: { ground: blue, cuts: [stripe(white, 55, 17)] },
  rival: { ground: night, cuts: [stripe(blue, 66, 21)] },
  trend: { ground: paper, cuts: [stripe(blue, 30, 13)] },
  honours: { ground: blue, cuts: [stripe(white, 71, 20)] },
  title: { ground: night, cuts: [stripe(blue, 56, 18)] },
  league: { ground: blue, cuts: [stripe(white, 64, 18)] }
}

const pair = (first, second) => ({ ground: paper, cuts: [stripe(blue, ...first), stripe(night, ...second)] })
const light = {
  cover: pair([67, 15], [87, 15]),
  distance: pair([72, 9], [84, 20]),
  favorites: pair([84, 11], [98, 11]),
  best: pair([58, 24], [86, 8]),
  rival: pair([76, 8], [87, 15]),
  trend: pair([47, 6], [56, 6]),
  honours: pair([68, 14], [84, 12]),
  title: pair([60, 12], [75, 12]),
  league: pair([67, 12], [82, 12])
}

/** The band between two slides takes the league colour that neither of them has. */
export const between = (a, b) => [WHITE, BLUE, NIGHT].find(color => color !== a && color !== b)

/** Scenes of a story in order. Neighbours never share a ground in the slash look. */
export function scenes(look, slides) {
  if (look === 'white') return slides.map(kind => light[kind])
  let previous
  return slides.map(kind => {
    let scene = slash[kind]
    if (scene.ground === previous) scene = { ...scene, ground: previous === paper ? night : paper }
    previous = scene.ground
    return scene
  })
}
