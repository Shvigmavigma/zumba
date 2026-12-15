import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { constants, gzipSync } from 'node:zlib'
import { wrappedPages } from './scripts/pages.mjs'

const brandingConfig = new URL('../branding/site.env', import.meta.url)

function readBrandingConfig() {
  return Object.fromEntries(readFileSync(brandingConfig, 'utf8')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith('#'))
    .map((line) => {
      const separator = line.indexOf('=')
      if (separator < 0) return null
      const key = line.slice(0, separator).trim()
      let value = line.slice(separator + 1).trim()
      if (value.startsWith('"')) {
        try { value = JSON.parse(value) } catch { /* Keep plain text if an edited value is malformed. */ }
      } else if (value.startsWith("'") && value.endsWith("'")) {
        value = value.slice(1, -1)
      }
      return [key, value]
    })
    .filter(Boolean))
}

function escapeHtml(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

// Writes a level-9 gzip copy next to every text asset of the build; nginx
// serves it as is (gzip_static), instead of compressing each response at its
// default level 1.
function precompress() {
  let outDir = 'dist'
  return {
    name: 'precompress',
    apply: 'build',
    configResolved(config) { outDir = resolve(config.root, config.build.outDir) },
    writeBundle(_, bundle) {
      for (const fileName of Object.keys(bundle)) {
        if (!/\.(js|mjs|css|html|svg|json|txt)$/.test(fileName)) continue
        const path = join(outDir, fileName)
        const source = readFileSync(path)
        if (source.length < 1024) continue
        const compressed = gzipSync(source, { level: constants.Z_BEST_COMPRESSION })
        if (compressed.length < source.length) writeFileSync(`${path}.gz`, compressed)
      }
    }
  }
}

// `virtual:locale-messages/<ru|en>`: the copy of one language. The build bakes
// each language into a module of its own, so the first download carries one
// language instead of both (src/i18n/locales.js loads the other on demand).
// The dev server keeps importing the sources, so editing copy still reloads.
function localeMessages() {
  const prefix = 'virtual:locale-messages/'
  let command = 'serve'
  const source = (path) => new URL(`./src/${path}`, import.meta.url)
  async function bake(locale) {
    const stamp = `?t=${Date.now()}`
    const { messages } = await import(source('messages.js').href + stamp)
    const { uiMessages } = await import(source('i18n/ui.js').href + stamp)
    const { mergeMessages } = await import(source('i18n/merge.js').href + stamp)
    const pageFiles = readdirSync(source('i18n/pages')).filter((name) => name.endsWith('.js')).sort()
    const pages = await Promise.all(pageFiles.map(async (name) => (await import(source(`i18n/pages/${name}`).href + stamp)).default))
    const tree = mergeMessages(messages, uiMessages, mergeMessages({}, ...pages))[locale]
    JSON.stringify(tree, (key, value) => {
      if (typeof value === 'function') throw new Error(`Message ${key} is a function and cannot be baked`)
      return value
    })
    return tree
  }
  return {
    name: 'locale-messages',
    configResolved(config) { command = config.command },
    resolveId(id) { return id.startsWith(prefix) ? `\0${id}` : null },
    async load(id) {
      if (!id.startsWith(`\0${prefix}`)) return null
      const locale = id.slice(prefix.length + 1)
      if (command === 'serve') {
        return [
          "import { messages } from '/src/messages.js'",
          "import { uiMessages } from '/src/i18n/ui.js'",
          "import { pageMessages } from '/src/i18n/pages.js'",
          "import { mergeMessages } from '/src/i18n/merge.js'",
          `export default mergeMessages(messages, uiMessages, pageMessages)[${JSON.stringify(locale)}]`
        ].join('\n')
      }
      return `export default ${JSON.stringify(await bake(locale))}`
    }
  }
}

const siteBranding = readBrandingConfig()
// One directory per season; the site links to the latest, older ones keep their addresses.
const wrappedData = fileURLToPath(new URL('./public/wrapped-data/', import.meta.url))
const seasons = existsSync(wrappedData)
  ? readdirSync(wrappedData).filter(name => /^\d{4}$/.test(name) && existsSync(join(wrappedData, name, 'league.json'))).sort()
  : []
const wrapped = seasons.length ? JSON.parse(readFileSync(join(wrappedData, seasons.at(-1), 'league.json'), 'utf8')) : null
const siteTitle = (siteBranding.SITE_TITLE || 'BMRL - BeamMP Racing League').slice(0, 120)
const siteDescription = (siteBranding.SITE_DESCRIPTION || '').slice(0, 320)

// Link previews need absolute addresses, and the static build does not know its domain.
const site = (process.env.SITE_URL || 'https://bmrl.site').replace(/\/+$/, '')

function wrappedPreviews() {
  return {
    name: 'wrapped-previews',
    apply: 'build',
    enforce: 'post',
    generateBundle(_, bundle) {
      const html = bundle['index.html']?.source
      if (!html) return
      for (const [fileName, source] of Object.entries(wrappedPages({ html: String(html), data: wrappedData, seasons, site }))) {
        this.emitFile({ type: 'asset', fileName, source })
      }
    }
  }
}

export default defineConfig({
  define: {
    __WRAPPED_YEAR__: JSON.stringify(wrapped?.year || null),
    __WRAPPED_PILOTS__: JSON.stringify(wrapped?.pilots.map(p => p.id) || []),
    __SITE_TITLE__: JSON.stringify(siteTitle),
    __SITE_DESCRIPTION__: JSON.stringify(siteDescription)
  },
  plugins: [vue(), localeMessages(), precompress(), wrappedPreviews(), {
    name: 'site-branding',
    transformIndexHtml(html) {
      return html
        .replaceAll('%SITE_TITLE%', escapeHtml(siteTitle))
        .replaceAll('%SITE_DESCRIPTION%', escapeHtml(siteDescription))
    }
  }],
  server: {
    port: 8080,
    proxy: {
      '/api/live-timing/ac/positions': { target: 'ws://localhost:8000', ws: true },
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000'
    }
  }
})

