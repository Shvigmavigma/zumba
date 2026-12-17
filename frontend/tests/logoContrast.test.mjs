import assert from 'node:assert/strict'
import test from 'node:test'
import { logoFitsTheme, lostPixelShare, LOGO_BACKGROUNDS } from '../src/shell/logoContrast.js'

/** RGBA pixels: `count` of each [r, g, b, a] given. */
function pixels(...groups) {
  const data = []
  for (const [count, rgba] of groups) for (let i = 0; i < count; i += 1) data.push(...rgba)
  return data
}

const white = [255, 255, 255, 255]
const ink = [20, 8, 12, 255]
const red = [212, 25, 44, 255]
const clear = [0, 0, 0, 0]

test('a white wordmark is refused as the light logo and accepted as the dark one', () => {
  // As the uploaded light logo: 72% white, the rest red slashes, on a transparent canvas.
  const logo = pixels([72, white], [28, red], [300, clear])
  assert.equal(logoFitsTheme(logo, 'light'), false)
  assert.equal(logoFitsTheme(logo, 'dark'), true)
})

test('a dark wordmark is accepted as the light logo and refused as the dark one', () => {
  const logo = pixels([70, ink], [30, red], [300, clear])
  assert.equal(logoFitsTheme(logo, 'light'), true)
  assert.equal(logoFitsTheme(logo, 'dark'), false)
})

test('transparent pixels are not counted, half-transparent ones are blended', () => {
  assert.equal(lostPixelShare(pixels([10, clear]), LOGO_BACKGROUNDS.light), 0)
  // Black at 60% over the light page still reads.
  assert.equal(lostPixelShare(pixels([10, [0, 0, 0, 153]]), LOGO_BACKGROUNDS.light), 0)
})

test('an unknown theme (the browser icon) is never refused', () => {
  assert.equal(logoFitsTheme(pixels([10, white]), 'browser-icon'), true)
})
