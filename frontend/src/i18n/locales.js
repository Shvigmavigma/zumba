// Copy for one language at a time: Russian, the default, ships with the app;
// English is its own chunk, fetched the first time it is needed. Both are
// complete, so nothing falls back to a language that has not loaded.
import ru from 'virtual:locale-messages/ru'

const loaders = {
  en: () => import('virtual:locale-messages/en')
}
const loaded = new Set(['ru'])
let i18nInstance = null

export const initialMessages = { ru }

/** @param {import('vue-i18n').I18n} i18n */
export function bindI18n(i18n) {
  i18nInstance = i18n
}

/** Loads a language's copy into vue-i18n if it is not there yet. */
export async function ensureLocaleMessages(locale) {
  if (loaded.has(locale) || !loaders[locale]) return
  const { default: messages } = await loaders[locale]()
  i18nInstance?.global.setLocaleMessage(locale, messages)
  loaded.add(locale)
}

/** A message in the current language, for code outside components (api.js). */
export function translate(key, params) {
  return i18nInstance ? i18nInstance.global.t(key, params || {}) : key
}
