<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Archive, ArrowLeft, Award, Ban, ChevronDown, Download, Edit3, Eye, Monitor, Plus, Save, Shield, Timer, TimerOff, Trash2, Undo2, Upload, X } from 'lucide-vue-next'
import { api, apiDownload } from '../api'
import { brandingSettings, setBrandingSettings } from '../brandingSettings'
import AvatarViewer from '../components/AvatarViewer.vue'
import { ADMIN_SECTIONS } from '../adminSections'
import AdminNav from '../components/AdminNav.vue'
import AuditLogPanel from '../components/AuditLogPanel.vue'
import CarModsEditor from '../components/CarModsEditor.vue'
import CountryCombobox from '../components/CountryCombobox.vue'
import GameCheckboxGroup from '../components/GameCheckboxGroup.vue'
import ImageCropper from '../components/ImageCropper.vue'
import LicenseBadge from '../components/LicenseBadge.vue'
import PaginationControls from '../components/PaginationControls.vue'
import PilotRoles from '../components/PilotRoles.vue'
import RaceAssetsEditor from '../components/RaceAssetsEditor.vue'
import UserAvatar from '../components/UserAvatar.vue'
import { countryOptionsWithCurrent } from '../countries'
import { gameOptions, roleLabel, statusLabel } from '../i18nLabels'
import { titleGame } from '../pilotTitle'
import { isGifFile } from '../media'
import { setLicenseTiers } from '../licenseSettings'
import { DEFAULT_LICENSE_TIERS, formatPilotNumber, formatRating, licenseBadgeStyle, normalizeLicenseTiers, ratingForGame, teamShortName } from '../pilotDisplay'
import { fetchAllAdminUserMatches } from '../adminUserSearch'
import { setSession, state } from '../store'
import { activeTimeZone, dateTimeToIso, formatDateTime as formatDateTimeInZone, timeZoneLabel, toDateTimeInput } from '../timezone'
import ZonedTimeNote from '../ui/ZonedTimeNote.vue'
import { loadSeason, saveWinterMode, saveWinterPalette, season } from '../winter/season'
import SegmentedControl from '../ui/SegmentedControl.vue'
import MedalArt from '../medals/MedalArt.vue'
import { MEDAL_BOXES, MEDAL_CODES, medalName } from '../medals/catalog'
import TeamAvatar from '../components/TeamAvatar.vue'
import { teamStyle } from './teams/teamUtils'
import { logoFitsTheme, readLogoPixels } from '../shell/logoContrast'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const users = ref([])
const allRoles = ['admin', 'moder', 'marshall', 'smm', 'pilot']
const error = ref('')
const busyUsers = ref({})
const timeoutDialogUser = ref(null)
const timeoutUntil = ref('')
// Ban and timeout ends are typed in the admin's chosen zone, like every date
// on the site is shown; untouched values go back to the API unchanged.
const adminZone = ref(activeTimeZone())
const adminDateOriginals = ref({})
const adminDateChoices = ref({})
const timeoutSaving = ref(false)
const detailDialogUser = ref(null)
const relatedAccountsDialog = ref(null)
const relatedAccountsLoading = ref(false)
const relatedAccountsError = ref('')
let relatedAccountsRequestId = 0
const editDialogUser = ref(null)
const editForm = ref({})
const teams = ref([])
const editSaving = ref(false)
const editAvatarFile = ref(null)
const editAvatarSaving = ref(false)
const editAvatarViewerOpen = ref(false)
const teamLimit = ref(5)
const teamLimitSaving = ref(false)
const settingsSaved = ref(false)
const fanVoteDurationHours = ref(24)
const fanVoteSaving = ref(false)
const fanVoteSaved = ref(false)
const twitchConfig = ref({ fallback_video_url: '', fallback_video_title: '' })
const twitchConfigSaving = ref(false)
const twitchConfigSaved = ref(false)
const donationSettings = ref({ donation_url: '', top_donations: [] })
const donationSaving = ref(false)
const donationSaved = ref(false)
const licenseTiers = ref(DEFAULT_LICENSE_TIERS)
const licenseSaving = ref(false)
const licenseSaved = ref(false)
const systemSettings = ref({ requests_per_user_per_minute: 1200, requests_per_ip_per_minute: 1200, rating_change_coefficient: 1.5, sr_per_race: 0.3, show_setups_section: true })
const systemSettingsSaving = ref(false)
const systemSettingsSaved = ref(false)
// Winter dress: saved the moment it is switched, apart from the system
// settings (saving those recalculates every rating).
const winterSaving = ref(false)
const winterError = ref('')
loadSeason()
async function toggleWinterMode(event) {
  const wanted = event.target.checked
  winterSaving.value = true
  winterError.value = ''
  try {
    await saveWinterMode(wanted)
  } catch (err) {
    winterError.value = err.message
    event.target.checked = season.winter
  } finally {
    winterSaving.value = false
  }
}
// The winter colours: the league's blue, Christmas red or New Year (red,
// pine green, snow white), also saved at once.
const winterPaletteOptions = computed(() => [
  { value: 'blue', label: t('winter.paletteBlue') },
  { value: 'red', label: t('winter.paletteRed') },
  { value: 'xmas', label: t('winter.paletteXmas') }
])
async function changeWinterPalette(palette) {
  if (winterSaving.value) return
  winterSaving.value = true
  winterError.value = ''
  try {
    await saveWinterPalette(palette)
  } catch (err) {
    winterError.value = err.message
  } finally {
    winterSaving.value = false
  }
}
// Medals: pick one, find the pilot, award it; the awarded ones below, each
// with a way to take it back. A pilot holds each medal once.
const medalCode = ref(MEDAL_CODES[0])
// The tiles show every medal at one width; the art area is as tall as the
// tallest of them (each medal keeps its proportions), so the names line up.
const MEDAL_TILE_SIZE = 54
const medalTileArt = `${Math.ceil(MEDAL_TILE_SIZE / Math.min(200 / 280, ...Object.values(MEDAL_BOXES).map((box) => box.ratio)))}px`
const medalQuery = ref('')
const medalMatches = ref([])
const medalSearching = ref(false)
const medalSearched = ref(false)
const medalPilot = ref(null)
const medalSaving = ref(false)
const medalError = ref('')
const medalNotice = ref('')
const awardedMedals = ref([])
let medalSearchTimer = 0
let medalSearchRun = 0
const medalHeld = computed(() => Boolean(medalPilot.value && awardedMedals.value.some((row) => (
  row.user_id === medalPilot.value.id && row.medal === medalCode.value
))))
// LEGACY teams: every team as a switch; the pressed ones stood at the
// origins of BMRL (a card of their own, LEGACY after the tag). In name
// order, so a team stays where it is when pressed.
const legacyTeams = ref([])
const legacyBusy = ref({})
const legacyError = ref('')
async function loadLegacyTeams() {
  try {
    const teams = await api('/teams')
    legacyTeams.value = [...teams].sort((a, b) => a.name.localeCompare(b.name))
  } catch (err) {
    legacyError.value = err.message
  }
}
loadLegacyTeams()
async function toggleLegacy(team) {
  legacyBusy.value = { ...legacyBusy.value, [team.id]: true }
  legacyError.value = ''
  try {
    const result = await api(`/teams/${team.id}/legacy`, { method: 'PATCH', body: { is_legacy: !team.is_legacy } })
    legacyTeams.value = legacyTeams.value.map((item) => (item.id === result.id ? { ...item, is_legacy: result.is_legacy } : item))
  } catch (err) {
    legacyError.value = err.message
  } finally {
    legacyBusy.value = { ...legacyBusy.value, [team.id]: false }
  }
}

async function loadAwardedMedals() {
  try {
    awardedMedals.value = await api('/users/admin/medals')
  } catch (err) {
    medalError.value = err.message
  }
}
loadAwardedMedals()
function searchMedalPilots() {
  window.clearTimeout(medalSearchTimer)
  medalPilot.value = null
  medalNotice.value = ''
  const query = medalQuery.value.trim()
  medalSearched.value = false
  if (query.length < 2) {
    medalMatches.value = []
    return
  }
  medalSearchTimer = window.setTimeout(async () => {
    const run = ++medalSearchRun
    medalSearching.value = true
    try {
      const params = new URLSearchParams({ limit: '8', offset: '0', sort: 'rating_desc', rating_game: 'ACC', search_by: 'all', search: query })
      const page = await api(`/users/admin?${params}`)
      if (run === medalSearchRun) medalMatches.value = Array.isArray(page) ? page : []
    } catch (err) {
      if (run === medalSearchRun) medalError.value = err.message
    } finally {
      if (run === medalSearchRun) {
        medalSearching.value = false
        medalSearched.value = true
      }
    }
  }, 250)
}
function pickMedalPilot(user) {
  medalPilot.value = user
  medalMatches.value = []
  medalSearched.value = false
  medalQuery.value = user.nickname || user.login
}
async function awardMedal() {
  if (!medalPilot.value || medalHeld.value || medalSaving.value) return
  medalSaving.value = true
  medalError.value = ''
  medalNotice.value = ''
  try {
    const row = await api(`/users/${medalPilot.value.id}/medals`, { method: 'POST', body: { medal: medalCode.value } })
    awardedMedals.value = [row, ...awardedMedals.value]
    medalNotice.value = t('medals.admin.awarded')
  } catch (err) {
    medalError.value = err.message
  } finally {
    medalSaving.value = false
  }
}
async function revokeMedal(row) {
  if (!window.confirm(t('medals.admin.revokeConfirm', { medal: medalName(t, row.medal), pilot: row.nickname }))) return
  medalError.value = ''
  medalNotice.value = ''
  try {
    await api(`/users/${row.user_id}/medals/${row.id}`, { method: 'DELETE' })
    awardedMedals.value = awardedMedals.value.filter((item) => item.id !== row.id)
  } catch (err) {
    medalError.value = err.message
  }
}
const logoFiles = ref({ light: null, dark: null })
const logoSaving = ref({ light: false, dark: false })
const logoSaved = ref({ light: false, dark: false })
const logoCropper = ref(null)
const browserTitle = ref('BMRL - BeamMP Racing League')
const browserDescription = ref('')
const browserTitleSaving = ref(false)
const browserTitleSaved = ref(false)
const browserIconFile = ref(null)
const browserIconSaving = ref(false)
const browserIconSaved = ref(false)
const browserIconCropper = ref(null)
const defaultAvatarFile = ref(null)
const defaultAvatarSaving = ref(false)
const defaultAvatarSaved = ref(false)
const defaultAvatarCropper = ref(null)
const steamBlacklist = ref([])
const steamBlacklistForm = ref({ steam_id: '', reason: '' })
const steamBlacklistSaving = ref(false)
const steamBlacklistImporting = ref(false)
const steamBlacklistSaved = ref(false)
const steamBlacklistRowSaving = ref({})
const pilotRoles = ref([])
const pilotRoleForm = ref({ name: '', display_mode: 'text', border_color: '#2563eb', game: '' })
const pilotRoleImageFile = ref(null)
const pilotRoleImagePreview = ref('')
const pilotRoleCropper = ref(null)
const pilotRoleSaving = ref(false)
const pilotRoleDeleting = ref({})
const pilotRoleDialogUser = ref(null)
const pilotRoleSelection = ref([])
const pilotRoleAssignSaving = ref(false)
const pilotRoleEditDialog = ref(null)
const pilotRoleEditForm = ref({ name: '', display_mode: 'text', border_color: '#2563eb', game: '' })
const pilotRoleEditFile = ref(null)
const pilotRoleEditPreview = ref('')
const pilotRoleEditCropper = ref(null)
const pilotRoleEditSaving = ref(false)
const weatherImages = ref({
  clear_light_url: '', clear_dark_url: '',
  partly_cloudy_light_url: '', partly_cloudy_dark_url: '',
  overcast_light_url: '', overcast_dark_url: '',
  light_rain_light_url: '', light_rain_dark_url: '',
  heavy_rain_light_url: '', heavy_rain_dark_url: '',
  storm_light_url: '', storm_dark_url: ''
})
const weatherImageFiles = ref({})
const weatherImageSaving = ref({})
const weatherImageSaved = ref({})
const teamLiveryArchivesDownloading = ref(false)
const teamLiveryArchivesDownloaded = ref(false)
const collapsedAdminZones = ref({})
const section = computed(() => (ADMIN_SECTIONS.includes(route.params.section) ? route.params.section : ADMIN_SECTIONS[0]))
const dangerDialog = ref(null)
const dangerForm = ref({ confirmation: '', confirmation_repeat: '', password: '' })
const databaseDumpFile = ref(null)
const dangerSaving = ref(false)
const dangerResult = ref('')
const auditLogPanel = ref(null)
const userSearch = ref('')
const userSearchBy = ref('all')
const focusUserQuery = typeof route.query.focusUser === 'string' ? Number(route.query.focusUser) : 0
const focusUserId = ref(Number.isSafeInteger(focusUserQuery) && focusUserQuery > 0 ? focusUserQuery : null)
const returnPilotQuery = typeof route.query.returnPilotId === 'string' ? Number(route.query.returnPilotId) : 0
const returnPilotId = Number.isSafeInteger(returnPilotQuery) && returnPilotQuery > 0 ? returnPilotQuery : null
if (focusUserId.value) {
  userSearch.value = String(focusUserId.value)
  userSearchBy.value = 'id'
}
function returnToPilotCard() {
  if (returnPilotId) void router.push(`/pilots/${returnPilotId}`)
}
const userSort = ref('rating_desc')
const userRatingGame = ref('ACC')
const page = ref(1)
const pageSize = 25
const visibleUsers = computed(() => users.value)
const canEditFullAccount = computed(() => state.user?.is_system_admin === true)
function roleOptionsFor(user) {
  return canEditFullAccount.value || user?.role === 'admin'
    ? allRoles
    : allRoles.filter(role => role !== 'admin')
}
const teamOptions = computed(() => [{ id: null, name: t('adminUsers.noTeam'), abbreviation: '' }, ...teams.value])
const editableRoles = ['admin', 'moder', 'marshall', 'smm', 'pilot']
const editableStatuses = ['active', 'banned', 'timeout', 'unapproved']
const userSearchOptions = computed(() => [
  { value: 'all', label: t('adminUsers.searchAll') },
  { value: 'id', label: t('adminUsers.searchAccountId') },
  { value: 'login', label: t('adminUsers.searchLogin') },
  { value: 'email', label: t('adminUsers.searchEmail') },
  { value: 'name', label: t('adminUsers.searchName') },
  { value: 'nickname', label: t('adminUsers.searchNickname') },
  { value: 'pilot_number', label: t('adminUsers.searchPilotNumber') },
  { value: 'steam_id', label: t('adminUsers.searchSteamId') },
  { value: 'device_id', label: t('adminUsers.searchDeviceId') },
  { value: 'ip_id', label: t('adminUsers.searchIpId') },
  { value: 'device', label: t('adminUsers.searchDevice') },
  { value: 'team', label: t('adminUsers.searchTeam') },
  { value: 'country', label: t('adminUsers.searchCountry') },
  { value: 'role', label: t('adminUsers.searchRole') },
  { value: 'status', label: t('adminUsers.searchStatus') }
])
const hasNextPage = computed(() => users.value.length === pageSize)
const canUseDangerZone = computed(() => state.user?.is_system_admin === true)
const editCountries = computed(() => countryOptionsWithCurrent(state.locale, editForm.value.country || ''))
const weatherConditions = computed(() => [
  { key: 'clear', label: t('weather.clear') },
  { key: 'partly_cloudy', label: t('weather.partlyCloudy') },
  { key: 'overcast', label: t('weather.overcast') },
  { key: 'light_rain', label: t('weather.lightRain') },
  { key: 'heavy_rain', label: t('weather.heavyRain') },
  { key: 'storm', label: t('weather.storm') }
])
const dangerActions = {
  pilots: {
    endpoint: '/users/admin/delete-pilots',
    code: 'DELETE PILOTS',
    titleKey: 'adminUsers.deleteAllPilots',
    descriptionKey: 'adminUsers.deleteAllPilotsHint'
  },
  races: {
    endpoint: '/users/admin/delete-races',
    code: 'DELETE RACES',
    titleKey: 'adminUsers.deleteAllRaces',
    descriptionKey: 'adminUsers.deleteAllRacesHint'
  },
  backup: {
    endpoint: '/users/admin/backup',
    code: 'DOWNLOAD DATABASE BACKUP',
    titleKey: 'adminUsers.downloadDatabaseBackup',
    descriptionKey: 'adminUsers.downloadDatabaseBackupHint',
    kind: 'download'
  },
  restore: {
    endpoint: '/users/admin/restore-database',
    code: 'RESTORE DATABASE',
    titleKey: 'adminUsers.restoreDatabase',
    descriptionKey: 'adminUsers.restoreDatabaseHint',
    kind: 'restore',
    submitKey: 'adminUsers.restoreDatabase'
  },
  audit: {
    endpoint: '/audit/clear',
    code: 'CLEAR AUDIT LOGS',
    titleKey: 'adminUsers.auditClearTitle',
    descriptionKey: 'adminUsers.auditClearHint',
    resultKey: 'adminUsers.auditClearSuccess',
    submitKey: 'adminUsers.auditClear',
    kind: 'audit'
  }
}
const activeDangerAction = computed(() => (dangerDialog.value ? dangerActions[dangerDialog.value] : null))
const dangerFormValid = computed(() => {
  const action = activeDangerAction.value
  if (!action) return false
  return (
    dangerForm.value.confirmation.trim() === action.code &&
    dangerForm.value.confirmation_repeat.trim() === action.code &&
    dangerForm.value.password.length > 0 &&
    (action.kind !== 'restore' || Boolean(databaseDumpFile.value))
  )
})

function datetimeLocalValue(date) {
  return toDateTimeInput(date, adminZone.value)
}

function adminDateToIso(key, wall) {
  return dateTimeToIso(wall, adminZone.value, { original: adminDateOriginals.value[key] || undefined, choice: adminDateChoices.value[key] })
}

function adminDateError(err) {
  const message = String(err?.message || '')
  return message.startsWith('formTime.') ? t(message) : message
}

function defaultTimeoutUntil() {
  return datetimeLocalValue(new Date(Date.now() + 24 * 60 * 60 * 1000))
}

function timeoutMin() {
  return datetimeLocalValue(new Date(Date.now() + 60 * 1000))
}

function formatDateTime(value) {
  if (!value) return t('common.none')
  return formatDateTimeInZone(value, {
    dateStyle: 'short',
    timeStyle: 'short'
  })
}

function emptyDonationEntry() {
  return { name: '', amount: '', message: '' }
}

function normalizeDonationSettings(data = {}) {
  return {
    donation_url: data.donation_url || '',
    top_donations: (data.top_donations?.length ? data.top_donations : [emptyDonationEntry()]).map((item) => ({
      name: item.name || '',
      amount: item.amount || '',
      message: item.message || ''
    }))
  }
}

function licenseRange(tier) {
  return `${String(tier.min_rating).padStart(4, '0')}-${String(tier.max_rating).padStart(4, '0')}`
}

async function load() {
  try {
    const params = new URLSearchParams({
      limit: String(pageSize),
      offset: String((page.value - 1) * pageSize),
      sort: userSort.value,
      rating_game: userRatingGame.value,
      search_by: userSearchBy.value
    })
    if (userSearch.value.trim()) params.set('search', userSearch.value.trim())
    const [loadedUsers, teamConfig, loadedTeams, fanVoteConfig, loadedTwitchConfig, loadedDonationSettings, loadedLicenseSettings, loadedBrandingSettings, loadedSystemSettings, loadedWeatherImages, loadedSteamBlacklist, loadedPilotRoles] = await Promise.all([
      api(`/users/admin?${params.toString()}`),
      api('/teams/config'),
      api('/teams').catch(() => []),
      api('/races/fan-vote/config'),
      api('/twitch/config'),
      api('/app-settings/donations'),
      api('/app-settings/licenses'),
      api('/app-settings/branding'),
      api('/app-settings/system'),
      api('/app-settings/weather').catch(() => ({
        clear_light_url: '', clear_dark_url: '',
        partly_cloudy_light_url: '', partly_cloudy_dark_url: '',
        overcast_light_url: '', overcast_dark_url: '',
        light_rain_light_url: '', light_rain_dark_url: '',
        heavy_rain_light_url: '', heavy_rain_dark_url: '',
        storm_light_url: '', storm_dark_url: ''
      })),
      api('/users/admin/steam-blacklist'),
      api('/users/admin/pilot-roles').catch(() => [])
    ])
    users.value = loadedUsers
    teamLimit.value = teamConfig.member_limit
    teams.value = loadedTeams
    fanVoteDurationHours.value = fanVoteConfig.duration_hours
    twitchConfig.value = {
      fallback_video_url: loadedTwitchConfig.fallback_video_url || '',
      fallback_video_title: loadedTwitchConfig.fallback_video_title || ''
    }
    donationSettings.value = normalizeDonationSettings(loadedDonationSettings)
    licenseTiers.value = normalizeLicenseTiers(loadedLicenseSettings)
    setBrandingSettings(loadedBrandingSettings)
    browserTitle.value = brandingSettings.browser_title
    browserDescription.value = brandingSettings.browser_description
    systemSettings.value = {
      requests_per_user_per_minute: loadedSystemSettings.requests_per_user_per_minute,
      requests_per_ip_per_minute: loadedSystemSettings.requests_per_ip_per_minute ?? loadedSystemSettings.requests_per_user_per_minute,
      rating_change_coefficient: loadedSystemSettings.rating_change_coefficient,
      sr_per_race: loadedSystemSettings.sr_per_race,
      show_setups_section: loadedSystemSettings.show_setups_section !== false
    }
    weatherImages.value = loadedWeatherImages
    steamBlacklist.value = loadedSteamBlacklist
    pilotRoles.value = loadedPilotRoles
    if (focusUserId.value) {
      const focusedUser = loadedUsers.find((user) => user.id === focusUserId.value)
      if (focusedUser) {
        if (focusedUser.is_system_admin && !canEditFullAccount.value) openUserDetails(focusedUser)
        else openEditDialog(focusedUser)
        focusUserId.value = null
        const query = { ...route.query }
        delete query.focusUser
        void router.replace({ path: route.path, query })
      }
    }
  } catch (err) {
    error.value = err.message
  }
}

function resetUserPageAndLoad() {
  if (page.value === 1) {
    load()
    return
  }
  page.value = 1
}

async function saveTeamLimit() {
  teamLimitSaving.value = true
  settingsSaved.value = false
  error.value = ''
  try {
    const config = await api('/teams/config', {
      method: 'PATCH',
      body: { member_limit: Number(teamLimit.value) }
    })
    teamLimit.value = config.member_limit
    settingsSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    teamLimitSaving.value = false
  }
}

async function saveFanVoteConfig() {
  fanVoteSaving.value = true
  fanVoteSaved.value = false
  error.value = ''
  try {
    const config = await api('/races/fan-vote/config', {
      method: 'PATCH',
      body: { duration_hours: Number(fanVoteDurationHours.value) }
    })
    fanVoteDurationHours.value = config.duration_hours
    fanVoteSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    fanVoteSaving.value = false
  }
}

async function saveTwitchConfig() {
  twitchConfigSaving.value = true
  twitchConfigSaved.value = false
  error.value = ''
  try {
    const config = await api('/twitch/config', {
      method: 'PATCH',
      body: {
        fallback_video_url: twitchConfig.value.fallback_video_url.trim(),
        fallback_video_title: twitchConfig.value.fallback_video_title.trim()
      }
    })
    twitchConfig.value = {
      fallback_video_url: config.fallback_video_url || '',
      fallback_video_title: config.fallback_video_title || ''
    }
    twitchConfigSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    twitchConfigSaving.value = false
  }
}

function addDonationEntry() {
  if (donationSettings.value.top_donations.length >= 5) return
  donationSettings.value.top_donations = [...donationSettings.value.top_donations, emptyDonationEntry()]
}

function removeDonationEntry(index) {
  const nextItems = donationSettings.value.top_donations.filter((_, itemIndex) => itemIndex !== index)
  donationSettings.value.top_donations = nextItems.length ? nextItems : [emptyDonationEntry()]
}

async function saveDonationSettings() {
  donationSaving.value = true
  donationSaved.value = false
  error.value = ''
  try {
    const payload = {
      donation_url: donationSettings.value.donation_url.trim(),
      top_donations: donationSettings.value.top_donations
        .map((item) => ({
          name: item.name.trim(),
          amount: item.amount.trim(),
          message: item.message.trim()
        }))
        .filter((item) => item.name && item.amount)
    }
    donationSettings.value = normalizeDonationSettings(await api('/app-settings/donations', {
      method: 'PATCH',
      body: payload
    }))
    donationSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    donationSaving.value = false
  }
}

async function saveLicenseSettings() {
  licenseSaving.value = true
  licenseSaved.value = false
  error.value = ''
  try {
    licenseTiers.value = setLicenseTiers(await api('/app-settings/licenses', {
      method: 'PATCH',
      body: {
        tiers: licenseTiers.value.map((tier) => ({
          name: String(tier.name || '').trim(),
          color: tier.color
        }))
      }
    }))
    licenseSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    licenseSaving.value = false
  }
}

async function saveSystemSettings() {
  systemSettingsSaving.value = true
  systemSettingsSaved.value = false
  error.value = ''
  try {
    const saved = await api('/app-settings/system', {
      method: 'PATCH',
      body: {
        requests_per_user_per_minute: Number(systemSettings.value.requests_per_user_per_minute),
        requests_per_ip_per_minute: Number(systemSettings.value.requests_per_ip_per_minute),
        rating_change_coefficient: Number(systemSettings.value.rating_change_coefficient),
        sr_per_race: Number(systemSettings.value.sr_per_race),
        show_setups_section: Boolean(systemSettings.value.show_setups_section)
      }
    })
    systemSettings.value = saved
    systemSettingsSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    systemSettingsSaving.value = false
  }
}

async function loadSteamBlacklist() {
  steamBlacklist.value = await api('/users/admin/steam-blacklist')
}

async function addSteamBlacklistEntry() {
  const steamId = String(steamBlacklistForm.value.steam_id || '').trim()
  const reason = String(steamBlacklistForm.value.reason || '').trim()
  if (!/^\d+$/.test(steamId) || !reason) return
  steamBlacklistSaving.value = true
  steamBlacklistSaved.value = false
  error.value = ''
  try {
    const entry = await api('/users/admin/steam-blacklist', {
      method: 'POST',
      body: { steam_id: steamId, reason }
    })
    steamBlacklist.value = [entry, ...steamBlacklist.value.filter((item) => item.id !== entry.id)]
    steamBlacklistForm.value = { steam_id: '', reason: '' }
    steamBlacklistSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    steamBlacklistSaving.value = false
  }
}

async function saveSteamBlacklistEntry(entry) {
  const reason = String(entry.reason || '').trim()
  if (!/^\d+$/.test(String(entry.steam_id || '').trim()) || !reason) return
  steamBlacklistRowSaving.value = { ...steamBlacklistRowSaving.value, [entry.id]: true }
  error.value = ''
  try {
    const saved = await api(`/users/admin/steam-blacklist/${entry.id}`, {
      method: 'PATCH',
      body: { steam_id: String(entry.steam_id).trim(), reason }
    })
    steamBlacklist.value = steamBlacklist.value.map((item) => (item.id === saved.id ? saved : item))
    steamBlacklistSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    steamBlacklistRowSaving.value = { ...steamBlacklistRowSaving.value, [entry.id]: false }
  }
}

async function removeSteamBlacklistEntry(entry) {
  if (!window.confirm(t('adminUsers.steamBlacklistDeleteConfirm', { steamId: entry.steam_id }))) return
  error.value = ''
  try {
    await api(`/users/admin/steam-blacklist/${entry.id}`, { method: 'DELETE' })
    steamBlacklist.value = steamBlacklist.value.filter((item) => item.id !== entry.id)
  } catch (err) {
    error.value = err.message
  }
}

async function importSteamBlacklist(event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  if (!file) return
  steamBlacklistImporting.value = true
  steamBlacklistSaved.value = false
  error.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    const result = await api('/users/admin/steam-blacklist/import', { method: 'POST', body: formData })
    await loadSteamBlacklist()
    steamBlacklistSaved.value = true
    if (result.errors?.length) {
      error.value = t('adminUsers.steamBlacklistImportErrors', { count: result.errors.length })
    }
  } catch (err) {
    error.value = err.message
  } finally {
    steamBlacklistImporting.value = false
  }
}

function setLogoFile(theme, event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  logoSaved.value = { ...logoSaved.value, [theme]: false }
  if (!file) return
  if (isGifFile(file)) {
    logoFiles.value = { ...logoFiles.value, [theme]: file }
    return
  }
  closeLogoCropper()
  logoFiles.value = { ...logoFiles.value, [theme]: null }
  logoCropper.value = { theme, sourceUrl: URL.createObjectURL(file), error: '' }
}

async function saveLogo(theme, file) {
  logoSaving.value = { ...logoSaving.value, [theme]: true }
  logoSaved.value = { ...logoSaved.value, [theme]: false }
  error.value = ''
  try {
    // A logo that blends into its own theme's background never reaches the site
    // (a white wordmark once went up as the light logo and vanished there).
    const pixels = await readLogoPixels(file)
    if (pixels && !logoFitsTheme(pixels, theme)) {
      throw new Error(t('adminUsers.logoInvisible', { theme: t(theme === 'light' ? 'adminUsers.logoThemeLight' : 'adminUsers.logoThemeDark') }))
    }
    const formData = new FormData()
    formData.append('file', file)
    setBrandingSettings(await api(`/app-settings/branding/${theme}/upload`, {
      method: 'POST',
      body: formData
    }))
    logoFiles.value = { ...logoFiles.value, [theme]: null }
    logoSaved.value = { ...logoSaved.value, [theme]: true }
    return true
  } catch (err) {
    error.value = err.message
    if (logoCropper.value?.theme === theme) {
      logoCropper.value = { ...logoCropper.value, error: err.message }
    }
    return false
  } finally {
    logoSaving.value = { ...logoSaving.value, [theme]: false }
  }
}

async function uploadLogo(theme) {
  const file = logoFiles.value[theme]
  if (file) await saveLogo(theme, file)
}

async function uploadCroppedLogo(blob) {
  const theme = logoCropper.value?.theme
  if (!theme) return
  if (await saveLogo(theme, new File([blob], `${theme}-logo.webp`, { type: 'image/webp' }))) {
    closeLogoCropper()
  }
}

function closeLogoCropper() {
  if (!logoCropper.value || logoSaving.value[logoCropper.value.theme]) return
  URL.revokeObjectURL(logoCropper.value.sourceUrl)
  logoCropper.value = null
}

async function saveBrowserTitle() {
  browserTitleSaving.value = true
  browserTitleSaved.value = false
  error.value = ''
  try {
    const saved = await api('/app-settings/branding', {
      method: 'PATCH',
      body: {
        browser_title: String(browserTitle.value || '').trim(),
        browser_description: String(browserDescription.value || '').trim()
      }
    })
    setBrandingSettings(saved)
    browserTitle.value = brandingSettings.browser_title
    browserDescription.value = brandingSettings.browser_description
    browserTitleSaved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    browserTitleSaving.value = false
  }
}

function setBrowserIconFile(event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  browserIconSaved.value = false
  if (!file) return
  if (isGifFile(file)) {
    browserIconFile.value = file
    return
  }
  closeBrowserIconCropper()
  browserIconFile.value = null
  browserIconCropper.value = { sourceUrl: URL.createObjectURL(file), error: '' }
}

async function saveBrowserIcon(file) {
  browserIconSaving.value = true
  browserIconSaved.value = false
  error.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    setBrandingSettings(await api('/app-settings/branding/browser-icon/upload', {
      method: 'POST',
      body: formData
    }))
    browserIconFile.value = null
    browserIconSaved.value = true
    return true
  } catch (err) {
    error.value = err.message
    if (browserIconCropper.value) browserIconCropper.value = { ...browserIconCropper.value, error: err.message }
    return false
  } finally {
    browserIconSaving.value = false
  }
}

async function uploadBrowserIcon() {
  if (browserIconFile.value) await saveBrowserIcon(browserIconFile.value)
}

async function uploadCroppedBrowserIcon(blob) {
  if (await saveBrowserIcon(new File([blob], 'browser-icon.png', { type: 'image/png' }))) {
    closeBrowserIconCropper()
  }
}

function closeBrowserIconCropper() {
  if (!browserIconCropper.value || browserIconSaving.value) return
  URL.revokeObjectURL(browserIconCropper.value.sourceUrl)
  browserIconCropper.value = null
}

function setDefaultAvatarFile(event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  defaultAvatarSaved.value = false
  if (!file) return
  if (isGifFile(file)) {
    defaultAvatarFile.value = file
    return
  }
  closeDefaultAvatarCropper()
  defaultAvatarFile.value = null
  defaultAvatarCropper.value = { sourceUrl: URL.createObjectURL(file), error: '' }
}

async function saveDefaultAvatar(file) {
  defaultAvatarSaving.value = true
  defaultAvatarSaved.value = false
  error.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    setBrandingSettings(await api('/app-settings/branding/default-avatar/upload', {
      method: 'POST',
      body: formData
    }))
    defaultAvatarFile.value = null
    defaultAvatarSaved.value = true
    return true
  } catch (err) {
    error.value = err.message
    if (defaultAvatarCropper.value) defaultAvatarCropper.value = { ...defaultAvatarCropper.value, error: err.message }
    return false
  } finally {
    defaultAvatarSaving.value = false
  }
}

async function uploadDefaultAvatar() {
  if (defaultAvatarFile.value) await saveDefaultAvatar(defaultAvatarFile.value)
}

function setWeatherImageFile(condition, theme, event) {
  const fileKey = `${condition}_${theme}`
  const file = event.target.files?.[0] || null
  event.target.value = ''
  weatherImageSaved.value = { ...weatherImageSaved.value, [fileKey]: false }
  if (file) weatherImageFiles.value = { ...weatherImageFiles.value, [fileKey]: file }
}

async function uploadWeatherImage(condition, theme) {
  const fileKey = `${condition}_${theme}`
  const file = weatherImageFiles.value[fileKey]
  if (!file) return
  weatherImageSaving.value = { ...weatherImageSaving.value, [fileKey]: true }
  weatherImageSaved.value = { ...weatherImageSaved.value, [fileKey]: false }
  error.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    weatherImages.value = await api(`/app-settings/weather/${condition}/${theme}/upload`, {
      method: 'POST',
      body: formData
    })
    weatherImageFiles.value = { ...weatherImageFiles.value, [fileKey]: null }
    weatherImageSaved.value = { ...weatherImageSaved.value, [fileKey]: true }
  } catch (err) {
    error.value = err.message
  } finally {
    weatherImageSaving.value = { ...weatherImageSaving.value, [fileKey]: false }
  }
}

async function uploadCroppedDefaultAvatar(blob) {
  if (await saveDefaultAvatar(new File([blob], 'default-avatar.webp', { type: 'image/webp' }))) {
    closeDefaultAvatarCropper()
  }
}

function closeDefaultAvatarCropper() {
  if (!defaultAvatarCropper.value || defaultAvatarSaving.value) return
  URL.revokeObjectURL(defaultAvatarCropper.value.sourceUrl)
  defaultAvatarCropper.value = null
}

function openDangerDialog(type) {
  dangerDialog.value = type
  dangerForm.value = { confirmation: '', confirmation_repeat: '', password: '' }
  databaseDumpFile.value = null
  dangerResult.value = ''
}

function closeDangerDialog() {
  if (dangerSaving.value) return
  dangerDialog.value = null
  dangerForm.value = { confirmation: '', confirmation_repeat: '', password: '' }
  databaseDumpFile.value = null
}

function setDatabaseDumpFile(event) {
  databaseDumpFile.value = event.target.files?.[0] || null
}

async function runDangerAction() {
  const action = activeDangerAction.value
  if (!action || !dangerFormValid.value) return
  dangerSaving.value = true
  error.value = ''
  dangerResult.value = ''
  try {
    const confirmation = {
      confirmation: dangerForm.value.confirmation,
      confirmation_repeat: dangerForm.value.confirmation_repeat,
      password: dangerForm.value.password
    }
    if (action.kind === 'download') {
      const blob = await apiDownload(action.endpoint, { method: 'POST', body: confirmation })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `bmrl-database-${new Date().toISOString().replace(/[:.]/g, '-')}.dump`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      dangerResult.value = t('adminUsers.backupDownloaded')
    } else if (action.kind === 'restore') {
      const body = new FormData()
      body.append('confirmation', confirmation.confirmation)
      body.append('confirmation_repeat', confirmation.confirmation_repeat)
      body.append('password', confirmation.password)
      body.append('file', databaseDumpFile.value)
      await api(action.endpoint, { method: 'POST', body })
      dangerResult.value = t('adminUsers.restoreDatabaseSuccess')
    } else {
      const result = await api(action.endpoint, { method: 'POST', body: confirmation })
      dangerResult.value = action.resultKey
        ? t(action.resultKey, { count: result?.deleted ?? 0 })
        : t('adminUsers.deletedCount', { count: result?.deleted ?? 0 })
    }
    dangerDialog.value = null
    dangerForm.value = { confirmation: '', confirmation_repeat: '', password: '' }
    databaseDumpFile.value = null
    if (action.kind === 'audit') {
      await auditLogPanel.value?.load()
    } else if (action.kind === 'restore') {
      window.setTimeout(() => window.location.reload(), 1200)
    } else if (action.kind !== 'download') {
      await load()
    }
  } catch (err) {
    error.value = err.message
  } finally {
    dangerSaving.value = false
  }
}

async function downloadTeamLiveryArchives() {
  if (teamLiveryArchivesDownloading.value) return
  teamLiveryArchivesDownloading.value = true
  teamLiveryArchivesDownloaded.value = false
  error.value = ''
  try {
    const blob = await apiDownload('/users/admin/team-livery-archives')
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `bmrl-team-liveries-${new Date().toISOString().slice(0, 10)}.zip`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
    teamLiveryArchivesDownloaded.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    teamLiveryArchivesDownloading.value = false
  }
}

async function chooseRole(user, role) {
  if (user.role === role) return
  const previousRole = user.role
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    user.role = role
    const updatedUser = await api(`/users/${user.id}/role`, { method: 'PATCH', body: { role } })
    mergeAdminUserSnapshot(user, updatedUser)
  } catch (err) {
    user.role = previousRole
    error.value = err.message
  } finally {
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

async function ban(user) {
  if (user.is_system_admin || user.role === 'admin') return
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    const updatedUser = await api(`/users/${user.id}/ban`, { method: 'POST' })
    mergeAdminUserSnapshot(user, updatedUser)
    await load()
  } catch (err) {
    error.value = err.message
  } finally {
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

async function unban(user) {
  if (user.is_system_admin) return
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    const updatedUser = await api(`/users/${user.id}/unban`, { method: 'POST' })
    mergeAdminUserSnapshot(user, updatedUser)
    await load()
  } catch (err) {
    error.value = err.message
  } finally {
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

function openTimeoutDialog(user) {
  if (user.is_system_admin || user.role === 'admin') return
  timeoutDialogUser.value = user
  adminZone.value = activeTimeZone()
  adminDateOriginals.value = { timeout_until: user.timeout_end || null }
  adminDateChoices.value = {}
  timeoutUntil.value = user.timeout_end ? datetimeLocalValue(user.timeout_end) : defaultTimeoutUntil()
}

function closeTimeoutDialog() {
  if (timeoutSaving.value) return
  timeoutDialogUser.value = null
  timeoutUntil.value = ''
}

function openEditDialog(user) {
  if (user.is_system_admin && !canEditFullAccount.value) return
  editDialogUser.value = user
  const gameRatings = Object.fromEntries(gameOptions(t).map((option) => [
    option.value,
    Number(user.game_ratings?.[option.value]?.rating ?? user.rating ?? 1000)
  ]))
  adminZone.value = activeTimeZone()
  adminDateOriginals.value = { ban_end: user.ban_end || null, timeout_end: user.timeout_end || null }
  adminDateChoices.value = {}
  editForm.value = {
    login: user.login || '',
    steam_id: user.steam_id || '',
    email: user.email || '',
    first_name: user.first_name || '',
    last_name: user.last_name || '',
    nickname: user.nickname || '',
    pilot_number: formatPilotNumber(user.pilot_number),
    country: user.country || '',
    discord: user.discord || '',
    games: user.games?.length ? [...user.games] : ['ACC'],
    sr: Number(user.sr ?? 5),
    rating: Number(user.rating ?? 1000),
    rating_race_count: Number(user.rating_race_count ?? 0),
    game_rating_race_counts: Object.fromEntries(gameOptions(t).map((option) => [
      option.value,
      Number(user.game_ratings?.[option.value]?.race_count ?? 0)
    ])),
    game_ratings: gameRatings,
    favorite_car: user.favorite_car || '',
    avatar_color: user.avatar_color || '#2563eb',
    show_pilot_roles: user.show_pilot_roles !== false,
    exclude_from_rer: user.exclude_from_rer === true,
    role: user.role || 'pilot',
    status: user.status || 'active',
    team_id: user.team_id ?? null,
    ban_end: user.ban_end ? toDateTimeInput(user.ban_end, adminZone.value) : '',
    timeout_end: user.timeout_end ? toDateTimeInput(user.timeout_end, adminZone.value) : '',
    password: ''
  }
  editAvatarFile.value = null
}

function closeEditDialog() {
  if (editSaving.value || editAvatarSaving.value) return
  editDialogUser.value = null
  editAvatarViewerOpen.value = false
  editAvatarFile.value = null
}

function setEditAvatarFile(event) {
  editAvatarFile.value = event.target.files?.[0] || null
}

function updateUserInList(updatedUser) {
  users.value = users.value.map((item) => (item.id === updatedUser.id ? updatedUser : item))
  if (updatedUser.id === state.user?.id) {
    setSession(state.token, updatedUser)
  }
}

function mergeAdminUserSnapshot(user, changes) {
  if (!user || !changes) return
  const updatedUser = { ...user, ...changes }
  updateUserInList(updatedUser)
  if (detailDialogUser.value?.id === user.id) detailDialogUser.value = updatedUser
  if (timeoutDialogUser.value?.id === user.id) timeoutDialogUser.value = updatedUser
}

async function saveUserProfile() {
  if (!editDialogUser.value) return
  editSaving.value = true
  error.value = ''
  try {
    const body = {
      login: editForm.value.login,
      email: editForm.value.email,
      first_name: editForm.value.first_name,
      last_name: editForm.value.last_name,
      nickname: editForm.value.nickname,
      pilot_number: Number(editForm.value.pilot_number),
      country: editForm.value.country || null,
      discord: editForm.value.discord || null,
      games: editForm.value.games,
      favorite_car: editForm.value.favorite_car || null,
      avatar_color: editForm.value.avatar_color,
      show_pilot_roles: editForm.value.show_pilot_roles,
      exclude_from_rer: editForm.value.exclude_from_rer,
      sr: Number(editForm.value.sr),
      rating: Number(editForm.value.rating),
      game_ratings: Object.fromEntries(Object.entries(editForm.value.game_ratings || {}).map(([game, rating]) => [game, Number(rating)]))
    }
    if (canEditFullAccount.value) {
      Object.assign(body, {
        role: editForm.value.role,
        status: editForm.value.status,
        steam_id: editForm.value.steam_id,
        team_id: editForm.value.team_id ? Number(editForm.value.team_id) : null,
        ban_end: adminDateToIso('ban_end', editForm.value.ban_end),
        timeout_end: adminDateToIso('timeout_end', editForm.value.timeout_end),
        rating_race_count: Number(editForm.value.rating_race_count),
        game_rating_race_counts: Object.fromEntries(Object.entries(editForm.value.game_rating_race_counts || {}).map(([game, count]) => [game, Number(count)]))
      })
      if (editForm.value.password) body.password = editForm.value.password
    }
    const updatedUser = await api(`/users/${editDialogUser.value.id}`, {
      method: 'PATCH',
      body
    })
    // The profile endpoint intentionally returns the regular private view;
    // preserve administrator-only metadata already loaded in the details card
    // (device marker, linked accounts, moderation flags) while applying the
    // updated editable fields.
    const mergedUser = { ...editDialogUser.value, ...updatedUser }
    if (canEditFullAccount.value) mergedUser.steam_id = editForm.value.steam_id
    updateUserInList(mergedUser)
    editDialogUser.value = mergedUser
    adminDateOriginals.value = { ban_end: mergedUser.ban_end || null, timeout_end: mergedUser.timeout_end || null }
    adminDateChoices.value = {}
  } catch (err) {
    error.value = adminDateError(err)
  } finally {
    editSaving.value = false
  }
}

async function uploadEditAvatar() {
  if (!editDialogUser.value || editDialogUser.value.is_system_admin || !editAvatarFile.value) return
  editAvatarSaving.value = true
  error.value = ''
  try {
    const payload = new FormData()
    payload.append('file', editAvatarFile.value)
    const updatedUser = await api(`/users/${editDialogUser.value.id}/avatar`, {
      method: 'POST',
      body: payload
    })
    const mergedUser = { ...editDialogUser.value, ...updatedUser }
    updateUserInList(mergedUser)
    editDialogUser.value = mergedUser
    editAvatarFile.value = null
  } catch (err) {
    error.value = err.message
  } finally {
    editAvatarSaving.value = false
  }
}

async function issueTimeout() {
  const user = timeoutDialogUser.value
  if (!user) return
  let timeoutEnd
  try {
    timeoutEnd = new Date(adminDateToIso('timeout_until', timeoutUntil.value) || Number.NaN)
  } catch (err) {
    error.value = adminDateError(err)
    return
  }
  if (Number.isNaN(timeoutEnd.getTime()) || timeoutEnd <= new Date()) {
    error.value = t('adminUsers.timeoutInvalid')
    return
  }
  timeoutSaving.value = true
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    const updatedUser = await api(`/users/${user.id}/timeout`, { method: 'POST', body: { timeout_end: timeoutEnd.toISOString() } })
    mergeAdminUserSnapshot(user, updatedUser)
    await load()
    timeoutDialogUser.value = null
    timeoutUntil.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    timeoutSaving.value = false
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

async function endTimeout(user) {
  if (user.is_system_admin || user.status !== 'timeout') return
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    const updatedUser = await api(`/users/${user.id}/timeout`, { method: 'DELETE' })
    mergeAdminUserSnapshot(user, updatedUser)
    await load()
  } catch (err) {
    error.value = err.message
  } finally {
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

async function deleteAccount(user) {
  if (user.is_system_admin || user.id === state.user?.id) return
  if (!window.confirm(t('adminUsers.deleteConfirm', { login: user.login }))) return
  busyUsers.value = { ...busyUsers.value, [user.id]: true }
  try {
    await api(`/users/${user.id}`, { method: 'DELETE' })
    users.value = users.value.filter((item) => item.id !== user.id)
    if (detailDialogUser.value?.id === user.id) detailDialogUser.value = null
  } catch (err) {
    error.value = err.message
  } finally {
    busyUsers.value = { ...busyUsers.value, [user.id]: false }
  }
}

onMounted(load)
onBeforeUnmount(() => {
  closeLogoCropper()
  closeBrowserIconCropper()
  closeDefaultAvatarCropper()
  closePilotRoleCropper()
  revokePilotRolePreview()
  closePilotRoleEditCropper()
  revokePilotRoleEditPreview()
})

function isAdminZoneCollapsed(key) {
  return collapsedAdminZones.value[key] === true
}

function openUserDetails(user) {
  detailDialogUser.value = user
}

function closeUserDetails() {
  detailDialogUser.value = null
}

function editUserFromDetails() {
  const user = detailDialogUser.value
  if (!user || (user.is_system_admin && !canEditFullAccount.value)) return
  closeUserDetails()
  openEditDialog(user)
}

function editRolesFromDetails() {
  const user = detailDialogUser.value
  if (!user || user.is_system_admin) return
  closeUserDetails()
  openPilotRoleDialog(user)
}

function detailValue(value) {
  if (Array.isArray(value)) return value.length ? value.join(', ') : t('common.none')
  if (value === null || value === undefined || value === '') return t('common.none')
  return String(value)
}

function hasSharedAccountSignal(user) {
  return Number(user?.same_device_account_count || 1) > 1 || Number(user?.same_ip_account_count || 1) > 1
}

function sharedAccountTooltip(user) {
  const parts = []
  if (Number(user?.same_device_account_count || 1) > 1) {
    parts.push(t('adminUsers.sameDeviceTooltip', { logins: user.same_device_logins?.join(', ') || t('common.none') }))
  }
  if (Number(user?.same_ip_account_count || 1) > 1) {
    parts.push(t('adminUsers.sameIpTooltip', { logins: user.same_ip_logins?.join(', ') || t('common.none') }))
  }
  return parts.join(' · ')
}

async function openRelatedAccounts(user) {
  const deviceId = String(user?.device_id || '').trim()
  const ipId = String(user?.ip_id || '').trim()
  if (!deviceId && !ipId) return

  const requestId = ++relatedAccountsRequestId
  relatedAccountsDialog.value = {
    sourceUser: user,
    hasDeviceId: Boolean(deviceId),
    hasIpId: Boolean(ipId),
    deviceMatches: [],
    ipMatches: []
  }
  relatedAccountsLoading.value = true
  relatedAccountsError.value = ''

  const uniqueOtherAccounts = (matches) => [...new Map(matches
    .filter((account) => account.id !== user.id)
    .map((account) => [account.id, account])).values()]
  const findMatches = async (searchBy, search) => {
    if (!search) return { matches: [], failed: false }
    try {
      return { matches: uniqueOtherAccounts(await fetchAllAdminUserMatches(api, searchBy, search)), failed: false }
    } catch {
      return { matches: [], failed: true }
    }
  }

  try {
    const [device, ip] = await Promise.all([
      findMatches('device_id', deviceId),
      findMatches('ip_id', ipId)
    ])
    if (requestId !== relatedAccountsRequestId) return
    relatedAccountsDialog.value = {
      ...relatedAccountsDialog.value,
      deviceMatches: device.matches,
      ipMatches: ip.matches
    }
    if (device.failed || ip.failed) relatedAccountsError.value = t('adminUsers.relatedLookupFailed')
  } finally {
    if (requestId === relatedAccountsRequestId) relatedAccountsLoading.value = false
  }
}

function closeRelatedAccounts() {
  relatedAccountsRequestId += 1
  relatedAccountsDialog.value = null
  relatedAccountsLoading.value = false
  relatedAccountsError.value = ''
}

function openRelatedUserCard(user) {
  closeRelatedAccounts()
  detailDialogUser.value = user
}

function searchFromDetail(item) {
  const searchBy = item?.searchBy
  const search = String(item?.searchValue ?? '').trim()
  if (!searchBy || !search) return
  const alreadyFiltered = userSearchBy.value === searchBy && userSearch.value.trim() === search
  detailDialogUser.value = null
  userSearchBy.value = searchBy
  userSearch.value = search
  if (alreadyFiltered && page.value === 1) load()
  else if (alreadyFiltered) page.value = 1
}

function detailRows(user) {
  if (!user) return []
  const ratings = Object.entries(user.game_ratings || {})
    .map(([game, value]) => `${game}: ${value?.rating ?? t('common.none')} (${value?.race_count ?? 0})`)
    .join(' · ')
  const linkedLogins = user.same_device_logins || []
  const linkedIpLogins = user.same_ip_logins || []
  return [
    { label: t('adminUsers.accountId'), value: user.id, searchBy: 'id', searchValue: user.id },
    { label: t('fields.login'), value: user.login, searchBy: 'login', searchValue: user.login },
    { label: t('fields.email'), value: user.email, searchBy: 'email', searchValue: user.email },
    { label: t('fields.firstName'), value: user.first_name, searchBy: 'name', searchValue: user.first_name },
    { label: t('fields.lastName'), value: user.last_name, searchBy: 'name', searchValue: user.last_name },
    { label: t('fields.nickname'), value: user.nickname, searchBy: 'nickname', searchValue: user.nickname },
    { label: t('fields.pilotNumber'), value: `#${formatPilotNumber(user.pilot_number)}`, searchBy: 'pilot_number', searchValue: user.pilot_number },
    { label: t('fields.country'), value: user.country, searchBy: 'country', searchValue: user.country },
    { label: t('fields.discord'), value: user.discord },
    { label: t('common.role'), value: roleLabel(t, user.role), searchBy: 'role', searchValue: user.role },
    { label: t('common.status'), value: statusLabel(t, user.status), searchBy: 'status', searchValue: user.status },
    { label: t('adminUsers.systemAdmin'), value: user.is_system_admin ? t('common.yes') : t('common.no') },
    { label: t('fields.games'), value: user.games },
    { label: t('adminUsers.teamId'), value: user.team_id },
    { label: t('fields.team'), value: teamShortName(user.team_name, user.team_abbreviation), searchBy: 'team', searchValue: user.team_name || user.team_abbreviation },
    { label: t('fields.sr'), value: user.sr },
    { label: t('fields.rating'), value: formatRating(user.rating) },
    { label: t('adminUsers.simulatorRatings'), value: ratings },
    { label: t('fields.ratingRaces'), value: user.rating_race_count },
    { label: t('profile.favoriteCar'), value: user.favorite_car },
    { label: t('adminUsers.avatarColor'), value: user.avatar_color },
    { label: t('adminUsers.rolesVisible'), value: user.show_pilot_roles ? t('common.yes') : t('common.no') },
    { label: t('adminUsers.excludeFromRer'), value: user.exclude_from_rer ? t('common.yes') : t('common.no') },
    { label: t('fields.joinedAt'), value: formatDateTime(user.created_at) },
    { label: t('profile.updatedAt'), value: formatDateTime(user.updated_at) },
    { label: t('adminUsers.steamBlacklistSteamId'), value: user.steam_id, searchBy: 'steam_id', searchValue: user.steam_id },
    { label: t('adminUsers.device'), value: user.device_label, searchBy: 'device', searchValue: user.device_label },
    { label: t('adminUsers.deviceId'), value: user.device_id, searchBy: 'device_id', searchValue: user.device_id },
    { label: t('adminUsers.linkedAccounts'), value: linkedLogins.length ? `${user.same_device_account_count || linkedLogins.length + 1}: ${linkedLogins.join(', ')}` : t('common.none') },
    { label: t('adminUsers.ipId'), value: user.ip_id, searchBy: 'ip_id', searchValue: user.ip_id },
    { label: t('adminUsers.sharedIpAccounts'), value: linkedIpLogins.length ? `${user.same_ip_account_count || linkedIpLogins.length + 1}: ${linkedIpLogins.join(', ')}` : t('common.none') },
    { label: t('profile.banEnd'), value: formatDateTime(user.ban_end) },
    { label: t('profile.timeoutStart'), value: formatDateTime(user.timeout_start) },
    { label: t('profile.timeoutEnd'), value: formatDateTime(user.timeout_end) },
    { label: t('profile.pendingChanges'), value: user.pending_profile_changes ? JSON.stringify(user.pending_profile_changes) : t('common.none') }
  ]
}

function setPilotRoleFile(event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    error.value = t('adminUsers.chooseImageFile')
    return
  }
  closePilotRoleCropper()
  pilotRoleImageFile.value = null
  revokePilotRolePreview()
  pilotRoleCropper.value = { sourceUrl: URL.createObjectURL(file), error: '' }
}

function revokePilotRolePreview() {
  if (pilotRoleImagePreview.value) URL.revokeObjectURL(pilotRoleImagePreview.value)
  pilotRoleImagePreview.value = ''
}

function uploadCroppedPilotRole(blob) {
  revokePilotRolePreview()
  pilotRoleImageFile.value = new File([blob], 'pilot-role.webp', { type: 'image/webp' })
  pilotRoleImagePreview.value = URL.createObjectURL(pilotRoleImageFile.value)
  closePilotRoleCropper()
}

function closePilotRoleCropper() {
  if (!pilotRoleCropper.value || pilotRoleSaving.value) return
  URL.revokeObjectURL(pilotRoleCropper.value.sourceUrl)
  pilotRoleCropper.value = null
}

function setPilotRoleEditFile(event) {
  const file = event.target.files?.[0] || null
  event.target.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    error.value = t('adminUsers.chooseImageFile')
    return
  }
  closePilotRoleEditCropper()
  pilotRoleEditFile.value = null
  revokePilotRoleEditPreview()
  pilotRoleEditCropper.value = { sourceUrl: URL.createObjectURL(file), error: '' }
}

function revokePilotRoleEditPreview() {
  if (pilotRoleEditPreview.value) URL.revokeObjectURL(pilotRoleEditPreview.value)
  pilotRoleEditPreview.value = ''
}

function uploadCroppedPilotRoleEdit(blob) {
  revokePilotRoleEditPreview()
  pilotRoleEditFile.value = new File([blob], 'pilot-role.webp', { type: 'image/webp' })
  pilotRoleEditPreview.value = URL.createObjectURL(pilotRoleEditFile.value)
  closePilotRoleEditCropper()
}

function closePilotRoleEditCropper() {
  if (!pilotRoleEditCropper.value || pilotRoleEditSaving.value) return
  URL.revokeObjectURL(pilotRoleEditCropper.value.sourceUrl)
  pilotRoleEditCropper.value = null
}

function pilotRoleModeLabel(mode) {
  return {
    text: t('adminUsers.roleTextMode'),
    text_image: t('adminUsers.roleTextImageMode'),
    image: t('adminUsers.roleImageMode')
  }[mode] || t('adminUsers.roleTextMode')
}

/** What an unset game means for a role of this name: a title has a simulator of its own, any other role needs none. */
function roleGameDefault(name) {
  const game = titleGame({ name })
  return game ? t('adminUsers.roleGameDefault', { game }) : t('adminUsers.roleGameNone')
}

async function createPilotRole() {
  const name = String(pilotRoleForm.value.name || '').trim()
  if (!name) return
  const displayMode = pilotRoleForm.value.display_mode || 'text'
  if (displayMode !== 'text' && !pilotRoleImageFile.value) {
    error.value = t(displayMode === 'image' ? 'adminUsers.roleNeedImage' : 'adminUsers.roleNeedTextImage')
    return
  }
  pilotRoleSaving.value = true
  error.value = ''
  try {
    let role = await api('/users/admin/pilot-roles', {
      method: 'POST',
      body: {
        name,
        display_mode: displayMode,
        border_color: pilotRoleForm.value.border_color || '#2563eb',
        game: pilotRoleForm.value.game || null
      }
    })
    if (pilotRoleImageFile.value && displayMode !== 'text') {
      const body = new FormData()
      body.append('file', pilotRoleImageFile.value, pilotRoleImageFile.value.name)
      role = await api(`/users/admin/pilot-roles/${role.id}/image`, { method: 'POST', body })
    }
    pilotRoles.value = [...pilotRoles.value.filter((item) => item.id !== role.id), role].sort((left, right) => left.name.localeCompare(right.name))
    pilotRoleForm.value = { name: '', display_mode: 'text', border_color: '#2563eb', game: '' }
    pilotRoleImageFile.value = null
    revokePilotRolePreview()
  } catch (err) {
    error.value = err.message
  } finally {
    pilotRoleSaving.value = false
  }
}

function openPilotRoleEditor(role) {
  pilotRoleEditDialog.value = role
  pilotRoleEditForm.value = {
    name: role.name || '',
    display_mode: role.display_mode || (role.image_url ? 'text_image' : 'text'),
    border_color: role.border_color || '#2563eb',
    game: role.game || ''
  }
  pilotRoleEditFile.value = null
  revokePilotRoleEditPreview()
}

function closePilotRoleEditor() {
  if (pilotRoleEditSaving.value) return
  closePilotRoleEditCropper()
  revokePilotRoleEditPreview()
  pilotRoleEditFile.value = null
  pilotRoleEditDialog.value = null
}

function replaceRoleInUserLists(updatedRole) {
  users.value = users.value.map((user) => ({
    ...user,
    pilot_roles: (user.pilot_roles || []).map((role) => role.id === updatedRole.id ? { ...role, ...updatedRole } : role)
  }))
  if (detailDialogUser.value?.pilot_roles) {
    detailDialogUser.value = {
      ...detailDialogUser.value,
      pilot_roles: detailDialogUser.value.pilot_roles.map((role) => role.id === updatedRole.id ? { ...role, ...updatedRole } : role)
    }
  }
  if (pilotRoleDialogUser.value?.pilot_roles) {
    pilotRoleDialogUser.value = {
      ...pilotRoleDialogUser.value,
      pilot_roles: pilotRoleDialogUser.value.pilot_roles.map((role) => role.id === updatedRole.id ? { ...role, ...updatedRole } : role)
    }
  }
}

async function savePilotRoleEdit() {
  const role = pilotRoleEditDialog.value
  if (!role) return
  const name = String(pilotRoleEditForm.value.name || '').trim()
  if (!name) return
  const displayMode = pilotRoleEditForm.value.display_mode || 'text'
  if (displayMode !== 'text' && !role.image_url && !pilotRoleEditFile.value) {
    error.value = t('adminUsers.roleImageRequired')
    return
  }
  pilotRoleEditSaving.value = true
  error.value = ''
  try {
    let updatedRole = await api(`/users/admin/pilot-roles/${role.id}`, {
      method: 'PATCH',
      body: {
        name,
        display_mode: displayMode,
        border_color: pilotRoleEditForm.value.border_color || '#2563eb',
        game: pilotRoleEditForm.value.game || null
      }
    })
    if (pilotRoleEditFile.value && displayMode !== 'text') {
      const body = new FormData()
      body.append('file', pilotRoleEditFile.value, pilotRoleEditFile.value.name)
      updatedRole = await api(`/users/admin/pilot-roles/${role.id}/image`, { method: 'POST', body })
    }
    pilotRoles.value = pilotRoles.value
      .map((item) => item.id === updatedRole.id ? { ...item, ...updatedRole } : item)
      .sort((left, right) => left.name.localeCompare(right.name))
    replaceRoleInUserLists(updatedRole)
    pilotRoleEditSaving.value = false
    closePilotRoleEditor()
  } catch (err) {
    error.value = err.message
  } finally {
    pilotRoleEditSaving.value = false
  }
}

async function deletePilotRole(role) {
  if (!window.confirm(t('adminUsers.deleteRoleConfirm', { name: role.name }))) return
  pilotRoleDeleting.value = { ...pilotRoleDeleting.value, [role.id]: true }
  try {
    await api(`/users/admin/pilot-roles/${role.id}`, { method: 'DELETE' })
    pilotRoles.value = pilotRoles.value.filter((item) => item.id !== role.id)
    users.value = users.value.map((user) => ({ ...user, pilot_roles: (user.pilot_roles || []).filter((item) => item.id !== role.id) }))
  } catch (err) {
    error.value = err.message
  } finally {
    pilotRoleDeleting.value = { ...pilotRoleDeleting.value, [role.id]: false }
  }
}

function openPilotRoleDialog(user) {
  pilotRoleDialogUser.value = user
  pilotRoleSelection.value = (user.pilot_roles || []).map((role) => role.id)
}

function closePilotRoleDialog() {
  if (pilotRoleAssignSaving.value) return
  pilotRoleDialogUser.value = null
  pilotRoleSelection.value = []
}

function togglePilotRole(roleId) {
  const id = Number(roleId)
  pilotRoleSelection.value = pilotRoleSelection.value.includes(id)
    ? pilotRoleSelection.value.filter((item) => item !== id)
    : [...pilotRoleSelection.value, id]
}

async function savePilotRoles() {
  if (!pilotRoleDialogUser.value) return
  pilotRoleAssignSaving.value = true
  try {
    const updated = await api(`/users/${pilotRoleDialogUser.value.id}/pilot-roles`, {
      method: 'PUT',
      body: { role_ids: pilotRoleSelection.value }
    })
    const mergedUser = { ...pilotRoleDialogUser.value, ...updated }
    updateUserInList(mergedUser)
    pilotRoleDialogUser.value = mergedUser
  } catch (err) {
    error.value = err.message
  } finally {
    pilotRoleAssignSaving.value = false
  }
}

function toggleAdminZone(key) {
  collapsedAdminZones.value = {
    ...collapsedAdminZones.value,
    [key]: !isAdminZoneCollapsed(key)
  }
}
watch(page, load)
watch([userSearch, userSearchBy, userSort, userRatingGame], resetUserPageAndLoad)
watch(() => pilotRoleForm.value.display_mode, (mode) => {
  if (mode === 'text') {
    pilotRoleImageFile.value = null
    revokePilotRolePreview()
    closePilotRoleCropper()
  }
})
watch(() => pilotRoleEditForm.value.display_mode, (mode) => {
  if (mode === 'text') {
    pilotRoleEditFile.value = null
    revokePilotRoleEditPreview()
    closePilotRoleEditCropper()
  }
})
</script>

<template>
  <section class="section admin-users-page">
    <div class="section-header">
      <h1>{{ t('nav.admin') }}</h1>
    </div>
    <p v-if="error" class="error">{{ error }}</p>
    <div class="admin-layout">
      <AdminNav :section="section" />
      <div class="admin-layout__content">
        <div v-show="section === 'users'" class="admin-section">
          <div class="admin-users-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('users') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.usersTitle') }}</h2>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('users')" :aria-label="isAdminZoneCollapsed('users') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('users') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('users')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="pilot-inline-controls admin-users-controls">
              <input v-model="userSearch" type="search" :placeholder="t('common.search')" />
              <select v-model="userSearchBy" :aria-label="t('adminUsers.searchBy')">
                <option v-for="option in userSearchOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
              <select v-model="userSort" :aria-label="t('common.sort')">
                <option value="rating_desc">{{ t('sort.ratingDesc') }}</option>
                <option value="rating_asc">{{ t('sort.ratingAsc') }}</option>
                <option value="sr_desc">{{ t('sort.srDesc') }}</option>
                <option value="sr_asc">{{ t('sort.srAsc') }}</option>
                <option value="alpha_asc">{{ t('sort.alphaAsc') }}</option>
                <option value="alpha_desc">{{ t('sort.alphaDesc') }}</option>
              </select>
              <select v-model="userRatingGame" :aria-label="t('fields.game')">
                <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </div>
            <table class="admin-users-table">
              <thead>
                <tr>
                  <th>{{ t('fields.user') }}</th>
                  <th>{{ t('common.role') }}</th>
                  <th>{{ t('common.status') }}</th>
                  <th>{{ t('common.actions') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="user in visibleUsers" :key="user.id" :class="{ 'has-device-match': hasSharedAccountSignal(user) }">
                  <td>
                    <div class="admin-user-cell">
                      <UserAvatar mini :src="user.avatar_url" :color="user.avatar_color" :label="user.login" />
                      <div class="admin-user-info">
                        <span class="user-name-line">
                          <strong>{{ user.login }}</strong>
                          <PilotRoles :roles="user.pilot_roles" />
                          <LicenseBadge :user="user" :game="userRatingGame" />
                        </span>
                        <span>#{{ formatPilotNumber(user.pilot_number) }} · RER {{ formatRating(ratingForGame(user, userRatingGame)) }} · {{ teamShortName(user.team_name, user.team_abbreviation) }}</span>
                        <span
                          v-if="user.device_label || user.same_device_account_count > 1 || user.same_ip_account_count > 1"
                          class="admin-user-device"
                          :title="sharedAccountTooltip(user)"
                        ><Monitor :size="13" /> {{ t('adminUsers.device') }}: {{ user.device_label || t('common.none') }}<small v-if="user.same_device_account_count > 1">{{ t('adminUsers.sameDeviceAccounts', { count: user.same_device_account_count }) }}</small><small v-if="user.same_ip_account_count > 1">· {{ t('adminUsers.sameIpAccounts', { count: user.same_ip_account_count }) }}</small></span>
                        <span v-if="user.device_id" class="admin-user-device-id">{{ t('adminUsers.deviceIdShort') }}: {{ user.device_id }}</span>
                        <span v-if="user.ip_id" class="admin-user-device-id" :title="user.same_ip_account_count > 1 ? t('adminUsers.sameIpTooltip', { logins: user.same_ip_logins?.join(', ') || t('common.none') }) : ''">{{ t('adminUsers.ipIdShort') }}: {{ user.ip_id }}</span>
                      </div>
                    </div>
                  </td>
                  <td>
                    <div class="role-segment" :aria-label="t('common.role')">
                      <button
                        v-for="role in roleOptionsFor(user)"
                        :key="role"
                        class="role-segment-option"
                        :class="{ 'is-selected': user.role === role }"
                        type="button"
                        :disabled="user.is_system_admin || busyUsers[user.id]"
                        @click="chooseRole(user, role)"
                      >
                        {{ roleLabel(t, role) }}
                      </button>
                    </div>
                  </td>
                  <td>
                    <div class="admin-status-cell">
                      <span class="status-badge" :class="`status-${user.status}`">
                        {{ statusLabel(t, user.status) }}
                      </span>
                      <span v-if="user.status === 'timeout' && user.timeout_end" class="admin-status-note">
                        {{ t('adminUsers.timeoutUntilShort', { date: formatDateTime(user.timeout_end) }) }}
                      </span>
                    </div>
                  </td>
                  <td>
                    <div class="admin-actions">
                      <button
                        class="icon-button"
                        type="button"
                        :title="t('adminUsers.viewUser')"
                        :aria-label="t('adminUsers.viewUser')"
                        @click="openUserDetails(user)"
                      >
                        <Eye :size="16" />
                      </button>
                      <button
                        v-if="user.device_id || user.ip_id"
                        class="icon-button"
                        type="button"
                        :title="t('adminUsers.showRelatedAccounts')"
                        :aria-label="t('adminUsers.showRelatedAccounts')"
                        @click="openRelatedAccounts(user)"
                      >
                        <Monitor :size="16" />
                      </button>
                      <button class="button small" type="button" :disabled="user.is_system_admin" @click="openPilotRoleDialog(user)">{{ t('adminUsers.roleButton') }}</button>
                      <button
                        class="icon-button"
                        type="button"
                        :title="t('common.edit')"
                        :aria-label="t('common.edit')"
                        :disabled="user.is_system_admin || busyUsers[user.id]"
                        @click="openEditDialog(user)"
                      >
                        <Edit3 :size="16" />
                      </button>
                      <button
                        class="icon-button danger-icon"
                        type="button"
                        :title="t('common.ban')"
                        :aria-label="t('common.ban')"
                        :disabled="user.is_system_admin || user.role === 'admin' || busyUsers[user.id]"
                        @click="ban(user)"
                      >
                        <Ban :size="16" />
                      </button>
                      <button
                        class="icon-button"
                        type="button"
                        :title="t('adminUsers.issueTimeout')"
                        :aria-label="t('adminUsers.issueTimeout')"
                        :disabled="user.is_system_admin || user.role === 'admin' || busyUsers[user.id]"
                        @click="openTimeoutDialog(user)"
                      >
                        <Timer :size="16" />
                      </button>
                      <button
                        class="icon-button"
                        type="button"
                        :title="t('adminUsers.endTimeout')"
                        :aria-label="t('adminUsers.endTimeout')"
                        :disabled="user.is_system_admin || user.status !== 'timeout' || busyUsers[user.id]"
                        @click="endTimeout(user)"
                      >
                        <TimerOff :size="16" />
                      </button>
                      <button
                        class="icon-button"
                        type="button"
                        :title="t('common.unban')"
                        :aria-label="t('common.unban')"
                        :disabled="user.is_system_admin || busyUsers[user.id]"
                        @click="unban(user)"
                      >
                        <Undo2 :size="16" />
                      </button>
                      <button
                        class="icon-button danger-icon"
                        type="button"
                        :title="t('common.delete')"
                        :aria-label="t('common.delete')"
                        :disabled="user.is_system_admin || user.id === state.user?.id || busyUsers[user.id]"
                        @click="deleteAccount(user)"
                      >
                        <Trash2 :size="16" />
                      </button>
                    </div>
                  </td>
                </tr>
                <tr v-if="!visibleUsers.length">
                  <td colspan="4">
                    <div class="empty-row">{{ t('adminUsers.empty') }}</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <PaginationControls v-model:page="page" :page-size="pageSize" :loaded-count="visibleUsers.length" :has-next="hasNextPage" />
          <section class="admin-settings-card admin-pilot-roles-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('pilot-roles') }">
            <div class="admin-zone-head">
              <div>
                <h2>{{ t('adminUsers.rolesTitle') }}</h2>
                <p class="muted">{{ t('adminUsers.rolesLead') }}</p>
              </div>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('pilot-roles')" :aria-label="isAdminZoneCollapsed('pilot-roles') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('pilot-roles') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('pilot-roles')"><ChevronDown :size="18" /></button>
            </div>
            <form class="admin-pilot-role-create" @submit.prevent="createPilotRole">
              <label class="field"><span>{{ t('adminUsers.roleName') }}</span><input v-model="pilotRoleForm.name" maxlength="80" :placeholder="t('adminUsers.roleNamePlaceholder')" required /></label>
              <label class="field admin-pilot-role-type"><span>{{ t('adminUsers.roleDisplayMode') }}</span><select v-model="pilotRoleForm.display_mode"><option value="text">{{ t('adminUsers.roleTextMode') }}</option><option value="text_image">{{ t('adminUsers.roleTextImageMode') }}</option><option value="image">{{ t('adminUsers.roleImageMode') }}</option></select></label>
              <label class="field">
                <span>{{ t('adminUsers.roleGame') }}</span>
                <select v-model="pilotRoleForm.game" :title="t('adminUsers.roleGameHint')">
                  <option value="">{{ roleGameDefault(pilotRoleForm.name) }}</option>
                  <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
                </select>
              </label>
              <label v-if="pilotRoleForm.display_mode !== 'text'" class="field admin-pilot-role-image-field">
                <span>{{ t('adminUsers.roleImage') }}</span>
                <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" aria-describedby="pilot-role-image-hint" @change="setPilotRoleFile" />
                <small id="pilot-role-image-hint" class="muted">{{ t('adminUsers.roleImageHint') }}</small>
                <span v-if="pilotRoleImageFile" class="admin-pilot-role-image-ready"><img v-if="pilotRoleImagePreview" :src="pilotRoleImagePreview" alt="" />{{ t('common.ready') }}</span>
              </label>
              <label v-if="pilotRoleForm.display_mode !== 'image'" class="field admin-pilot-role-color"><span>{{ t('adminUsers.roleBorderColor') }}</span><input v-model="pilotRoleForm.border_color" type="color" :aria-label="t('adminUsers.roleBorderColor')" /></label>
              <button class="button primary" type="submit" :disabled="pilotRoleSaving"><Plus :size="16" />{{ t('adminUsers.addRole') }}</button>
            </form>
            <div v-if="pilotRoles.length" class="admin-pilot-role-list">
              <div v-for="role in pilotRoles" :key="role.id" class="admin-pilot-role-row">
                <PilotRoles :roles="[role]" />
                <span class="muted">{{ pilotRoleModeLabel(role.display_mode || (role.image_url ? 'text_image' : 'text')) }}</span>
                <span v-if="titleGame(role)" class="admin-pilot-role-game" :title="t('adminUsers.roleGame')">{{ titleGame(role) }}</span>
                <span v-if="role.display_mode !== 'image'" class="admin-pilot-role-color-swatch" :style="{ backgroundColor: role.border_color || 'var(--primary)' }" :title="role.border_color || t('adminUsers.roleBorderColor')" aria-hidden="true"></span>
                <button class="icon-button" type="button" :disabled="pilotRoleEditSaving" :title="t('adminUsers.editRole')" :aria-label="t('adminUsers.editRole')" @click="openPilotRoleEditor(role)"><Edit3 :size="16" /></button>
                <button class="icon-button danger-icon" type="button" :disabled="pilotRoleDeleting[role.id]" :title="t('adminUsers.deleteRole')" :aria-label="t('adminUsers.deleteRole')" @click="deletePilotRole(role)"><Trash2 :size="16" /></button>
              </div>
            </div>
            <p v-else class="muted">{{ t('adminUsers.rolesNotCreated') }}</p>
          </section>
          <section class="admin-settings-card admin-medals-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('medals') }">
            <div class="admin-zone-head">
              <h2>{{ t('medals.admin.title') }}</h2>
              <p class="muted">{{ t('medals.admin.hint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('medals')" :aria-label="isAdminZoneCollapsed('medals') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('medals') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('medals')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <form class="admin-medals" @submit.prevent="awardMedal">
              <fieldset class="admin-medals__choice" :style="{ '--medal-art': medalTileArt }">
                <legend>{{ t('medals.admin.medal') }}</legend>
                <label v-for="code in MEDAL_CODES" :key="code" class="admin-medal-option medal-host" :class="{ 'is-picked': medalCode === code }">
                  <input v-model="medalCode" class="admin-medal-option__input" type="radio" name="medal-code" :value="code" />
                  <MedalArt :code="code" :size="MEDAL_TILE_SIZE" />
                  <span>{{ medalName(t, code) }}</span>
                </label>
              </fieldset>
              <div class="admin-medals__pilot">
                <label class="field">
                  <span>{{ t('medals.admin.pilot') }}</span>
                  <input v-model="medalQuery" type="search" autocomplete="off" :placeholder="t('medals.admin.pilotPlaceholder')" @input="searchMedalPilots" />
                </label>
                <ul v-if="medalMatches.length" class="admin-medals__matches">
                  <li v-for="user in medalMatches" :key="user.id">
                    <button type="button" class="admin-medals__match" @click="pickMedalPilot(user)">
                      <UserAvatar :src="user.avatar_url" :color="user.avatar_color" :label="user.nickname || user.login" mini />
                      <b>{{ user.nickname }}</b>
                      <span>{{ user.first_name }} {{ user.last_name }} · #{{ formatPilotNumber(user.pilot_number) }}</span>
                    </button>
                  </li>
                </ul>
                <p v-else-if="medalSearching" class="muted">{{ t('medals.admin.searching') }}</p>
                <p v-else-if="medalSearched && !medalPilot" class="muted">{{ t('medals.admin.noMatches') }}</p>
                <p v-if="medalPilot" class="admin-medals__picked">
                  <UserAvatar :src="medalPilot.avatar_url" :color="medalPilot.avatar_color" :label="medalPilot.nickname || medalPilot.login" mini />
                  <b>{{ medalPilot.nickname }}</b>
                  <span>{{ medalPilot.first_name }} {{ medalPilot.last_name }} · #{{ formatPilotNumber(medalPilot.pilot_number) }}</span>
                </p>
              </div>
              <div class="admin-medals__actions">
                <button class="button primary" type="submit" :disabled="!medalPilot || medalHeld || medalSaving">
                  <Award :size="16" />
                  {{ medalHeld ? t('medals.admin.already') : t('medals.admin.award') }}
                </button>
                <span v-if="medalNotice" class="pill success">{{ medalNotice }}</span>
              </div>
              <p v-if="medalError" class="alert">{{ medalError }}</p>
            </form>
            <div class="admin-medals__awarded">
              <h3>{{ t('medals.admin.listTitle') }}</h3>
              <ul v-if="awardedMedals.length" class="admin-medals__list">
                <li v-for="row in awardedMedals" :key="row.id" class="admin-medals__row">
                  <MedalArt :code="row.medal" :size="26" />
                  <span class="admin-medals__row-medal">{{ medalName(t, row.medal) }}</span>
                  <span class="admin-medals__row-pilot">
                    <UserAvatar :src="row.avatar_url" :color="row.avatar_color" :label="row.nickname" mini />
                    <b>{{ row.nickname }}</b>
                    <span>#{{ formatPilotNumber(row.pilot_number) }}</span>
                  </span>
                  <span class="admin-medals__row-date">{{ formatDateTime(row.awarded_at) }}</span>
                  <button class="button" type="button" @click="revokeMedal(row)">
                    <Trash2 :size="15" />
                    {{ t('medals.admin.revoke') }}
                  </button>
                </li>
              </ul>
              <p v-else class="muted">{{ t('medals.admin.listEmpty') }}</p>
            </div>
          </section>
          <form class="admin-settings-card admin-license-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('licenses') }" @submit.prevent="saveLicenseSettings">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.licenseTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.licenseHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('licenses')" :aria-label="isAdminZoneCollapsed('licenses') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('licenses') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('licenses')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="admin-license-list">
              <article v-for="tier in licenseTiers" :key="tier.min_rating" class="admin-license-row">
                <span class="admin-license-range">{{ licenseRange(tier) }}</span>
                <label class="field">
                  <span>{{ t('fields.name') }}</span>
                  <input v-model="tier.name" maxlength="30" required />
                </label>
                <label class="field admin-license-color-field">
                  <span>{{ t('adminUsers.licenseColor') }}</span>
                  <input v-model="tier.color" type="color" />
                </label>
                <span class="license-badge" :style="licenseBadgeStyle(tier)">{{ tier.name }}</span>
              </article>
            </div>
            <button class="button primary" type="submit" :disabled="licenseSaving">
              <Save :size="16" />
              {{ t('common.save') }}
            </button>
            <span v-if="licenseSaved" class="pill">{{ t('common.saved') }}</span>
          </form>
          <section class="admin-settings-card admin-steam-blacklist-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('steam-blacklist') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.steamBlacklistTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.steamBlacklistHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('steam-blacklist')" :aria-label="isAdminZoneCollapsed('steam-blacklist') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('steam-blacklist') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('steam-blacklist')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="admin-steam-blacklist-tools">
              <form class="admin-steam-blacklist-add" @submit.prevent="addSteamBlacklistEntry">
                <label class="field">
                  <span>{{ t('adminUsers.steamBlacklistSteamId') }}</span>
                  <input v-model="steamBlacklistForm.steam_id" type="text" inputmode="numeric" pattern="[0-9]+" required />
                </label>
                <label class="field">
                  <span>{{ t('adminUsers.steamBlacklistReason') }}</span>
                  <input v-model="steamBlacklistForm.reason" type="text" maxlength="1000" required />
                </label>
                <button class="button primary" type="submit" :disabled="steamBlacklistSaving">
                  <Plus :size="16" />
                  {{ t('adminUsers.steamBlacklistAdd') }}
                </button>
              </form>
              <div class="admin-steam-blacklist-import">
                <a class="button" href="/templates/steam-blacklist-example.xlsx" download="steam-blacklist-example.xlsx">
                  <Download :size="16" />
                  {{ t('adminUsers.steamBlacklistTemplate') }}
                </a>
                <label class="button" :class="{ disabled: steamBlacklistImporting }">
                  <Upload :size="16" />
                  {{ steamBlacklistImporting ? t('common.loading') : t('adminUsers.steamBlacklistImport') }}
                  <input type="file" hidden accept=".xlsx,.csv,.tsv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" :disabled="steamBlacklistImporting" @change="importSteamBlacklist" />
                </label>
              </div>
            </div>
            <div v-if="steamBlacklist.length" class="admin-steam-blacklist-table-wrap">
              <table class="admin-steam-blacklist-table">
                <thead>
                  <tr>
                    <th>{{ t('adminUsers.steamBlacklistSteamId') }}</th>
                    <th>{{ t('adminUsers.steamBlacklistReason') }}</th>
                    <th><span class="sr-only">{{ t('common.actions') }}</span></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="entry in steamBlacklist" :key="entry.id">
                    <td><input v-model="entry.steam_id" class="admin-steam-blacklist-id" type="text" inputmode="numeric" pattern="[0-9]+" /></td>
                    <td><input v-model="entry.reason" type="text" maxlength="1000" /></td>
                    <td class="admin-steam-blacklist-actions">
                      <button class="icon-button" type="button" :disabled="steamBlacklistRowSaving[entry.id]" :title="t('adminUsers.steamBlacklistSave')" :aria-label="t('adminUsers.steamBlacklistSave')" @click="saveSteamBlacklistEntry(entry)"><Save :size="16" /></button>
                      <button class="icon-button danger-icon" type="button" :title="t('common.delete')" :aria-label="t('common.delete')" @click="removeSteamBlacklistEntry(entry)"><Trash2 :size="16" /></button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-else class="muted">{{ t('adminUsers.steamBlacklistEmpty') }}</p>
            <span v-if="steamBlacklistSaved" class="pill">{{ t('common.saved') }}</span>
          </section>
        </div>
        <div v-show="section === 'races'" class="admin-section">
          <RaceAssetsEditor @error="error = $event" />
          <CarModsEditor />
          <form class="admin-settings-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('fan-vote') }" @submit.prevent="saveFanVoteConfig">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.fanVoteTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.fanVoteHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('fan-vote')" :aria-label="isAdminZoneCollapsed('fan-vote') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('fan-vote') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('fan-vote')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field admin-team-limit-field">
              <span>{{ t('adminUsers.fanVoteDurationField') }}</span>
              <input v-model.number="fanVoteDurationHours" type="number" min="1" max="168" required />
            </label>
            <button class="button primary" type="submit" :disabled="fanVoteSaving">
              <Save :size="16" />
              {{ t('common.save') }}
            </button>
            <span v-if="fanVoteSaved" class="pill">{{ t('common.saved') }}</span>
          </form>
        </div>
        <div v-show="section === 'teams'" class="admin-section">
          <form class="admin-settings-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('team-limit') }" @submit.prevent="saveTeamLimit">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.teamLimitTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.teamLimitHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('team-limit')" :aria-label="isAdminZoneCollapsed('team-limit') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('team-limit') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('team-limit')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field admin-team-limit-field">
              <span>{{ t('adminUsers.teamLimitField') }}</span>
              <input v-model.number="teamLimit" type="number" min="1" max="100" required />
            </label>
            <div class="admin-team-settings-actions">
              <button class="button primary" type="submit" :disabled="teamLimitSaving">
                <Save :size="16" />
                {{ t('common.save') }}
              </button>
              <span v-if="settingsSaved" class="pill">{{ t('common.saved') }}</span>
            </div>
            <div class="admin-team-livery-export">
              <div class="admin-team-livery-export-copy">
                <strong>{{ t('adminUsers.teamLiveryArchivesTitle') }}</strong>
                <p class="muted">{{ t('adminUsers.teamLiveryArchivesHint') }}</p>
              </div>
              <div class="admin-team-livery-export-actions">
                <button class="button" type="button" :disabled="teamLiveryArchivesDownloading" @click="downloadTeamLiveryArchives">
                  <Archive :size="16" />
                  {{ teamLiveryArchivesDownloading ? t('adminUsers.teamLiveryArchivesDownloading') : t('adminUsers.downloadTeamLiveryArchives') }}
                </button>
                <span v-if="teamLiveryArchivesDownloaded" class="pill">{{ t('adminUsers.teamLiveryArchivesDownloaded') }}</span>
              </div>
            </div>
          </form>
          <section class="admin-settings-card admin-legacy-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('legacy-teams') }">
            <div class="admin-zone-head">
              <h2>{{ t('teamsPage.legacy.admin.title') }}</h2>
              <p class="muted">{{ t('teamsPage.legacy.admin.hint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('legacy-teams')" :aria-label="isAdminZoneCollapsed('legacy-teams') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('legacy-teams') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('legacy-teams')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <ul v-if="legacyTeams.length" class="admin-legacy">
              <li v-for="team in legacyTeams" :key="team.id">
                <button
                  class="admin-legacy__team"
                  :class="{ 'is-legacy': team.is_legacy }"
                  :style="teamStyle(team.avatar_color)"
                  type="button"
                  :aria-pressed="team.is_legacy"
                  :disabled="legacyBusy[team.id]"
                  @click="toggleLegacy(team)"
                >
                  <TeamAvatar class="admin-legacy__avatar" :src="team.avatar_url" :color="team.avatar_color" :label="team.name" mini />
                  <span class="admin-legacy__code">{{ team.abbreviation }}</span>
                  <span class="admin-legacy__name" :title="team.name">{{ team.name }}</span>
                  <span v-if="team.is_legacy" class="admin-legacy__state">{{ t('teamsPage.legacy.admin.on') }}</span>
                </button>
              </li>
            </ul>
            <p v-else class="muted">{{ t('teamsPage.legacy.admin.empty') }}</p>
            <p v-if="legacyError" class="alert">{{ legacyError }}</p>
          </section>
        </div>
        <div v-show="section === 'design'" class="admin-section">
          <!-- Loading/empty states are N/A: bundled logos are always available as immediate defaults. -->
          <section class="admin-settings-card admin-logo-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('logos') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.logoTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.logoHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('logos')" :aria-label="isAdminZoneCollapsed('logos') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('logos') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('logos')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <article v-for="theme in ['light', 'dark']" :key="theme" class="admin-logo-option">
              <div class="admin-logo-preview" :class="`is-${theme}`">
                <img :src="brandingSettings[`${theme}_logo_url`]" alt="" />
              </div>
              <label class="field">
                <span>{{ t(`adminUsers.${theme}Logo`) }}</span>
                <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setLogoFile(theme, $event)" />
              </label>
              <button class="button primary" type="button" :disabled="logoSaving[theme] || !logoFiles[theme]" @click="uploadLogo(theme)">
                <Upload :size="16" />
                {{ t('common.upload') }}
              </button>
              <span v-if="logoSaved[theme]" class="pill">{{ t('common.saved') }}</span>
            </article>
          </section>
          <form class="admin-settings-card admin-browser-branding-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('browser-branding') }" @submit.prevent="saveBrowserTitle">
            <div class="admin-browser-branding-copy admin-zone-head">
              <h2>{{ t('adminUsers.browserBrandingTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.browserBrandingHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('browser-branding')" :aria-label="isAdminZoneCollapsed('browser-branding') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('browser-branding') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('browser-branding')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field admin-browser-title-field">
              <span>{{ t('adminUsers.browserTitleField') }}</span>
              <input v-model="browserTitle" type="text" maxlength="120" required />
            </label>
            <div class="admin-browser-icon-preview">
              <img :src="brandingSettings.browser_icon_url" alt="" />
            </div>
            <label class="field admin-browser-icon-field">
              <span>{{ t('adminUsers.browserIconField') }}</span>
              <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setBrowserIconFile" />
            </label>
            <button class="button primary" type="submit" :disabled="browserTitleSaving">
              <Save :size="16" />
              {{ browserTitleSaving ? t('common.saving') : t('common.save') }}
            </button>
            <button class="button" type="button" :disabled="browserIconSaving || !browserIconFile" @click="uploadBrowserIcon">
              <Upload :size="16" />
              {{ t('common.upload') }}
            </button>
            <span v-if="browserTitleSaved || browserIconSaved" class="pill">{{ t('common.saved') }}</span>
            <label class="field admin-browser-description-field">
              <span>{{ t('adminUsers.browserDescriptionField') }}</span>
              <textarea v-model="browserDescription" maxlength="320" rows="3" />
            </label>
          </form>
          <section class="admin-settings-card admin-avatar-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('avatar') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.defaultAvatarTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.defaultAvatarHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('avatar')" :aria-label="isAdminZoneCollapsed('avatar') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('avatar') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('avatar')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="admin-default-avatar-preview">
              <UserAvatar :src="brandingSettings.default_avatar_url" :label="t('adminUsers.defaultAvatarTitle')" />
            </div>
            <label class="field">
              <span>{{ t('adminUsers.defaultAvatarField') }}</span>
              <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setDefaultAvatarFile" />
            </label>
            <button class="button primary" type="button" :disabled="defaultAvatarSaving || !defaultAvatarFile" @click="uploadDefaultAvatar">
              <Upload :size="16" />
              {{ t('common.upload') }}
            </button>
            <span v-if="defaultAvatarSaved" class="pill">{{ t('common.saved') }}</span>
          </section>
          <section class="admin-settings-card admin-weather-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('weather') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.weatherImagesTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.weatherImagesHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('weather')" :aria-label="isAdminZoneCollapsed('weather') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('weather') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('weather')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="admin-weather-image-grid">
              <article v-for="condition in weatherConditions" :key="condition.key" class="admin-weather-image-option">
                <h3>{{ condition.label }}</h3>
                <div class="admin-weather-theme-grid">
                  <div v-for="theme in ['light', 'dark']" :key="theme" class="admin-weather-theme-option">
                    <div class="admin-weather-image-preview">
                      <img v-if="weatherImages[`${condition.key}_${theme}_url`]" :src="weatherImages[`${condition.key}_${theme}_url`]" alt="" />
                      <span v-else class="muted">{{ t('adminUsers.weatherImageEmpty') }}</span>
                    </div>
                    <label class="field">
                      <span>{{ theme === 'light' ? t('common.lightTheme') : t('common.darkTheme') }}</span>
                      <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setWeatherImageFile(condition.key, theme, $event)" />
                    </label>
                    <button class="button primary" type="button" :disabled="weatherImageSaving[`${condition.key}_${theme}`] || !weatherImageFiles[`${condition.key}_${theme}`]" @click="uploadWeatherImage(condition.key, theme)">
                      <Upload :size="16" />
                      {{ t('common.upload') }}
                    </button>
                    <span v-if="weatherImageSaved[`${condition.key}_${theme}`]" class="pill">{{ t('common.saved') }}</span>
                  </div>
                </div>
              </article>
            </div>
          </section>
          <section class="admin-settings-card admin-season-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('season') }">
            <div class="admin-zone-head">
              <h2>{{ t('winter.adminTitle') }}</h2>
              <p class="muted">{{ t('winter.adminHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('season')" :aria-label="isAdminZoneCollapsed('season') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('season') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('season')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="toggle-field">
              <input type="checkbox" :checked="season.winter" :disabled="winterSaving || !season.loaded" @change="toggleWinterMode" />
              <span>{{ t('winter.adminToggle') }}</span>
            </label>
            <span class="pill" :class="{ success: season.winter }">{{ season.winter ? t('winter.on') : t('winter.off') }}</span>
            <p v-if="winterError" class="alert">{{ winterError }}</p>
            <div class="admin-season-palette">
              <span class="admin-season-palette__label">{{ t('winter.paletteLabel') }}</span>
              <SegmentedControl :model-value="season.palette" :options="winterPaletteOptions" size="sm" :aria-label="t('winter.paletteLabel')" @update:model-value="changeWinterPalette" />
              <span class="muted admin-season-palette__hint">{{ t('winter.paletteHint') }}</span>
            </div>
          </section>
        </div>
        <div v-show="section === 'system'" class="admin-section">
          <form class="admin-settings-card admin-system-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('system') }" @submit.prevent="saveSystemSettings">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.systemTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.systemHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('system')" :aria-label="isAdminZoneCollapsed('system') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('system') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('system')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field">
              <span>{{ t('adminUsers.rateLimitField') }}</span>
              <input v-model.number="systemSettings.requests_per_user_per_minute" type="number" min="1" max="10000" required />
            </label>
            <label class="field">
              <span>{{ t('adminUsers.rateLimitIpField') }}</span>
              <input v-model.number="systemSettings.requests_per_ip_per_minute" type="number" min="1" max="10000" required />
            </label>
            <label class="field">
              <span>{{ t('adminUsers.ratingCoefficientField') }}</span>
              <input v-model.number="systemSettings.rating_change_coefficient" type="number" min="0.01" max="10" step="0.01" required />
            </label>
            <label class="field">
              <span>{{ t('adminUsers.srPerRaceField') }}</span>
              <input v-model.number="systemSettings.sr_per_race" type="number" min="0" max="100" step="0.01" required />
            </label>
            <label class="toggle-field admin-show-setups-field">
              <input v-model="systemSettings.show_setups_section" type="checkbox" />
              <span>{{ t('adminUsers.showSetupsField') }}</span>
            </label>
            <button class="button primary" type="submit" :disabled="systemSettingsSaving">
              <Save :size="16" />
              {{ t('common.save') }}
            </button>
            <span v-if="systemSettingsSaved" class="pill">{{ t('common.saved') }}</span>
          </form>
          <form class="admin-settings-card admin-twitch-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('twitch') }" @submit.prevent="saveTwitchConfig">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.twitchFallbackTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.twitchFallbackHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('twitch')" :aria-label="isAdminZoneCollapsed('twitch') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('twitch') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('twitch')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field admin-twitch-video-field">
              <span>{{ t('adminUsers.twitchFallbackUrl') }}</span>
              <input v-model="twitchConfig.fallback_video_url" type="text" placeholder="https://www.twitch.tv/videos/1234567890" />
            </label>
            <label class="field admin-twitch-video-field">
              <span>{{ t('adminUsers.twitchFallbackTitleField') }}</span>
              <input v-model="twitchConfig.fallback_video_title" type="text" maxlength="120" :placeholder="t('twitch.latestVideo')" />
            </label>
            <button class="button primary" type="submit" :disabled="twitchConfigSaving">
              <Save :size="16" />
              {{ t('common.save') }}
            </button>
            <span v-if="twitchConfigSaved" class="pill">{{ t('common.saved') }}</span>
          </form>
          <form class="admin-settings-card admin-donation-config-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('donations') }" @submit.prevent="saveDonationSettings">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.donationTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.donationHint') }}</p>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('donations')" :aria-label="isAdminZoneCollapsed('donations') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('donations') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('donations')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <label class="field admin-donation-url-field">
              <span>{{ t('adminUsers.donationUrl') }}</span>
              <input v-model="donationSettings.donation_url" type="url" placeholder="https://www.donationalerts.com/r/..." />
            </label>
            <div class="admin-donation-list">
              <div class="section-header compact">
                <h3>{{ t('main.topDonations') }}</h3>
                <button class="button small" type="button" :disabled="donationSettings.top_donations.length >= 5" @click="addDonationEntry">
                  <Plus :size="14" />
                  {{ t('adminUsers.addDonation') }}
                </button>
              </div>
              <article v-for="(donation, index) in donationSettings.top_donations" :key="index" class="admin-donation-row">
                <label class="field">
                  <span>{{ t('adminUsers.donationName') }}</span>
                  <input v-model="donation.name" maxlength="80" />
                </label>
                <label class="field">
                  <span>{{ t('adminUsers.donationAmount') }}</span>
                  <input v-model="donation.amount" maxlength="40" placeholder="1000 RUB" />
                </label>
                <label class="field">
                  <span>{{ t('adminUsers.donationMessage') }}</span>
                  <input v-model="donation.message" maxlength="120" />
                </label>
                <button class="icon-button danger-icon" type="button" :title="t('common.delete')" @click="removeDonationEntry(index)">
                  <Trash2 :size="16" />
                </button>
              </article>
            </div>
            <button class="button primary" type="submit" :disabled="donationSaving">
              <Save :size="16" />
              {{ t('common.save') }}
            </button>
            <span v-if="donationSaved" class="pill">{{ t('common.saved') }}</span>
          </form>
          <AuditLogPanel ref="auditLogPanel" @clear="openDangerDialog('audit')" />
          <section v-if="canUseDangerZone" class="admin-danger-card card" :class="{ 'is-collapsed': isAdminZoneCollapsed('danger') }">
            <div class="admin-zone-head">
              <h2>{{ t('adminUsers.dangerTitle') }}</h2>
              <p class="muted">{{ t('adminUsers.dangerHint') }}</p>
              <span v-if="dangerResult" class="pill">{{ dangerResult }}</span>
              <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isAdminZoneCollapsed('danger')" :aria-label="isAdminZoneCollapsed('danger') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isAdminZoneCollapsed('danger') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('danger')">
                <ChevronDown :size="18" />
              </button>
            </div>
            <div class="admin-danger-actions">
              <button class="button danger" type="button" @click="openDangerDialog('pilots')">
                <Trash2 :size="16" />
                {{ t('adminUsers.deleteAllPilots') }}
              </button>
              <button class="button danger" type="button" @click="openDangerDialog('races')">
                <Trash2 :size="16" />
                {{ t('adminUsers.deleteAllRaces') }}
              </button>
              <button class="button" type="button" @click="openDangerDialog('backup')">
                <Download :size="16" />
                {{ t('adminUsers.downloadDatabaseBackup') }}
              </button>
              <button class="button danger" type="button" @click="openDangerDialog('restore')">
                <Upload :size="16" />
                {{ t('adminUsers.restoreDatabase') }}
              </button>
            </div>
          </section>
        </div>
      </div>
    </div>
    <ImageCropper
      v-if="logoCropper"
      :source-url="logoCropper.sourceUrl"
      :title="t('adminUsers.logoCropTitle')"
      :hint="t('adminUsers.logoCropHint')"
      :target-width="780"
      :target-height="200"
      :saving="logoSaving[logoCropper.theme]"
      :error="logoCropper.error"
      @close="closeLogoCropper"
      @crop="uploadCroppedLogo"
    />
    <ImageCropper
      v-if="browserIconCropper"
      :source-url="browserIconCropper.sourceUrl"
      :title="t('adminUsers.browserIconCropTitle')"
      :hint="t('adminUsers.browserIconCropHint')"
      :target-width="256"
      :target-height="256"
      output-type="image/png"
      :saving="browserIconSaving"
      :error="browserIconCropper.error"
      @close="closeBrowserIconCropper"
      @crop="uploadCroppedBrowserIcon"
    />
    <ImageCropper
      v-if="defaultAvatarCropper"
      :source-url="defaultAvatarCropper.sourceUrl"
      :title="t('adminUsers.defaultAvatarCropTitle')"
      :hint="t('adminUsers.defaultAvatarCropHint')"
      :target-width="320"
      :target-height="320"
      :saving="defaultAvatarSaving"
      :error="defaultAvatarCropper.error"
      @close="closeDefaultAvatarCropper"
      @crop="uploadCroppedDefaultAvatar"
    />
    <div v-if="pilotRoleEditDialog" class="penalty-modal-backdrop" @click.self="closePilotRoleEditor">
      <form class="penalty-modal admin-pilot-role-modal card" @submit.prevent="savePilotRoleEdit">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t('adminUsers.editRoleTitle') }}</h2>
            <p class="muted">{{ t('adminUsers.editRoleHint') }}</p>
          </div>
          <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" :disabled="pilotRoleEditSaving" @click="closePilotRoleEditor"><X :size="18" /></button>
        </div>
        <div class="admin-pilot-role-edit-grid">
          <label class="field">
            <span>{{ t('adminUsers.roleName') }}</span>
            <input v-model="pilotRoleEditForm.name" maxlength="80" required />
          </label>
          <label class="field">
            <span>{{ t('adminUsers.roleDisplayMode') }}</span>
            <select v-model="pilotRoleEditForm.display_mode">
              <option value="text">{{ t('adminUsers.roleTextMode') }}</option>
              <option value="text_image">{{ t('adminUsers.roleTextImageMode') }}</option>
              <option value="image">{{ t('adminUsers.roleImageMode') }}</option>
            </select>
          </label>
          <label class="field">
            <span>{{ t('adminUsers.roleGame') }}</span>
            <select v-model="pilotRoleEditForm.game" :title="t('adminUsers.roleGameHint')">
              <option value="">{{ roleGameDefault(pilotRoleEditForm.name) }}</option>
              <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
            </select>
          </label>
          <label v-if="pilotRoleEditForm.display_mode !== 'image'" class="field admin-pilot-role-color">
            <span>{{ t('adminUsers.roleBorderColor') }}</span>
            <input v-model="pilotRoleEditForm.border_color" type="color" :aria-label="t('adminUsers.roleBorderColor')" />
          </label>
          <label v-if="pilotRoleEditForm.display_mode !== 'text'" class="field admin-pilot-role-image-field">
            <span>{{ t('adminUsers.roleImage') }}</span>
            <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setPilotRoleEditFile" />
            <small class="muted">{{ t('adminUsers.roleImageHint') }}</small>
            <span v-if="pilotRoleEditFile" class="admin-pilot-role-image-ready"><img v-if="pilotRoleEditPreview" :src="pilotRoleEditPreview" alt="" />{{ t('common.ready') }}</span>
          </label>
        </div>
        <p class="muted">{{ t('adminUsers.roleGameHint') }}</p>
        <div class="admin-pilot-role-preview">
          <span class="muted">{{ t('adminUsers.rolePreview') }}</span>
          <PilotRoles :roles="[{ ...pilotRoleEditDialog, ...pilotRoleEditForm, image_url: pilotRoleEditPreview || pilotRoleEditDialog.image_url }]" />
        </div>
        <div class="admin-timeout-actions">
          <button class="button" type="button" :disabled="pilotRoleEditSaving" @click="closePilotRoleEditor">{{ t('common.cancel') }}</button>
          <button class="button primary" type="submit" :disabled="pilotRoleEditSaving">{{ t('common.save') }}</button>
        </div>
      </form>
    </div>
    <ImageCropper
      v-if="pilotRoleEditCropper"
      :source-url="pilotRoleEditCropper.sourceUrl"
      :title="t('adminUsers.roleImageCropTitle')"
      :hint="t('adminUsers.roleImageCropHint')"
      :target-width="256"
      :target-height="256"
      :saving="pilotRoleEditSaving"
      :error="pilotRoleEditCropper.error"
      @close="closePilotRoleEditCropper"
      @crop="uploadCroppedPilotRoleEdit"
    />
    <ImageCropper
      v-if="pilotRoleCropper"
      :source-url="pilotRoleCropper.sourceUrl"
      :title="t('adminUsers.roleImageCropTitle')"
      :hint="t('adminUsers.roleImageCropHint')"
      :target-width="256"
      :target-height="256"
      :saving="pilotRoleSaving"
      :error="pilotRoleCropper.error"
      @close="closePilotRoleCropper"
      @crop="uploadCroppedPilotRole"
    />
    <div v-if="detailDialogUser" class="penalty-modal-backdrop" @click.self="closeUserDetails">
      <section class="penalty-modal admin-user-details-modal card" role="dialog" aria-modal="true" :aria-label="t('adminUsers.userDetailsTitle')">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t('adminUsers.userDetailsTitle') }}</h2>
            <p>{{ detailDialogUser.login }} · #{{ formatPilotNumber(detailDialogUser.pilot_number) }}</p>
          </div>
          <div class="admin-user-details-head-actions">
            <button v-if="returnPilotId" class="button small" type="button" @click="returnToPilotCard">
              <ArrowLeft :size="15" />
              {{ t('adminUsers.backToPilotProfile') }}
            </button>
            <button v-if="detailDialogUser.device_id || detailDialogUser.ip_id" class="button small" type="button" @click="openRelatedAccounts(detailDialogUser)">
              <Monitor :size="15" />
              {{ t('adminUsers.showRelatedAccounts') }}
            </button>
            <button v-if="!detailDialogUser.is_system_admin || canEditFullAccount" class="button small" type="button" @click="editUserFromDetails">
              <Edit3 :size="15" />
              {{ t('common.edit') }}
            </button>
            <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="closeUserDetails">
              <X :size="18" />
            </button>
          </div>
        </div>

        <div class="admin-user-details-hero">
          <UserAvatar :src="detailDialogUser.avatar_url" :color="detailDialogUser.avatar_color" :label="detailDialogUser.nickname || detailDialogUser.login" />
          <div>
            <h3>{{ detailDialogUser.first_name }} {{ detailDialogUser.last_name }}</h3>
            <p class="muted">@{{ detailDialogUser.login }} · {{ detailDialogUser.nickname }}</p>
            <PilotRoles :roles="detailDialogUser.pilot_roles" :limit="50" />
            <button v-if="!detailDialogUser.is_system_admin" class="button small admin-user-details-roles-button" type="button" @click="editRolesFromDetails">
              {{ t('adminUsers.editPilotRoles') }}
            </button>
          </div>
        </div>

        <div class="admin-user-controls">
          <strong>{{ t('adminUsers.accountActions') }}</strong>
          <div class="admin-user-role-controls">
            <span>{{ t('adminUsers.changeAccountRole') }}</span>
            <div class="role-segment admin-user-role-segment" role="group" :aria-label="t('adminUsers.changeAccountRole')">
              <button
                v-for="role in roleOptionsFor(detailDialogUser)"
                :key="role"
                class="role-segment-option"
                :class="{ 'is-selected': detailDialogUser.role === role }"
                type="button"
                :aria-pressed="detailDialogUser.role === role"
                :disabled="detailDialogUser.is_system_admin || Boolean(busyUsers[detailDialogUser.id])"
                @click="chooseRole(detailDialogUser, role)"
              >{{ roleLabel(t, role) }}</button>
            </div>
          </div>
          <div class="admin-user-admin-actions">
            <button
              v-if="detailDialogUser.status !== 'banned'"
              class="button small"
              type="button"
              :disabled="detailDialogUser.is_system_admin || detailDialogUser.role === 'admin' || Boolean(busyUsers[detailDialogUser.id])"
              @click="ban(detailDialogUser)"
            >
              <Ban :size="15" />
              {{ t('common.ban') }}
            </button>
            <button
              v-if="detailDialogUser.status === 'banned'"
              class="button small"
              type="button"
              :disabled="detailDialogUser.is_system_admin || Boolean(busyUsers[detailDialogUser.id])"
              @click="unban(detailDialogUser)"
            >
              <Undo2 :size="15" />
              {{ t('common.unban') }}
            </button>
            <button
              v-if="detailDialogUser.status !== 'timeout'"
              class="button small"
              type="button"
              :disabled="detailDialogUser.is_system_admin || detailDialogUser.role === 'admin' || Boolean(busyUsers[detailDialogUser.id])"
              @click="openTimeoutDialog(detailDialogUser)"
            >
              <Timer :size="15" />
              {{ t('adminUsers.issueTimeout') }}
            </button>
            <button
              v-if="detailDialogUser.status === 'timeout'"
              class="button small"
              type="button"
              :disabled="detailDialogUser.is_system_admin || Boolean(busyUsers[detailDialogUser.id])"
              @click="endTimeout(detailDialogUser)"
            >
              <TimerOff :size="15" />
              {{ t('adminUsers.endTimeout') }}
            </button>
            <button
              class="button small danger"
              type="button"
              :disabled="detailDialogUser.is_system_admin || detailDialogUser.id === state.user?.id || Boolean(busyUsers[detailDialogUser.id])"
              @click="deleteAccount(detailDialogUser)"
            >
              <Trash2 :size="15" />
              {{ t('common.delete') }}
            </button>
          </div>
        </div>

        <div class="admin-user-details-grid">
          <div v-for="item in detailRows(detailDialogUser)" :key="item.label" class="admin-user-detail-item">
            <span>{{ item.label }}</span>
            <button
              v-if="item.searchBy && item.searchValue !== null && item.searchValue !== undefined && String(item.searchValue).trim()"
              class="admin-user-detail-search"
              type="button"
              :title="t('adminUsers.searchForValue')"
              @click="searchFromDetail(item)"
            >{{ detailValue(item.value) }}</button>
            <strong v-else>{{ detailValue(item.value) }}</strong>
          </div>
        </div>

        <p class="admin-user-details-security">
          <Shield :size="15" />
          {{ t('adminUsers.passwordHashHidden') }}
        </p>

        <div class="admin-timeout-actions">
          <button class="button" type="button" @click="closeUserDetails">
            <X :size="16" />
            {{ t('common.close') }}
          </button>
        </div>
      </section>
    </div>
    <div v-if="relatedAccountsDialog" class="penalty-modal-backdrop" @click.self="closeRelatedAccounts">
      <section class="penalty-modal admin-related-accounts-modal card" role="dialog" aria-modal="true" :aria-label="t('adminUsers.relatedAccountsTitle')">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t('adminUsers.relatedAccountsTitle') }}</h2>
            <p>{{ relatedAccountsDialog.sourceUser.login }} · #{{ formatPilotNumber(relatedAccountsDialog.sourceUser.pilot_number) }}</p>
          </div>
          <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="closeRelatedAccounts">
            <X :size="18" />
          </button>
        </div>

        <p v-if="relatedAccountsLoading" class="empty-row">{{ t('adminUsers.relatedLookupLoading') }}</p>
        <p v-if="relatedAccountsError" class="admin-related-accounts-error" role="status">{{ relatedAccountsError }}</p>

        <div class="admin-related-accounts-groups">
          <section v-if="relatedAccountsDialog.hasDeviceId" class="admin-related-accounts-group">
            <h3><Monitor :size="16" /> {{ t('adminUsers.deviceMatches', { count: relatedAccountsDialog.deviceMatches.length }) }}</h3>
            <p v-if="!relatedAccountsLoading && !relatedAccountsDialog.deviceMatches.length" class="muted">{{ t('adminUsers.relatedLookupEmpty') }}</p>
            <article v-for="account in relatedAccountsDialog.deviceMatches" :key="account.id" class="admin-related-account">
              <UserAvatar :src="account.avatar_url" :color="account.avatar_color" :label="account.nickname || account.login" class="is-mini" />
              <div class="admin-related-account-info">
                <strong>{{ account.nickname || `${account.first_name || ''} ${account.last_name || ''}`.trim() || account.login }}</strong>
                <span>@{{ account.login }} · #{{ formatPilotNumber(account.pilot_number) }} · ID {{ account.id }} · {{ roleLabel(t, account.role) }} · {{ statusLabel(t, account.status) }}</span>
                <small v-if="account.device_label">{{ t('adminUsers.relatedDeviceSnapshot', { value: account.device_label }) }}</small>
                <small v-if="account.device_id">{{ t('adminUsers.relatedDeviceIdSnapshot', { value: account.device_id }) }}</small>
                <small v-if="account.ip_id">{{ t('adminUsers.relatedIpSnapshot', { value: account.ip_id }) }}</small>
              </div>
              <button class="button small admin-related-account-open" type="button" @click="openRelatedUserCard(account)">
                <Eye :size="14" />
                {{ t('adminUsers.openMatchedAccount') }}
              </button>
            </article>
          </section>

          <section v-if="relatedAccountsDialog.hasIpId" class="admin-related-accounts-group">
            <h3><Shield :size="16" /> {{ t('adminUsers.ipMatches', { count: relatedAccountsDialog.ipMatches.length }) }}</h3>
            <p v-if="!relatedAccountsLoading && !relatedAccountsDialog.ipMatches.length" class="muted">{{ t('adminUsers.relatedLookupEmpty') }}</p>
            <article v-for="account in relatedAccountsDialog.ipMatches" :key="account.id" class="admin-related-account">
              <UserAvatar :src="account.avatar_url" :color="account.avatar_color" :label="account.nickname || account.login" class="is-mini" />
              <div class="admin-related-account-info">
                <strong>{{ account.nickname || `${account.first_name || ''} ${account.last_name || ''}`.trim() || account.login }}</strong>
                <span>@{{ account.login }} · #{{ formatPilotNumber(account.pilot_number) }} · ID {{ account.id }} · {{ roleLabel(t, account.role) }} · {{ statusLabel(t, account.status) }}</span>
                <small v-if="account.device_label">{{ t('adminUsers.relatedDeviceSnapshot', { value: account.device_label }) }}</small>
                <small v-if="account.device_id">{{ t('adminUsers.relatedDeviceIdSnapshot', { value: account.device_id }) }}</small>
                <small v-if="account.ip_id">{{ t('adminUsers.relatedIpSnapshot', { value: account.ip_id }) }}</small>
              </div>
              <button class="button small admin-related-account-open" type="button" @click="openRelatedUserCard(account)">
                <Eye :size="14" />
                {{ t('adminUsers.openMatchedAccount') }}
              </button>
            </article>
          </section>
        </div>
      </section>
    </div>
    <div v-if="activeDangerAction" class="penalty-modal-backdrop" @click.self="closeDangerDialog">
      <form class="penalty-modal admin-danger-modal card" @submit.prevent="runDangerAction">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t(activeDangerAction.titleKey) }}</h2>
            <p>{{ t(activeDangerAction.descriptionKey) }}</p>
          </div>
          <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="closeDangerDialog">
            <X :size="18" />
          </button>
        </div>
        <p class="admin-danger-warning">{{ t('adminUsers.dangerModalHint', { phrase: activeDangerAction.code }) }}</p>
        <label v-if="activeDangerAction.kind === 'restore'" class="field">
          <span>{{ t('adminUsers.databaseDumpFile') }}</span>
          <input type="file" accept=".dump,.backup,application/octet-stream" required @change="setDatabaseDumpFile" />
          <small class="muted">{{ t('adminUsers.databaseDumpLimit') }}</small>
          <small v-if="databaseDumpFile" class="muted">{{ databaseDumpFile.name }} · {{ (databaseDumpFile.size / 1048576).toFixed(1) }} MB</small>
        </label>
        <label class="field">
          <span>{{ t('adminUsers.confirmationOne') }}</span>
          <input v-model="dangerForm.confirmation" autocomplete="off" :placeholder="activeDangerAction.code" required />
        </label>
        <label class="field">
          <span>{{ t('adminUsers.confirmationTwo') }}</span>
          <input v-model="dangerForm.confirmation_repeat" autocomplete="off" :placeholder="activeDangerAction.code" required />
        </label>
        <label class="field">
          <span>{{ t('adminUsers.dangerPassword') }}</span>
          <input v-model="dangerForm.password" type="password" autocomplete="off" required />
        </label>
        <div class="admin-timeout-actions">
          <button class="button" type="button" :disabled="dangerSaving" @click="closeDangerDialog">
            <X :size="16" />
            {{ t('common.close') }}
          </button>
          <button class="button danger" type="submit" :disabled="dangerSaving || !dangerFormValid">
            <Upload v-if="activeDangerAction.kind === 'restore'" :size="16" />
            <Trash2 v-else :size="16" />
            {{ dangerSaving && activeDangerAction.kind === 'restore' ? t('adminUsers.databaseRestoring') : t(activeDangerAction.submitKey || 'common.delete') }}
          </button>
        </div>
      </form>
    </div>
    <div v-if="timeoutDialogUser" class="penalty-modal-backdrop" @click.self="closeTimeoutDialog">
      <form class="penalty-modal admin-timeout-modal card" @submit.prevent="issueTimeout">
        <div class="penalty-modal-head">
          <h2>{{ t('adminUsers.timeoutTitle') }}</h2>
          <p>{{ t('adminUsers.timeoutUser', { login: timeoutDialogUser.login }) }}</p>
        </div>
        <label class="field">
          <span>{{ t('adminUsers.timeoutUntil') }}</span>
          <input v-model="timeoutUntil" type="datetime-local" :min="timeoutMin()" required />
          <ZonedTimeNote :wall="timeoutUntil" :zone="adminZone" :original="adminDateOriginals.timeout_until || ''" :choice="adminDateChoices.timeout_until || null" @update:choice="adminDateChoices.timeout_until = $event" />
          <small class="muted">{{ t('formTime.zone', { zone: timeZoneLabel(adminZone) }) }}</small>
        </label>
        <p class="admin-timeout-hint">{{ t('adminUsers.timeoutHint') }}</p>
        <div class="admin-timeout-actions">
          <button class="button" type="button" :disabled="timeoutSaving" @click="closeTimeoutDialog">
            <X :size="16" />
            {{ t('common.close') }}
          </button>
          <button class="button primary" type="submit" :disabled="timeoutSaving">
            <Timer :size="16" />
            {{ t('adminUsers.issueTimeout') }}
          </button>
        </div>
      </form>
    </div>
    <div v-if="pilotRoleDialogUser" class="penalty-modal-backdrop" @click.self="closePilotRoleDialog">
      <form class="penalty-modal admin-pilot-role-modal card" @submit.prevent="savePilotRoles">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t('adminUsers.rolesOfPilot') }}</h2>
            <p>{{ pilotRoleDialogUser.first_name }} {{ pilotRoleDialogUser.last_name }} · @{{ pilotRoleDialogUser.login }}</p>
          </div>
          <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="closePilotRoleDialog"><X :size="18" /></button>
        </div>
        <div v-if="pilotRoles.length" class="admin-pilot-role-options">
          <label v-for="role in pilotRoles" :key="role.id" class="admin-pilot-role-option" :class="{ selected: pilotRoleSelection.includes(role.id) }">
            <input type="checkbox" :checked="pilotRoleSelection.includes(role.id)" @change="togglePilotRole(role.id)" />
            <PilotRoles :roles="[role]" />
          </label>
        </div>
        <p v-else class="muted">{{ t('adminUsers.createRoleFirst') }}</p>
        <div class="admin-timeout-actions">
          <button class="button" type="button" :disabled="pilotRoleAssignSaving" @click="closePilotRoleDialog">{{ t('common.cancel') }}</button>
          <button class="button primary" type="submit" :disabled="pilotRoleAssignSaving">{{ t('common.save') }}</button>
        </div>
      </form>
    </div>
    <div v-if="editDialogUser" class="penalty-modal-backdrop" @click.self="closeEditDialog">
      <form class="penalty-modal admin-profile-modal card" @submit.prevent="saveUserProfile">
        <div class="penalty-modal-head section-header">
          <div>
            <h2>{{ t('adminUsers.editProfileTitle') }}</h2>
            <p>{{ editDialogUser.login }} · #{{ formatPilotNumber(editDialogUser.pilot_number) }}</p>
          </div>
          <div class="admin-user-details-head-actions">
            <button v-if="returnPilotId" class="button small" type="button" @click="returnToPilotCard">
              <ArrowLeft :size="15" />
              {{ t('adminUsers.backToPilotProfile') }}
            </button>
            <button class="icon-button" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="closeEditDialog">
              <X :size="18" />
            </button>
          </div>
        </div>

        <div class="avatar-edit-panel">
          <button class="avatar-open-button" type="button" :title="t('avatar.open')" @click="editAvatarViewerOpen = true">
            <UserAvatar :src="editDialogUser.avatar_url" :color="editDialogUser.avatar_color" :label="editDialogUser.nickname || editDialogUser.login" />
          </button>
          <div class="avatar-edit-main">
            <strong>{{ t('avatar.userTitle') }}</strong>
            <p class="muted">{{ t('avatar.userHint') }}</p>
            <div class="avatar-upload-row">
              <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setEditAvatarFile" />
              <button class="button" type="button" :disabled="editAvatarSaving || !editAvatarFile" @click="uploadEditAvatar">
                <Upload :size="16" />
                {{ t('common.upload') }}
              </button>
            </div>
          </div>
        </div>

        <div class="admin-profile-edit-grid">
          <label class="field">
            <span>{{ t('fields.login') }}</span>
            <input v-model="editForm.login" maxlength="50" :disabled="editDialogUser.is_system_admin" required />
          </label>
          <label v-if="canEditFullAccount" class="field">
            <span>{{ t('fields.steamId') }}</span>
            <input v-model="editForm.steam_id" inputmode="numeric" pattern="[0-9]+" maxlength="50" required />
          </label>
          <label class="field">
            <span>{{ t('fields.email') }}</span>
            <input v-model="editForm.email" type="email" required />
          </label>
          <label class="field">
            <span>{{ t('fields.firstName') }}</span>
            <input v-model="editForm.first_name" maxlength="50" required />
          </label>
          <label class="field">
            <span>{{ t('fields.lastName') }}</span>
            <input v-model="editForm.last_name" maxlength="50" required />
          </label>
          <label class="field">
            <span>{{ t('fields.nickname') }}</span>
            <input v-model="editForm.nickname" maxlength="80" required />
          </label>
          <label class="field">
            <span>{{ t('fields.pilotNumber') }}</span>
            <input v-model="editForm.pilot_number" inputmode="numeric" pattern="[0-9]{3}" minlength="3" maxlength="3" placeholder="000" required />
          </label>
          <div class="field">
            <span>{{ t('fields.country') }}</span>
            <CountryCombobox v-model="editForm.country" :options="editCountries" />
          </div>
          <label class="field">
            <span>{{ t('fields.discord') }}</span>
            <input v-model="editForm.discord" maxlength="100" />
          </label>
          <label class="field">
            <span>{{ t('profile.favoriteCar') }}</span>
            <input v-model="editForm.favorite_car" maxlength="80" />
          </label>
          <label class="field">
            <span>{{ t('fields.avatarColor') }}</span>
            <input v-model="editForm.avatar_color" type="color" :aria-label="t('fields.avatarColor')" />
          </label>
          <label class="field admin-profile-toggle-field">
            <span>{{ t('profile.showRoles') }}</span>
            <input v-model="editForm.show_pilot_roles" type="checkbox" />
          </label>
          <label class="field admin-profile-toggle-field" :title="t('adminUsers.excludeFromRerHint')">
            <span>{{ t('adminUsers.excludeFromRer') }}</span>
            <input v-model="editForm.exclude_from_rer" type="checkbox" :disabled="editDialogUser.is_system_admin" />
          </label>
          <label class="field">
            <span>{{ t('fields.sr') }}</span>
            <input v-model.number="editForm.sr" type="number" min="0" max="30" step="0.1" required />
          </label>
          <div class="field admin-profile-ratings">
            <span>{{ t('adminUsers.simulatorRatings') }}</span>
            <div class="admin-profile-ratings-grid">
              <label v-for="option in gameOptions(t)" :key="option.value" class="field">
                <span>{{ option.label }}</span>
                <input v-model.number="editForm.game_ratings[option.value]" type="number" min="10" max="10000" step="1" required />
              </label>
            </div>
          </div>
          <div v-if="canEditFullAccount" class="admin-profile-full-fields">
            <div class="admin-profile-full-fields-head">
              <div>
                <strong>{{ t('adminUsers.fullAccountFields') }}</strong>
                <p class="muted">{{ t('adminUsers.fullAccountFieldsHint') }}</p>
              </div>
            </div>
            <div class="admin-profile-full-fields-grid">
              <label class="field">
                <span>{{ t('common.role') }}</span>
                <select v-model="editForm.role" :disabled="editDialogUser.is_system_admin">
                  <option v-for="role in editableRoles" :key="role" :value="role">{{ roleLabel(t, role) }}</option>
                </select>
              </label>
              <label class="field">
                <span>{{ t('common.status') }}</span>
                <select v-model="editForm.status" :disabled="editDialogUser.is_system_admin">
                  <option v-for="status in editableStatuses" :key="status" :value="status">{{ statusLabel(t, status) }}</option>
                </select>
              </label>
              <label class="field">
                <span>{{ t('fields.team') }}</span>
                <select v-model="editForm.team_id">
                  <option v-for="team in teamOptions" :key="team.id ?? 'none'" :value="team.id">{{ team.id ? `${team.name} · ${team.abbreviation}` : team.name }}</option>
                </select>
              </label>
              <label class="field">
                <span>{{ t('fields.ratingRaces') }}</span>
                <input v-model.number="editForm.rating_race_count" type="number" min="0" step="1" required />
              </label>
              <label class="field">
                <span>{{ t('profile.banEnd') }}</span>
                <input v-model="editForm.ban_end" type="datetime-local" />
                <ZonedTimeNote :wall="editForm.ban_end || ''" :zone="adminZone" :original="adminDateOriginals.ban_end || ''" :choice="adminDateChoices.ban_end || null" @update:choice="adminDateChoices.ban_end = $event" />
              </label>
              <label class="field">
                <span>{{ t('profile.timeoutEnd') }}</span>
                <input v-model="editForm.timeout_end" type="datetime-local" />
                <ZonedTimeNote :wall="editForm.timeout_end || ''" :zone="adminZone" :original="adminDateOriginals.timeout_end || ''" :choice="adminDateChoices.timeout_end || null" @update:choice="adminDateChoices.timeout_end = $event" />
              </label>
              <label class="field admin-profile-password-field">
                <span>{{ t('adminUsers.newPassword') }}</span>
                <input v-model="editForm.password" type="password" autocomplete="new-password" minlength="8" maxlength="128" :placeholder="t('adminUsers.newPasswordHint')" />
              </label>
            </div>
            <div class="admin-profile-race-counts">
              <span>{{ t('adminUsers.raceCountsBySimulator') }}</span>
              <div class="admin-profile-ratings-grid">
                <label v-for="option in gameOptions(t)" :key="option.value" class="field">
                  <span>{{ option.label }}</span>
                  <input v-model.number="editForm.game_rating_race_counts[option.value]" type="number" min="0" step="1" required />
                </label>
              </div>
            </div>
          </div>
          <div class="field admin-profile-games is-required">
            <span>{{ t('fields.games') }}</span>
            <GameCheckboxGroup v-model="editForm.games" />
          </div>
        </div>

        <div class="admin-timeout-actions">
          <button class="button" type="button" :disabled="editSaving" @click="closeEditDialog">
            <X :size="16" />
            {{ t('common.close') }}
          </button>
          <button class="button primary" type="submit" :disabled="editSaving">
            <Save :size="16" />
            {{ t('common.save') }}
          </button>
        </div>
      </form>
      <AvatarViewer
        :open="editAvatarViewerOpen"
        :src="editDialogUser.avatar_url"
        :label="editDialogUser.nickname || editDialogUser.login"
        :fallback-color="editDialogUser.avatar_color"
        @close="editAvatarViewerOpen = false"
      />
    </div>
  </section>
</template>

<style scoped>
/* The winter switch takes the room its label needs (the shared 180px column
   ran it under the status pill). */
.admin-season-card {
  grid-template-columns: minmax(0, 1fr) auto auto;
}

/* The winter card's second row: the palette, under the switch. */
.admin-season-palette {
  display: flex;
  flex-wrap: wrap;
  grid-column: 1 / -1;
  align-items: center;
  gap: 10px 14px;
}

.admin-season-palette__label {
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 600;
}

.admin-season-palette__hint {
  flex: 1 1 280px;
  font-size: 12.5px;
  line-height: 1.45;
}

/* Medals: the pick on the left, the pilot in the middle, the button on the
   right; the awarded ones below, one per row. */
.admin-medals-card {
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
}

/* LEGACY teams: one switch per team, outlined and tinted in the team colour
   when pressed. */
.admin-legacy-card {
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
}

.admin-legacy {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.admin-legacy__team {
  display: grid;
  grid-template-columns: auto auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 46px;
  padding: 7px 12px 7px 8px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-md);
  background: var(--c-sunken);
  color: var(--c-text-2);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color var(--dur-2), background-color var(--dur-2), box-shadow var(--dur-2), color var(--dur-2);
}

.admin-legacy__team:hover {
  border-color: color-mix(in srgb, var(--team) 55%, var(--c-line-strong));
}

.admin-legacy__team.is-legacy {
  border-color: color-mix(in srgb, var(--team) 65%, var(--c-line));
  background: color-mix(in srgb, var(--team) 12%, var(--c-sunken));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--team) 45%, transparent);
  color: var(--c-text);
}

.admin-legacy__team:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.admin-legacy__team:disabled {
  cursor: progress;
  opacity: 0.7;
}

.admin-legacy__code {
  padding: 3px 7px;
  border-radius: 6px;
  background: var(--team);
  color: var(--team-ink);
  font-family: var(--font-display);
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.12em;
  line-height: 1.1;
}

.admin-legacy__name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-legacy__state {
  color: var(--c-text-3);
  font-family: var(--font-display);
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.admin-legacy__team.is-legacy .admin-legacy__state {
  color: color-mix(in srgb, var(--team) 30%, var(--c-text));
}

.admin-medals {
  display: grid;
  grid-template-columns: auto minmax(220px, 1fr) auto;
  align-items: start;
  gap: 14px 18px;
}

.admin-medals__choice {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.admin-medals__choice legend {
  margin-bottom: 6px;
  padding: 0;
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 600;
}

.admin-medal-option {
  position: relative;
  display: grid;
  grid-template-rows: var(--medal-art, auto) auto;
  align-content: start;
  justify-items: center;
  gap: 6px;
  width: 132px;
  padding: 10px 8px 12px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-md);
  background: var(--c-sunken);
  color: var(--c-text-2);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.3;
  text-align: center;
  cursor: pointer;
  transition: border-color var(--dur-2), background-color var(--dur-2), color var(--dur-2);
}

.admin-medal-option > .medal {
  align-self: end;
}

.admin-medal-option:hover {
  border-color: var(--c-blue-line);
}

.admin-medal-option.is-picked {
  border-color: var(--bm-blue-bright);
  background: var(--c-blue-soft);
  color: var(--c-text);
}

/* The radio stays for the keyboard; the tile shows the choice. */
.admin-medal-option__input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.admin-medal-option:has(.admin-medal-option__input:focus-visible) {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.admin-medals__pilot {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.admin-medals__pilot p {
  margin: 0;
}

.admin-medals__matches {
  display: grid;
  gap: 2px;
  max-height: 260px;
  margin: 0;
  padding: 4px;
  overflow: auto;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface-solid);
  list-style: none;
}

.admin-medals__match,
.admin-medals__picked {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 13px;
}

.admin-medals__match {
  width: 100%;
  min-height: 40px;
  padding: 4px 8px;
  border: 0;
  border-radius: var(--r-xs);
  background: transparent;
  color: var(--c-text);
  text-align: left;
  cursor: pointer;
}

.admin-medals__match:hover,
.admin-medals__match:focus-visible {
  background: var(--c-blue-soft);
}

.admin-medals__match span,
.admin-medals__picked span {
  overflow: hidden;
  color: var(--c-text-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-medals__picked {
  padding: 8px 10px;
  border: 1px solid var(--c-blue-line);
  border-radius: var(--r-sm);
  background: var(--c-blue-soft);
}

.admin-medals__actions {
  display: grid;
  justify-items: start;
  gap: 8px;
  padding-top: 26px;
}

.admin-medals > .alert {
  grid-column: 1 / -1;
  margin: 0;
}

.admin-medals__awarded {
  display: grid;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid var(--c-line);
}

.admin-medals__awarded h3 {
  margin: 0;
  font-size: 15px;
}

.admin-medals__awarded > p {
  margin: 0;
}

.admin-medals__list {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.admin-medals__row {
  display: grid;
  grid-template-columns: auto minmax(140px, 1fr) minmax(160px, 1.2fr) auto auto;
  align-items: center;
  gap: 12px;
  padding: 6px 10px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
  font-size: 13px;
}

.admin-medals__row-medal {
  color: var(--c-text);
  font-weight: 600;
}

.admin-medals__row-pilot {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.admin-medals__row-pilot span,
.admin-medals__row-date {
  color: var(--c-text-3);
  font-variant-numeric: tabular-nums;
}

@media (max-width: 900px) {
  .admin-medals {
    grid-template-columns: minmax(0, 1fr);
  }

  .admin-medals__actions {
    padding-top: 0;
  }

  .admin-medals__row {
    grid-template-columns: auto minmax(0, 1fr) auto;
  }

  .admin-medals__row-pilot,
  .admin-medals__row-date {
    grid-column: 2 / 3;
  }
}
</style>

<style>
/* Unlayered on purpose: styles.css sits in a cascade layer, so a component's own
   `display` beat its hide rule and some cards would not collapse. */
.admin-section .admin-settings-card.is-collapsed > :not(.admin-zone-head) {
  display: none;
}
</style>
