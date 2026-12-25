import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import test from 'node:test'
import { ADMIN_SECTIONS } from '../src/adminSections.js'
import { messages } from '../src/messages.js'

const page = readFileSync(new URL('../src/pages/AdminUserList.vue', import.meta.url), 'utf8')
const template = page.slice(page.indexOf('\n<template>'), page.lastIndexOf('</template>'))

// A section runs from its opening wrapper to the wrapper's closing tag, both indented by 8.
function sectionHtml(key) {
  const start = template.indexOf(`<div v-show="section === '${key}'" class="admin-section">`)
  assert.notEqual(start, -1, `section ${key} is missing`)
  return template.slice(start, template.indexOf('\n        </div>', start))
}

const ZONES = {
  users: ["isAdminZoneCollapsed('users')", '<PaginationControls', "isAdminZoneCollapsed('pilot-roles')", "isAdminZoneCollapsed('medals')", "isAdminZoneCollapsed('licenses')", "isAdminZoneCollapsed('steam-blacklist')"],
  races: ['<RaceAssetsEditor', '<CarModsEditor', "isAdminZoneCollapsed('fan-vote')"],
  teams: ["isAdminZoneCollapsed('team-limit')", "isAdminZoneCollapsed('legacy-teams')"],
  design: ["isAdminZoneCollapsed('logos')", "isAdminZoneCollapsed('browser-branding')", "isAdminZoneCollapsed('avatar')", "isAdminZoneCollapsed('weather')", "isAdminZoneCollapsed('season')"],
  system: ["isAdminZoneCollapsed('system')", '<RateLimitsEditor', "isAdminZoneCollapsed('twitch')", "isAdminZoneCollapsed('donations')", '<AuditLogPanel', "isAdminZoneCollapsed('danger')"]
}

test('the admin panel has five sections, pilots first', () => {
  assert.deepEqual(ADMIN_SECTIONS, ['users', 'races', 'teams', 'design', 'system'])
})

test('every block sits in its section, in the agreed order', () => {
  for (const [key, markers] of Object.entries(ZONES)) {
    const html = sectionHtml(key)
    const positions = markers.map((marker) => html.indexOf(marker))
    positions.forEach((position, index) => assert.notEqual(position, -1, `${markers[index]} is not in ${key}`))
    assert.deepEqual(positions, [...positions].sort((a, b) => a - b), `order in ${key}`)
  }
})

test('dialogs stay outside the sections, so a hidden section cannot hide them', () => {
  for (const key of ADMIN_SECTIONS) {
    const html = sectionHtml(key)
    assert.doesNotMatch(html, /<AdminDialog|<ImageCropper/, key)
  }
})

test('every section is named in both languages', () => {
  for (const locale of ['ru', 'en']) {
    for (const key of ADMIN_SECTIONS) {
      assert.ok(messages[locale].adminUsers.sections?.[key], `${locale} ${key}`)
    }
    assert.ok(messages[locale].adminUsers.sectionsAria, locale)
  }
})

test('the page has no interface text typed into it in one language', () => {
  const code = page.split('\n').filter((line) => !line.trim().startsWith('//') && !line.includes('<!--'))
  const typed = code.filter((line) => /[А-Яа-яЁё]/.test(line.replace(/\/\/.*$/, '')))
  assert.deepEqual(typed, [])
})

test('every text key the admin page asks for exists in both languages', () => {
  const folder = new URL('../src/components/', import.meta.url)
  const parts = ['AdminNav.vue', 'RaceAssetsEditor.vue', 'CarModsEditor.vue', 'AuditLogPanel.vue', ...readdirSync(new URL('admin/', folder)).filter((name) => name.endsWith('.vue')).map((name) => `admin/${name}`)]
    .map((name) => readFileSync(new URL(name, folder), 'utf8'))
  const keys = new Set([...(page + parts.join('\n')).matchAll(/'((?:adminUsers|common)\.[\w.]+)'/g)].map((match) => match[1]).filter((key) => !key.endsWith('.')))
  for (const locale of ['ru', 'en']) {
    const missing = [...keys].filter((key) => typeof key.split('.').reduce((node, part) => node?.[part], messages[locale]) !== 'string')
    assert.deepEqual(missing, [], locale)
  }
})
