import { formatPilotNumber } from '../../../pilotDisplay'
import { BLUE, NIGHT, WHITE } from './looks'

const W = 1080
const H = 1350
const LEAN = Math.tan(25 * Math.PI / 180)

async function image(kind) {
  const img = new Image()
  img.src = `/assets/bmrl-logo-${kind}-cutout.png`
  await img.decode()
  return img
}

/** One static poster per look, for the last slide and the full-size download. */
export async function createCard(look, story, t, locale) {
  const { pilot, year } = story
  const light = look === 'white'
  const title = t('titles.' + story.title.key)
  const number = formatPilotNumber(pilot.number)
  const [logo] = await Promise.all([
    image(light ? 'light' : 'dark'),
    ...['900 120px Unbounded', '700 72px Unbounded', '600 34px Onest'].map(font =>
      document.fonts.load(font, 'Wrapped ' + title + pilot.name).catch(() => []))
  ])
  const canvas = document.createElement('canvas')
  canvas.width = W
  canvas.height = H
  // Drawn on the CPU: starting the GPU canvas costs Firefox 50 ms in the middle of the slide.
  const ctx = canvas.getContext('2d', { willReadFrequently: true })

  function text(value, x, y, size, color, { weight = 700, family = 'Unbounded', max = W - 128 } = {}) {
    ctx.fillStyle = color
    ctx.font = `${weight} ${size}px ${family}, sans-serif`
    const width = ctx.measureText(value).width
    if (width > max) ctx.font = `${weight} ${size * max / width}px ${family}, sans-serif`
    ctx.fillText(value, x, y)
  }
  function widest(words) {
    ctx.font = '900 100px Unbounded, sans-serif'
    return Math.max(...words.map(word => ctx.measureText(word).width)) / 100
  }
  function mark(tint) {
    const height = 270 * logo.height / logo.width
    if (!tint) return ctx.drawImage(logo, 52, 52, 270, height)
    const copy = document.createElement('canvas')
    copy.width = 270
    copy.height = Math.ceil(height)
    const c = copy.getContext('2d', { willReadFrequently: true })
    c.drawImage(logo, 0, 0, 270, height)
    c.globalCompositeOperation = 'source-in'
    c.fillStyle = tint
    c.fillRect(0, 0, 270, copy.height)
    ctx.drawImage(copy, 52, 52)
  }
  function layer(bg, fg, tint) {
    ctx.fillStyle = bg
    ctx.fillRect(0, 0, W, H)
    mark(tint)
    ctx.textAlign = 'right'
    text('Wrapped ' + year, W - 64, 100, 34, fg)
    ctx.textAlign = 'left'
    if (light) {
      const words = pilot.name.split(/\s+/)
      const size = Math.min(180, (W - 120) / widest(words), 520 / words.length)
      words.forEach((word, i) => text(word, 58, 420 + size * 1.02 * i, size, fg, { weight: 900, max: W }))
      text('№ ' + number, 64, 975, 46, fg)
    } else {
      const size = Math.min(470, (W - 90) / widest([number]))
      ctx.textAlign = 'center'
      text(number, W / 2, 470 + size * .36, size, fg, { weight: 900, max: W })
      ctx.textAlign = 'left'
      text(pilot.name, 64, 955, 84, fg, { weight: 900 })
    }
    text(title, 64, 1040, 46, fg)
    const stats = ['races', 'laps', story.km ? 'km' : 'best'].filter(key => story[key])
    stats.forEach((key, i) => {
      const x = 64 + i * (952 / stats.length)
      const value = key === 'best' ? 'P' + story.best.position : (key === 'km' ? '≈' : '') + story[key].toLocaleString(locale)
      text(value, x, 1224, 72, fg, { max: 290 })
      text(t(key), x, 1276, 32, fg, { weight: 600, family: 'Onest', max: 290 })
    })
  }
  // `at` is the left edge at mid-height, as on the screens.
  function cut(at, wide, ...paint) {
    const lean = H / 2 * LEAN
    ctx.save()
    ctx.beginPath()
    ctx.moveTo(at + lean, 0)
    ctx.lineTo(at + wide + lean, 0)
    ctx.lineTo(at + wide - lean, H)
    ctx.lineTo(at - lean, H)
    ctx.clip()
    layer(...paint)
    ctx.restore()
  }

  if (light) {
    layer(WHITE, NIGHT)
    cut(690, 170, BLUE, WHITE, WHITE)
    cut(920, 170, NIGHT, WHITE, WHITE)
  } else {
    layer(BLUE, WHITE, WHITE)
    cut(430, 230, WHITE, BLUE, BLUE)
  }
  return canvas
}
