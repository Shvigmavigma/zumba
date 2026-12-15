// Unbounded is a very wide face, so oversized type is fitted to the real glyph
// widths of each value instead of one size that only suits short names.
const ctx = document.createElement('canvas').getContext('2d')

export function loadFonts() {
  const sample = 'Wrapped 0123456789 Титул'
  return Promise.race([
    Promise.all(['900 100px Unbounded', '800 100px Unbounded'].map(font => document.fonts.load(font, sample))),
    new Promise(resolve => setTimeout(resolve, 1500))
  ]).catch(() => {})
}

/** Width in em of the widest unbreakable part. Pass `whole` for numbers grouped with spaces. */
export function emWidth(text, whole = false) {
  ctx.font = '900 100px Unbounded, sans-serif'
  // Tabular figures are all as wide as a zero.
  const value = text.replace(/\d/g, '0')
  const parts = whole ? [value] : value.split(/\s+|(?<=-)/)
  return Math.max(...parts.map(part => ctx.measureText(part).width)) / 100
}
