// The groups of the limits editor, in the order they are shown.
export const LIMIT_GROUPS = [
  'auth', 'users', 'moderation', 'liveries', 'races', 'results', 'championships', 'crews', 'teams',
  'penalties', 'appeals', 'competitions', 'race_assets', 'news', 'banners', 'notifications', 'setups',
  'app_settings', 'twitch', 'audit', 'stats', 'other'
]

const PILOT_PROFILE = /^(list_pilots|get_user|get_user_analytics|update_me|dismiss_profile_rejection|resubmit_registration|upload_my_avatar)$/

export function limitGroup(id) {
  const [router, name] = id.split('.')
  if (/liver(y|ies)/.test(name)) return 'liveries'
  if (router === 'avatar') return 'users'
  if (router === 'users') return PILOT_PROFILE.test(name) ? 'users' : 'moderation'
  if (router === 'iracing' || (router === 'races' && name.endsWith('_results'))) return 'results'
  if (router === 'dashboard' || router === 'hall_of_fame') return 'stats'
  return LIMIT_GROUPS.includes(router) ? router : 'other'
}

export function parseLimit(limit) {
  const [amount, unit] = limit.split('/')
  return { amount: Number(amount), unit }
}

export function isValidAmount(amount) {
  return Number.isInteger(amount) && amount >= 1 && amount <= 10000
}
