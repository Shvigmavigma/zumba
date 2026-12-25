import { clearSession, state } from './store'
import { multiclassErrorKey } from './carClasses'
import { crewErrorKey } from './crewErrors'
import { iracingErrorKey } from './iracing'
import { translate } from './i18n/locales'

export const API_BASE = import.meta.env.VITE_API_BASE || '/api'
const TRANSIENT_RETRY_DELAY_MS = 350

function apiErrorMessage(message, code, params) {
  // Errors with a code are translated by it; one the copy does not know yet keeps the backend's text.
  const codeKey = iracingErrorKey(code) || multiclassErrorKey(code)
  const shown = Object.fromEntries(Object.entries(params || {}).map(([key, value]) => [key, Array.isArray(value) ? value.join(', ') : value]))
  const translated = codeKey && translate(codeKey, shown)
  if (translated && translated !== codeKey) return translated
  const text = Array.isArray(message) ? message.map((item) => item.msg).join(', ') : String(message || '')
  const locale = state.locale === 'en' ? 'en' : 'ru'
  const friendly = {
    'Pilot number is already taken in this race': {
      ru: 'Этот номер уже занят в этой гонке. Выберите другой номер.',
      en: 'This pilot number is already taken in this race. Choose another number.'
    },
    'Pilot number is already taken in this championship': {
      ru: 'Этот номер уже занят в этом чемпионате. Выберите другой номер.',
      en: 'This pilot number is already taken in this championship. Choose another number.'
    },
    'A number in the results is out of range': {
      ru: 'В результатах есть слишком большое число. Проверьте время и круги.',
      en: 'A number in the results is too large. Check the times and laps.'
    },
    'Car is required': {
      ru: 'Выберите машину для заявки.',
      en: 'Choose a car for the application.'
    },
    'Car is not allowed': {
      ru: 'Эта машина недоступна для выбранного класса чемпионата.',
      en: 'This car is not available for the selected championship class.'
    },
    'A team can have at most 4 livery images': {
      ru: 'У команды может быть максимум 4 изображения ливреи.',
      en: 'A team can have at most 4 livery images.'
    },
    'Choose a livery folder': {
      ru: 'Выберите папку с ливреей.',
      en: 'Choose a livery folder.'
    },
    'Choose one .json file from the ACC Cars folder': {
      ru: 'Выберите один .json-файл из папки Cars.',
      en: 'Choose one .json file from the ACC Cars folder.'
    },
    'Car file must be a valid ACC JSON file': {
      ru: 'Файл автомобиля должен содержать корректный JSON из ACC.',
      en: 'The car file must be a valid ACC JSON file.'
    },
    'Car JSON must contain a valid customSkinName folder name': {
      ru: 'В JSON автомобиля должно быть корректное имя папки customSkinName.',
      en: 'The car JSON must contain a valid customSkinName folder name.'
    },
    'Car JSON file is empty': {
      ru: 'Файл JSON пуст.',
      en: 'The car JSON file is empty.'
    },
    'Car JSON file is larger than 5 MB': {
      ru: 'Файл JSON больше 5 МБ.',
      en: 'The car JSON file is larger than 5 MB.'
    },
    'Choose the complete livery folder': {
      ru: 'Выберите всю папку ливреи целиком.',
      en: 'Choose the complete livery folder.'
    },
    'Select the complete livery folder, not individual files': {
      ru: 'Выберите всю папку ливреи, а не отдельные файлы.',
      en: 'Select the complete livery folder, not individual files.'
    },
    'Only PNG, JPG, WEBP and GIF livery images are allowed': {
      ru: 'Для скриншотов подходят PNG, JPG, WEBP и GIF.',
      en: 'Only PNG, JPG, WEBP and GIF livery images are allowed.'
    },
    'Preview file content does not match its image type': {
      ru: 'Формат файла скриншота не совпадает с его содержимым.',
      en: 'The preview file content does not match its image type.'
    },
    'A livery can have at most 4 preview images': {
      ru: 'Можно добавить не более 4 скриншотов ливреи.',
      en: 'A livery can have at most 4 preview images.'
    },
    'Livery archive is larger than 500 MB': {
      ru: 'Архив ливреи больше 500 МБ.',
      en: 'The livery archive is larger than 500 MB.'
    },
    'No team livery archives are available': {
      ru: 'Актуальных архивов ливрей пока нет.',
      en: 'No team livery archives are available.'
    },
    'Race not found': {
      ru: 'Гонка не найдена. Возможно, её удалили.',
      en: 'Race not found. It may have been deleted.'
    },
    'User not found': {
      ru: 'Пилот не найден.',
      en: 'Driver not found.'
    },
    'Pilot not found': {
      ru: 'Пилот не найден.',
      en: 'Driver not found.'
    },
    'Active pilot not found': {
      ru: 'Активный пилот не найден.',
      en: 'Active driver not found.'
    },
    'Championship not found': {
      ru: 'Чемпионат не найден.',
      en: 'Championship not found.'
    },
    'Championship stage not found': {
      ru: 'Этап чемпионата не найден.',
      en: 'Championship stage not found.'
    },
    'Team not found': {
      ru: 'Команда не найдена.',
      en: 'Team not found.'
    },
    'Team member not found': {
      ru: 'Участник команды не найден.',
      en: 'Team member not found.'
    },
    'News item not found': {
      ru: 'Новость не найдена.',
      en: 'News item not found.'
    },
    'Banner not found': {
      ru: 'Баннер не найден.',
      en: 'Banner not found.'
    },
    'Appeal not found': {
      ru: 'Апелляция не найдена.',
      en: 'Appeal not found.'
    },
    'Penalty not found': {
      ru: 'Штраф не найден.',
      en: 'Penalty not found.'
    },
  }
  const folderMismatch = text.match(/^Livery folder must be named exactly '(.+)', as specified by customSkinName in the car JSON$/)
  if (folderMismatch) {
    return locale === 'en'
      ? `The folder must be named exactly "${folderMismatch[1]}" to match customSkinName in the car JSON.`
      : `Папка должна называться точно «${folderMismatch[1]}», как указано в customSkinName в JSON.`
  }
  const missingMods = text.match(/^Set the mod folder for these cars: (.+)$/)
  if (missingMods) return translate('crews.errors.acMissingMods', { cars: missingMods[1] })
  if (text === 'There are no participants to export') return translate('crews.errors.acNoParticipants')
  const crewKey = crewErrorKey(text)
  if (crewKey) return translate(crewKey)
  return friendly[text]?.[locale] || text
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {})
  const isFormData = options.body instanceof FormData
  if (!headers.has('Content-Type') && options.body && !isFormData) {
    headers.set('Content-Type', 'application/json')
  }
  if (state.token) {
    headers.set('Authorization', `Bearer ${state.token}`)
  }

  return fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    body: options.body && typeof options.body !== 'string' && !isFormData ? JSON.stringify(options.body) : options.body
  })
}

function canRetry(options) {
  return !options.method || options.method.toUpperCase() === 'GET'
}

function isTransientResponse(response) {
  return response.status === 408 || response.status === 429 || response.status >= 500
}

function waitForRetry() {
  return new Promise((resolve) => globalThis.setTimeout(resolve, TRANSIENT_RETRY_DELAY_MS))
}

async function requestWithRetry(path, options = {}) {
  const retryOnce = canRetry(options)

  for (let attempt = 0; attempt <= Number(retryOnce); attempt += 1) {
    try {
      const response = await request(path, options)
      if (attempt === 0 && retryOnce && isTransientResponse(response)) {
        await waitForRetry()
        continue
      }
      return response
    } catch (error) {
      if (attempt === 0 && retryOnce) {
        await waitForRetry()
        continue
      }
      throw error
    }
  }
}

async function ensureOk(response) {
  if (response.status === 401) {
    clearSession()
  }
  if (!response.ok) {
    let message = response.statusText
    let code = ''
    let params = {}
    try {
      const data = await response.json()
      message = data.detail || message
      code = data.code || ''
      params = data.params || {}
    } catch {
      // Keep status text.
    }
    throw Object.assign(new Error(apiErrorMessage(message, code, params)), { code, params, status: response.status })
  }
}

export async function api(path, options = {}) {
  const response = await requestWithRetry(path, options)
  await ensureOk(response)
  if (response.status === 204) return null
  return response.json()
}

export async function apiDownload(path, options = {}) {
  const response = await requestWithRetry(path, options)
  await ensureOk(response)
  return response.blob()
}
