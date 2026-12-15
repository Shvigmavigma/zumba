import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import copy from '../src/pages/wrapped/copy.js'

const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')

/** The application page with the title, text and picture of one link. Messengers do not run scripts. */
export function describe(html, { title, text, url, image }) {
  const tag = (name, value) => `<meta property="${name}" content="${escape(value)}" />`
  const own = [
    `<title>${escape(title)}</title>`, `<meta name="description" content="${escape(text)}" />`,
    tag('og:type', 'website'), tag('og:title', title), tag('og:description', text), tag('og:url', url),
    ...(image ? [tag('og:image', image), tag('og:image:width', 1200), tag('og:image:height', 630), '<meta name="twitter:card" content="summary_large_image" />'] : [])
  ]
  return html
    .replace(/<title>[\s\S]*?<\/title>|<meta\s+(?:name="description"|property="og:[^"]*")[^>]*>/g, '')
    .replace('</head>', () => own.join('\n    ') + '\n  </head>')
}

/** One page for every season and story of the snapshot, by its path in the build. */
export function wrappedPages({ html, data, seasons, site }) {
  const pages = {}
  const add = (season, id, title, text) => {
    const path = `wrapped/${season}` + (id ? '/' + id : '')
    const picture = `${season}/${id || 'league'}.png`
    pages[path + '.html'] = describe(html, {
      title, text, url: `${site}/${path}`, image: existsSync(join(data, picture)) && `${site}/wrapped-data/${picture}`
    })
  }
  for (const season of seasons) {
    const read = name => JSON.parse(readFileSync(join(data, season, name), 'utf8'))
    const league = read('league.json')
    add(season, null, `BMRL Wrapped ${season}`, `Итоги года лиги. Гонки: ${league.races}, пилоты: ${league.pilots.length}, круги: ${league.laps}.`)
    for (const name of readdirSync(join(data, season)).filter(name => /^\d+\.json$/.test(name))) {
      const { pilot, title } = read(name)
      add(season, pilot.id, `${pilot.name} · BMRL Wrapped ${season}`, `Личные итоги сезона. Титул: «${copy.ru.titles[title.key]}».`)
    }
  }
  // The address without a year opens the latest season.
  if (seasons.length) pages['wrapped.html'] = pages[`wrapped/${seasons.at(-1)}.html`]
  return pages
}
