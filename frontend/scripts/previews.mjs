import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import copy from '../src/pages/wrapped/copy.js'

const WIDTH = 1200
const HEIGHT = 630
const BROWSERS = [process.env.BROWSER_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser']

// The cover of the story in the shape messengers expect. The second face repeats
// the first in the colours of the stripe and is cut to it.
const page = (dark, light) => `<!doctype html><html lang="ru"><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@500&family=Unbounded:wght@700;900&display=block">
<style>
body { margin: 0; }
.face { position: absolute; inset: 0; width: ${WIDTH}px; height: ${HEIGHT}px; overflow: hidden; background: var(--bg); color: var(--fg); font: 500 34px/1.2 Onest; }
.ground { --bg: #0340f6; --fg: white; } .ground img { filter: brightness(0) invert(1); }
.cut { --bg: white; --fg: #0340f6; clip-path: polygon(647px 0, 847px 0, 553px 630px, 353px 630px); }
img { position: absolute; left: 64px; top: 52px; width: 176px; }
.edition { position: absolute; right: 64px; top: 56px; }
b { position: absolute; left: 0; right: 0; top: 112px; height: 300px; display: grid; place-items: center; font: 900 100px/1 Unbounded; letter-spacing: -.03em; white-space: nowrap; }
strong { position: absolute; left: 64px; bottom: 100px; font: 700 100px/1.1 Unbounded; letter-spacing: -.02em; white-space: nowrap; }
p { position: absolute; left: 64px; bottom: 50px; margin: 0; }
</style>
${['ground', 'cut'].map((face, i) => `<div class="face ${face}"><img src="${i ? light : dark}"><span class="edition"></span><b><span></span></b><strong></strong><p></p></div>`).join('')}
<script>
function fit(node, width, height) {
  node.style.fontSize = '100px'
  const box = node.getBoundingClientRect()
  node.style.fontSize = Math.floor(100 * Math.min(width / box.width, height / 100)) + 'px'
}
async function draw(card) {
  for (const face of document.querySelectorAll('.face')) {
    face.querySelector('.edition').textContent = card.edition
    face.querySelector('b span').textContent = card.figure
    face.querySelector('strong').textContent = card.title
    face.querySelector('p').textContent = card.note
    fit(face.querySelector('b span'), 1060, 350)
    fit(face.querySelector('strong'), 1072, 64)
  }
  await Promise.all(['500 34px Onest', '700 64px Unbounded', '900 100px Unbounded'].map(font => document.fonts.load(font, Object.values(card).join(''))))
  if (!document.fonts.check('900 100px Unbounded')) throw new Error('Fonts did not load')
  await new Promise(requestAnimationFrame)
}
</script></html>`

const card = story => ({
  edition: 'Wrapped ' + story.year, figure: String(story.pilot.number ?? 0).padStart(3, '0'),
  title: story.pilot.name, note: copy.ru.titles[story.title.key]
})

async function open(path, profile) {
  const browser = spawn(path, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--hide-scrollbars', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] })
  const address = await new Promise((resolve, reject) => {
    let log = ''
    const timer = setTimeout(() => reject(new Error('The browser did not start')), 20000)
    browser.on('error', reject)
    browser.stderr.on('data', chunk => {
      log += chunk
      const found = log.match(/ws:\/\/\S+/)
      if (found) { clearTimeout(timer); resolve(found[0]) }
    })
  })
  const socket = new WebSocket(address)
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = () => reject(new Error('No connection to the browser')) })
  let count = 0
  const waiting = new Map()
  socket.onmessage = ({ data }) => {
    const { id, result, error } = JSON.parse(data)
    const call = waiting.get(id)
    waiting.delete(id)
    if (call) error ? call.reject(new Error(error.message)) : call.resolve(result)
  }
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    waiting.set(++count, { resolve, reject })
    socket.send(JSON.stringify({ id: count, method, params, sessionId }))
  })
  const closed = new Promise(resolve => browser.once('exit', resolve))
  return { send, close: async () => { await send('Browser.close').catch(() => {}); await closed } }
}

/** Writes one 1200 × 630 picture per story and one for the league. */
export async function drawPreviews({ stories, league, target }) {
  const path = BROWSERS.find(item => item && existsSync(item))
  if (!path) throw new Error('Chrome or Edge not found, set BROWSER_PATH')
  const logo = async kind => 'data:image/png;base64,' + (await readFile(new URL(`../public/assets/bmrl-logo-${kind}-cutout.png`, import.meta.url))).toString('base64')
  const profile = await mkdtemp(join(tmpdir(), 'bmrl-previews-'))
  const html = join(profile, 'card.html')
  await writeFile(html, page(await logo('dark'), await logo('light')))
  let browser
  try {
    browser = await open(path, join(profile, 'profile'))
    const { targetId } = await browser.send('Target.createTarget', { url: 'file:///' + html.replaceAll('\\', '/').replace(/^\//, '') })
    const { sessionId } = await browser.send('Target.attachToTarget', { targetId, flatten: true })
    const call = (method, params) => browser.send(method, params, sessionId)
    const run = async expression => {
      const { exceptionDetails, result } = await call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text)
      return result.value
    }
    await call('Emulation.setDeviceMetricsOverride', { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false })
    for (let i = 0; !await run("document.readyState === 'complete' && typeof draw === 'function'"); i++) {
      if (i > 100) throw new Error('The preview page did not load')
      await new Promise(resolve => setTimeout(resolve, 100))
    }
    const jobs = [['league', { edition: '', figure: String(league.year), title: 'BMRL Wrapped', note: 'Итоги года лиги' }], ...stories.map(story => [story.pilot.id, card(story)])]
    // The first pass loads the fonts, so it is measured once more.
    await run(`draw(${JSON.stringify(jobs[0][1])})`)
    for (const [name, content] of jobs) {
      await run(`draw(${JSON.stringify(content)})`)
      const { data } = await call('Page.captureScreenshot', { format: 'png' })
      await writeFile(new URL(name + '.png', target), Buffer.from(data, 'base64'))
    }
    return jobs.length
  } finally {
    await browser?.close()
    await rm(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 })
  }
}
