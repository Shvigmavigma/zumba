import { formatPilotNumber } from '../../pilotDisplay'

async function logoImage() {
  const img = new Image()
  img.src = '/assets/bmrl-logo-dark-cutout.png'
  await img.decode()
  return img
}

// One static poster for both the final reveal and the full-resolution download.
export async function createCard(story, t, locale) {
  const { pilot, year } = story
  const title = t('titles.' + story.title.key)
  const [logo] = await Promise.all([
    logoImage(),
    ...['900 120px Unbounded', '700 72px Unbounded', '600 34px Onest'].map(font =>
      document.fonts.load(font, 'Wrapped ' + title + pilot.name).catch(() => []))
  ])
  const canvas = document.createElement('canvas')
  canvas.width = 1080
  canvas.height = 1350
  const ctx = canvas.getContext('2d')
  const blue = '#0340f6'
  const ice = '#a4e7ff'
  const dark = '#030719'
  const tilt = -Math.tan(12 * Math.PI / 180)

  function text(value, x, y, size, width, color = '#fff', weight = 700, family = 'Unbounded') {
    ctx.fillStyle = color
    ctx.font = weight + ' ' + size + 'px ' + family + ', sans-serif'
    ctx.fillText(value, x, y, width)
  }
  function gradient(...colors) {
    const paint = ctx.createLinearGradient(0, 0, 0, 1100)
    colors.forEach((color, i) => paint.addColorStop(i / (colors.length - 1), color))
    return paint
  }

  ctx.fillStyle = gradient(dark, '#041c7a', dark)
  ctx.fillRect(0, 0, 1080, 1350)
  ctx.save()
  ctx.transform(1, 0, tilt, 1, 0, 0)
  ctx.fillStyle = gradient(dark, '#6199ff88', dark)
  for (let x = 420; x < 1350; x += 16) {
    ctx.fillRect(x, 0, 2, 1100)
  }
  ctx.fillStyle = gradient('#071350', blue, '#4684ff', dark)
  ctx.fillRect(614, 0, 288, 1100)
  ctx.fillStyle = gradient(blue, ice, blue, dark)
  ctx.fillRect(934, 0, 164, 1100)
  ctx.fillStyle = gradient('#000a39', blue, ice, dark)
  ctx.fillRect(1130, 0, 38, 1100)
  ctx.fillStyle = gradient(dark, blue, dark)
  ctx.fillRect(1200, 0, 200, 1100)
  ctx.restore()
  ctx.drawImage(logo, 54, 53, 236, 236 * logo.height / logo.width)

  ctx.save()
  ctx.transform(1, 0, tilt, 1, 69, 0)
  text('WRAPPED', 58, 258, 94, 770, '#fff', 900)
  text(year, 58, 354, 114, 480, ice, 900)
  ctx.restore()

  ctx.save()
  ctx.transform(1, 0, tilt, 1, 220, 0)
  text('#' + formatPilotNumber(pilot.number), 0, 748, 343, 908, '#fff', 900)
  for (let x = 0; x < 14; x++) {
    for (let y = 0; y < 3; y++) {
      if ((x + y) % 2 === 0) {
        ctx.fillStyle = 'rgba(164,231,255,' + (1 - x / 15) + ')'
        ctx.fillRect(18 + 16 * x, 785 + 16 * y, 16, 16)
      }
    }
  }
  ctx.restore()
  text(pilot.name, 62, 961, 88, 950)
  text(title, 64, 1054, 54, 952, ice)
  ctx.fillStyle = '#374568'
  ctx.fillRect(64, 1124, 952, 2)
  const stats = ['races', 'laps', story.km ? 'km' : 'best'].filter(key => story[key])
  stats.forEach((key, i) => {
    const x = 64 + i * (960 / stats.length)
    const value = key === 'best' ? 'P' + story.best.position : (key === 'km' ? '≈' : '') + story[key].toLocaleString(locale)
    text(value, x, 1230, 70, 302)
    text(t(key), x, 1285, 34, 302, ice, 600, 'Onest')
  })
  return canvas
}

export async function downloadCard(canvas, { year, pilot }) {
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'))
  if (!blob) throw new Error('PNG export failed')
  const link = document.createElement('a')
  link.download = 'BMRL-Wrapped-' + year + '-' + pilot.id + '.png'
  link.href = URL.createObjectURL(blob)
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}
