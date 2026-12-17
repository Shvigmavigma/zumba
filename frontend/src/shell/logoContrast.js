// Whether an uploaded logo can be seen on the theme it is meant for. A white
// wordmark uploaded as the light theme's logo vanished on the white header;
// the admin page now refuses such a file before it reaches the site.

/** The page backgrounds the logos sit on (--c-bg of each theme, blue palette). */
export const LOGO_BACKGROUNDS = Object.freeze({
  light: [238, 241, 247],
  dark: [4, 6, 11]
})

/** Below this contrast with the background a pixel is taken as lost in it. */
export const MIN_PIXEL_CONTRAST = 1.6
/** A logo is refused when more of its visible pixels than this are lost. */
export const MAX_LOST_SHARE = 0.5

function luminance([r, g, b]) {
  const channel = (value) => {
    const c = value / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

function contrast(a, b) {
  const la = luminance(a)
  const lb = luminance(b)
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)
}

/**
 * Share of the logo's visible pixels that blend into the background.
 * @param {Uint8ClampedArray | number[]} data  RGBA pixels, as ImageData.data
 * @param {number[]} background  [r, g, b]
 * @returns {number} 0..1; 0 when the image has no visible pixels
 */
export function lostPixelShare(data, background) {
  let visible = 0
  let lost = 0
  for (let i = 0; i < data.length; i += 4) {
    const alpha = data[i + 3] / 255
    if (alpha < 0.5) continue
    visible += 1
    const pixel = [0, 1, 2].map((k) => data[i + k] * alpha + background[k] * (1 - alpha))
    if (contrast(pixel, background) < MIN_PIXEL_CONTRAST) lost += 1
  }
  return visible ? lost / visible : 0
}

/**
 * @param {Uint8ClampedArray | number[]} data  RGBA pixels
 * @param {'light' | 'dark'} theme
 */
export function logoFitsTheme(data, theme) {
  const background = LOGO_BACKGROUNDS[theme]
  if (!background) return true
  return lostPixelShare(data, background) <= MAX_LOST_SHARE
}

/**
 * Reads an image file's pixels (the first frame of a GIF), scaled down: the
 * share of lost pixels does not need every one of them.
 * @param {Blob} file
 * @returns {Promise<Uint8ClampedArray | null>} null when the browser cannot decode it
 */
export async function readLogoPixels(file, maxWidth = 400) {
  try {
    const bitmap = await createImageBitmap(file)
    const scale = Math.min(1, maxWidth / bitmap.width)
    const width = Math.max(1, Math.round(bitmap.width * scale))
    const height = Math.max(1, Math.round(bitmap.height * scale))
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const context = canvas.getContext('2d', { willReadFrequently: true })
    context.drawImage(bitmap, 0, 0, width, height)
    bitmap.close?.()
    return context.getImageData(0, 0, width, height).data
  } catch {
    return null
  }
}
