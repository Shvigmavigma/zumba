<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useMediaQuery } from '@vueuse/core'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Archive, ArrowLeft, Award, Check, ChevronDown, Download, Edit3, Plus, Save, Timer, Trash2, Upload, X } from 'lucide-vue-next'
import '../design/admin.css'
import { api, apiDownload } from '../api'
import { brandingSettings, setBrandingSettings } from '../brandingSettings'
import AvatarViewer from '../components/AvatarViewer.vue'
import { ADMIN_SECTIONS } from '../adminSections'
import AccountStatus from '../components/admin/AccountStatus.vue'
import AdminBlock from '../components/admin/AdminBlock.vue'
import AdminDialog from '../components/admin/AdminDialog.vue'
import FilePicker from '../components/admin/FilePicker.vue'
import ImageSlot from '../components/admin/ImageSlot.vue'
import PilotCard from '../components/admin/PilotCard.vue'
import PilotTable from '../components/admin/PilotTable.vue'
import RateLimitsEditor from '../components/admin/RateLimitsEditor.vue'
import SaveActions from '../components/admin/SaveActions.vue'
import AdminNav from '../components/AdminNav.vue'
import AuditLogPanel from '../components/AuditLogPanel.vue'
import CarModsEditor from '../components/CarModsEditor.vue'
import CopyIdButton from '../components/CopyIdButton.vue'
import CountryCombobox from '../components/CountryCombobox.vue'
import GameCheckboxGroup from '../components/GameCheckboxGroup.vue'
import ImageCropper from '../components/ImageCropper.vue'
import PaginationControls from '../components/PaginationControls.vue'
import PilotRoles from '../components/PilotRoles.vue'
import RaceAssetsEditor from '../components/RaceAssetsEditor.vue'
import UserAvatar from '../components/UserAvatar.vue'
import { countryOptionsWithCurrent } from '../countries'
import { gameOptions, roleLabel, statusLabel } from '../i18nLabels'
import { titleGame } from '../pilotTitle'
import { isGifFile } from '../media'
import { IRACING_ID_PATTERN } from '../iracing'
import { setLicenseTiers } from '../licenseSettings'
import { DEFAULT_LICENSE_TIERS, formatPilotNumber, formatRating, licenseBadgeStyle, normalizeLicenseTiers, teamShortName } from '../pilotDisplay'
import { fetchAllAdminUserMatches } from '../adminUserSearch'
import { changedRatings } from '../ratingChanges'
import { setSession, state } from '../store'
import { activeTimeZone, dateTimeToIso, formatDateTime as formatDateTimeInZone, timeZoneLabel, toDateTimeInput } from '../timezone'
import ZonedTimeNote from '../ui/ZonedTimeNote.vue'
import { loadSeason, saveWinterMode, saveWinterPalette, season } from '../winter/season'
import PageHeader from '../ui/PageHeader.vue'
import { pinned, pinnedView } from '../ui/motion/pin'
import SegmentedControl from '../ui/SegmentedControl.vue'
import RaceErrorToast from './race/RaceErrorToast.vue'
import MedalArt from '../medals/MedalArt.vue'
import { MEDAL_BOXES, MEDAL_CODES, medalName } from '../medals/catalog'
import TeamAvatar from '../components/TeamAvatar.vue'
import { teamStyle } from './teams/teamUtils'
import { logoFitsTheme, readLogoPixels } from '../shell/logoContrast'
import { askConfirm } from '../ui/confirm'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const users = ref([])
const usersLoading = ref(true)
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
// The account whose card is open: beside the list where there is room for both,
// over the page elsewhere.
const detailDialogUser = ref(null)
const wideWindow = useMediaQuery('(min-width: 1180px)')
const cardBeside = computed(() => Boolean(detailDialogUser.value && wideWindow.value))
const relatedAccountsDialog = ref(null)
const relatedAccountsLoading = ref(false)
const relatedAccountsError = ref('')
const relatedGroups = computed(() => {
  const found = relatedAccountsDialog.value
  if (!found) return []
  return [
    found.hasDeviceId && { key: 'device', title: t('adminUsers.deviceMatches', { count: found.deviceMatches.length }), accounts: found.deviceMatches },
    found.hasIpId && { key: 'ip', title: t('adminUsers.ipMatches', { count: found.ipMatches.length }), accounts: found.ipMatches }
  ].filter(Boolean)
})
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
  if (!await askConfirm(t('medals.admin.revokeConfirm', { medal: medalName(t, row.medal), pilot: row.nickname }))) return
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
/** The race catalogue after a save ({ config, renames }), for the mods block below it. */
const raceCatalogue = shallowRef(null)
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
// A dialog shows its own failure; one left behind does not follow the admin out of it.
const dialogOpen = computed(() => Boolean(pilotRoleEditDialog.value || dangerDialog.value || timeoutDialogUser.value || pilotRoleDialogUser.value || editDialogUser.value))
watch(dialogOpen, () => { error.value = '' })
const dangerIcons = { pilots: Trash2, races: Trash2, backup: Download, restore: Upload }
const dangerVerbs = { pilots: 'common.delete', races: 'common.delete', backup: 'adminUsers.download', restore: 'adminUsers.restore' }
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
  usersLoading.value = true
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
    // The open card follows the list; an account from another page keeps its own copy.
    const shown = loadedUsers.find((user) => user.id === detailDialogUser.value?.id)
    if (shown) detailDialogUser.value = shown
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
        openUserDetails(focusedUser)
        openEditDialog(focusedUser)
        focusUserId.value = null
        const query = { ...route.query }
        delete query.focusUser
        void router.replace({ path: route.path, query })
      }
    }
  } catch (err) {
    error.value = err.message
  } finally {
    usersLoading.value = false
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

// The rows have no id: by place, deleting one would look like deleting the last.
const donationKeys = new WeakMap()
let lastDonationKey = 0
function rowKey(donation) {
  if (!donationKeys.has(donation)) donationKeys.set(donation, lastDonationKey += 1)
  return donationKeys.get(donation)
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
  if (!await askConfirm(t('adminUsers.steamBlacklistDeleteConfirm', { steamId: entry.steam_id }))) return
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

// The ratings as the edit form showed them when it opened.
let openedRatings = {}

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
    iracing_id: user.iracing_id || '',
    email: user.email || '',
    first_name: user.first_name || '',
    last_name: user.last_name || '',
    nickname: user.nickname || '',
    pilot_number: formatPilotNumber(user.pilot_number),
    country: user.country || '',
    discord: user.discord || '',
    games: user.games?.length ? [...user.games] : ['ACC'],
    sr: Number(user.sr ?? 5),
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
  openedRatings = { sr: editForm.value.sr, game_ratings: { ...gameRatings } }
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
  if (detailDialogUser.value?.id === updatedUser.id) detailDialogUser.value = updatedUser
  if (updatedUser.id === state.user?.id) {
    setSession(state.token, updatedUser)
  }
}

function mergeAdminUserSnapshot(user, changes) {
  if (!user || !changes) return
  const updatedUser = { ...user, ...changes }
  updateUserInList(updatedUser)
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
      ...changedRatings(editForm.value, openedRatings)
    }
    // Only when changed: the pilot's own request for an ID stays in moderation otherwise.
    const iracingId = editForm.value.iracing_id.trim() || null
    if (iracingId !== (editDialogUser.value.iracing_id || null)) body.iracing_id = iracingId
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
    if ('iracing_id' in body) mergedUser.iracing_id = body.iracing_id
    updateUserInList(mergedUser)
    editDialogUser.value = mergedUser
    // A picture picked but not uploaded yet goes with the rest; if it fails, the
    // dialog stays open with the reason.
    if (editAvatarFile.value && !(await uploadEditAvatar())) return
    // Saved: the dialog closes and the card behind it shows the result.
    editSaving.value = false
    closeEditDialog()
  } catch (err) {
    error.value = adminDateError(err)
  } finally {
    editSaving.value = false
  }
}

async function uploadEditAvatar() {
  if (!editDialogUser.value || editDialogUser.value.is_system_admin || !editAvatarFile.value) return false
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
    return true
  } catch (err) {
    error.value = err.message
    return false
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
  if (!await askConfirm(t('adminUsers.deleteConfirm', { login: user.login }))) return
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
  openEditDialog(user)
}

function editRolesFromDetails() {
  const user = detailDialogUser.value
  if (!user || user.is_system_admin) return
  openPilotRoleDialog(user)
}

/** Until when the account is restricted, in full (its status says only what). */
function restrictionNote(user) {
  const end = { timeout: user.timeout_end, banned: user.ban_end }[user.status]
  return end ? `${statusLabel(t, user.status)}: ${t('adminUsers.timeoutUntilShort', { date: formatDateTime(end) }).toLowerCase()}` : ''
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
    {
      key: 'profile',
      title: t('adminUsers.groupProfile'),
      rows: [
        { label: t('fields.login'), value: user.login, searchBy: 'login', searchValue: user.login },
        { label: t('fields.nickname'), value: user.nickname, searchBy: 'nickname', searchValue: user.nickname },
        { label: t('fields.firstName'), value: user.first_name, searchBy: 'name', searchValue: user.first_name },
        { label: t('fields.lastName'), value: user.last_name, searchBy: 'name', searchValue: user.last_name },
        { label: t('fields.pilotNumber'), value: `#${formatPilotNumber(user.pilot_number)}`, searchBy: 'pilot_number', searchValue: user.pilot_number },
        { label: t('fields.team'), value: teamShortName(user.team_name, user.team_abbreviation), searchBy: 'team', searchValue: user.team_name || user.team_abbreviation },
        { label: t('adminUsers.teamId'), value: user.team_id },
        { label: t('fields.country'), value: user.country, searchBy: 'country', searchValue: user.country },
        { label: t('fields.email'), value: user.email, searchBy: 'email', searchValue: user.email },
        { label: t('fields.discord'), value: user.discord },
        { label: t('profile.favoriteCar'), value: user.favorite_car },
        { label: t('adminUsers.avatarColor'), value: user.avatar_color },
        { label: t('adminUsers.rolesVisible'), value: user.show_pilot_roles ? t('common.yes') : t('common.no') },
        { label: t('profile.pendingChanges'), value: user.pending_profile_changes ? JSON.stringify(user.pending_profile_changes) : t('common.none') }
      ]
    },
    {
      key: 'racing',
      title: t('adminUsers.groupRacing'),
      rows: [
        { label: t('fields.games'), value: user.games },
        { label: t('fields.rating'), value: formatRating(user.rating) },
        { label: t('adminUsers.simulatorRatings'), value: ratings },
        { label: t('fields.sr'), value: user.sr },
        { label: t('fields.ratingRaces'), value: user.rating_race_count },
        { label: t('adminUsers.excludeFromRer'), value: user.exclude_from_rer ? t('common.yes') : t('common.no') }
      ]
    },
    {
      key: 'account',
      title: t('adminUsers.groupAccount'),
      rows: [
        { label: t('adminUsers.accountId'), value: user.id, searchBy: 'id', searchValue: user.id },
        { label: t('adminUsers.steamBlacklistSteamId'), value: user.steam_id, searchBy: 'steam_id', searchValue: user.steam_id },
        { label: t('fields.iracingId'), value: user.iracing_id },
        { label: t('common.role'), value: roleLabel(t, user.role), searchBy: 'role', searchValue: user.role },
        { label: t('common.status'), value: statusLabel(t, user.status), searchBy: 'status', searchValue: user.status },
        { label: t('adminUsers.systemAdmin'), value: user.is_system_admin ? t('common.yes') : t('common.no') },
        { label: t('fields.joinedAt'), value: formatDateTime(user.created_at) },
        { label: t('profile.updatedAt'), value: formatDateTime(user.updated_at) },
        { label: t('profile.banEnd'), value: formatDateTime(user.ban_end) },
        { label: t('profile.timeoutStart'), value: formatDateTime(user.timeout_start) },
        { label: t('profile.timeoutEnd'), value: formatDateTime(user.timeout_end) }
      ]
    },
    {
      key: 'device',
      title: t('adminUsers.groupDevice'),
      rows: [
        { label: t('adminUsers.device'), value: user.device_label, searchBy: 'device', searchValue: user.device_label },
        { label: t('adminUsers.deviceId'), value: user.device_id, searchBy: 'device_id', searchValue: user.device_id },
        { label: t('adminUsers.linkedAccounts'), value: linkedLogins.length ? `${user.same_device_account_count || linkedLogins.length + 1}: ${linkedLogins.join(', ')}` : t('common.none') },
        { label: t('adminUsers.ipId'), value: user.ip_id, searchBy: 'ip_id', searchValue: user.ip_id },
        { label: t('adminUsers.sharedIpAccounts'), value: linkedIpLogins.length ? `${user.same_ip_account_count || linkedIpLogins.length + 1}: ${linkedIpLogins.join(', ')}` : t('common.none') }
      ]
    }
  ]
}
const detailGroups = computed(() => detailRows(detailDialogUser.value))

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
  if (!await askConfirm(t('adminUsers.deleteRoleConfirm', { name: role.name }))) return
  pilotRoleDeleting.value = { ...pilotRoleDeleting.value, [role.id]: true }
  try {
    await api(`/users/admin/pilot-roles/${role.id}`, { method: 'DELETE' })
    pilotRoles.value = pilotRoles.value.filter((item) => item.id !== role.id)
    const withoutRole = (user) => ({ ...user, pilot_roles: (user.pilot_roles || []).filter((item) => item.id !== role.id) })
    users.value = users.value.map(withoutRole)
    if (detailDialogUser.value) detailDialogUser.value = withoutRole(detailDialogUser.value)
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
    pilotRoleAssignSaving.value = false
    closePilotRoleDialog()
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
  <div class="ui-page ui-shell ui-shell--wide adm adm-page">
    <PageHeader :title="t('nav.admin')" compact />
    <RaceErrorToast :message="dialogOpen ? '' : error" @dismiss="error = ''" />
    <div class="adm-page__layout">
      <AdminNav :section="section" />
      <div class="adm-page__content">
        <Transition name="ui-swap" v-bind="pinnedView">
        <div v-show="section === 'users'" class="admin-section">
          <section class="adm-users" :class="{ 'has-card': cardBeside }" :aria-label="t('adminUsers.usersTitle')">
            <div v-glide-height="isAdminZoneCollapsed('users')" class="adm-users__list adm-panel">
              <div class="adm-users__tools" role="search">
                <input v-model="userSearch" class="ui-input" type="search" :placeholder="t('common.search')" :aria-label="t('common.search')" />
                <select v-model="userSearchBy" class="ui-select" :aria-label="t('adminUsers.searchBy')">
                  <option v-for="option in userSearchOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
                </select>
                <select v-model="userSort" class="ui-select" :aria-label="t('common.sort')">
                  <option value="rating_desc">{{ t('sort.ratingDesc') }}</option>
                  <option value="rating_asc">{{ t('sort.ratingAsc') }}</option>
                  <option value="sr_desc">{{ t('sort.srDesc') }}</option>
                  <option value="sr_asc">{{ t('sort.srAsc') }}</option>
                  <option value="alpha_asc">{{ t('sort.alphaAsc') }}</option>
                  <option value="alpha_desc">{{ t('sort.alphaDesc') }}</option>
                </select>
                <select v-model="userRatingGame" class="ui-select" :aria-label="t('fields.game')">
                  <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
                </select>
                <button class="ui-btn ui-btn--ghost ui-btn--icon adm-users__fold" type="button" :aria-expanded="!isAdminZoneCollapsed('users')" :title="isAdminZoneCollapsed('users') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :aria-label="isAdminZoneCollapsed('users') ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="toggleAdminZone('users')"><ChevronDown :size="18" /></button>
              </div>
              <Transition name="ui-swap" v-bind="pinned"><PilotTable v-show="!isAdminZoneCollapsed('users')" :users="visibleUsers" :selected-id="detailDialogUser?.id ?? null" :game="userRatingGame" :loading="usersLoading" :match-note="sharedAccountTooltip" @open="openUserDetails" @matches="openRelatedAccounts" /></Transition>
              <Transition name="ui-swap" v-bind="pinned"><PaginationControls v-show="!isAdminZoneCollapsed('users')" v-model:page="page" class="adm-users__pages" :page-size="pageSize" :loaded-count="visibleUsers.length" :has-next="hasNextPage" /></Transition>
            </div>
            <Teleport to="body" :disabled="wideWindow">
              <Transition name="ui-swap" v-bind="pinnedView">
              <PilotCard
                v-if="detailDialogUser && section === 'users'"
                class="adm"
                :user="detailDialogUser"
                :groups="detailGroups"
                :roles="roleOptionsFor(detailDialogUser)"
                :busy="Boolean(busyUsers[detailDialogUser.id])"
                :overlay="!wideWindow"
                :can-edit="!detailDialogUser.is_system_admin || canEditFullAccount"
                :is-self="detailDialogUser.id === state.user?.id"
                :can-return="Boolean(returnPilotId)"
                :restriction="restrictionNote(detailDialogUser)"
                :match-note="hasSharedAccountSignal(detailDialogUser) ? sharedAccountTooltip(detailDialogUser) : ''"
                @close="closeUserDetails"
                @return="returnToPilotCard"
                @role="chooseRole(detailDialogUser, $event)"
                @titles="editRolesFromDetails"
                @edit="editUserFromDetails"
                @timeout="openTimeoutDialog(detailDialogUser)"
                @end-timeout="endTimeout(detailDialogUser)"
                @ban="ban(detailDialogUser)"
                @unban="unban(detailDialogUser)"
                @remove="deleteAccount(detailDialogUser)"
                @matches="openRelatedAccounts(detailDialogUser)"
                @search="searchFromDetail"
              />
              </Transition>
            </Teleport>
          </section>

          <div class="adm-feed adm-panel">
            <AdminBlock :title="t('adminUsers.rolesTitle')" :hint="t('adminUsers.rolesLead')" :collapsed="isAdminZoneCollapsed('pilot-roles')" @toggle="toggleAdminZone('pilot-roles')">
              <form class="adm-part" @submit.prevent="createPilotRole">
                <div v-flow class="adm-fields">
                  <label class="adm-field"><span>{{ t('adminUsers.roleName') }}</span><input v-model="pilotRoleForm.name" class="ui-input" maxlength="80" :placeholder="t('adminUsers.roleNamePlaceholder')" required /></label>
                  <label class="adm-field">
                    <span>{{ t('adminUsers.roleDisplayMode') }}</span>
                    <select v-model="pilotRoleForm.display_mode" class="ui-select">
                      <option value="text">{{ t('adminUsers.roleTextMode') }}</option>
                      <option value="text_image">{{ t('adminUsers.roleTextImageMode') }}</option>
                      <option value="image">{{ t('adminUsers.roleImageMode') }}</option>
                    </select>
                  </label>
                  <label class="adm-field">
                    <span>{{ t('adminUsers.roleGame') }}</span>
                    <select v-model="pilotRoleForm.game" class="ui-select" :title="t('adminUsers.roleGameHint')">
                      <option value="">{{ roleGameDefault(pilotRoleForm.name) }}</option>
                      <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
                    </select>
                  </label>
                  <label v-if="pilotRoleForm.display_mode !== 'image'" class="adm-field"><span>{{ t('adminUsers.roleBorderColor') }}</span><input v-model="pilotRoleForm.border_color" type="color" /></label>
                  <div v-if="pilotRoleForm.display_mode !== 'text'" v-flow class="adm-field">
                    <span>{{ t('adminUsers.roleImage') }}</span>
                    <FilePicker :label="t('adminUsers.roleImage')" :file="pilotRoleImageFile" @pick="setPilotRoleFile"><img v-if="pilotRoleImagePreview" class="adm-role-preview" :src="pilotRoleImagePreview" alt="" /></FilePicker>
                  </div>
                </div>
                <div class="adm-actions"><button class="ui-btn ui-btn--primary" type="submit" :disabled="pilotRoleSaving"><Plus :size="16" />{{ t('adminUsers.addRole') }}</button></div>
              </form>
              <ul v-if="pilotRoles.length" v-flow class="adm-list">
                <li v-for="role in pilotRoles" :key="role.id" class="adm-row">
                  <div class="adm-row__text">
                    <div><PilotRoles :roles="[role]" /></div>
                    <span>{{ [pilotRoleModeLabel(role.display_mode || (role.image_url ? 'text_image' : 'text')), titleGame(role)].filter(Boolean).join(' · ') }}</span>
                  </div>
                  <div class="adm-row__end">
                    <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :disabled="pilotRoleEditSaving" :title="t('adminUsers.editRole')" :aria-label="`${t('adminUsers.editRole')}: ${role.name}`" @click="openPilotRoleEditor(role)"><Edit3 :size="16" /></button>
                    <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :disabled="pilotRoleDeleting[role.id]" :title="t('adminUsers.deleteRole')" :aria-label="`${t('adminUsers.deleteRole')}: ${role.name}`" @click="deletePilotRole(role)"><Trash2 :size="16" /></button>
                  </div>
                </li>
              </ul>
              <p v-else class="adm-note">{{ t('adminUsers.rolesNotCreated') }}</p>
            </AdminBlock>

            <AdminBlock :title="t('medals.admin.title')" :hint="t('medals.admin.hint')" :collapsed="isAdminZoneCollapsed('medals')" @toggle="toggleAdminZone('medals')">
              <form v-flow class="adm-part" @submit.prevent="awardMedal">
                <fieldset v-flow class="adm-medals" :style="{ '--medal-art': medalTileArt }">
                  <legend>{{ t('medals.admin.medal') }}</legend>
                  <label v-for="code in MEDAL_CODES" :key="code" class="adm-medal medal-host" :class="{ 'is-picked': medalCode === code }">
                    <input v-model="medalCode" class="ui-sr" type="radio" name="medal-code" :value="code" />
                    <MedalArt :code="code" :size="MEDAL_TILE_SIZE" />
                    <span>{{ medalName(t, code) }}</span>
                  </label>
                </fieldset>
                <div class="adm-medal-pilot">
                  <label class="adm-field">
                    <span>{{ t('medals.admin.pilot') }}</span>
                    <input v-model="medalQuery" class="ui-input" type="search" autocomplete="off" :placeholder="t('medals.admin.pilotPlaceholder')" @input="searchMedalPilots" />
                  </label>
                  <button class="ui-btn ui-btn--primary" type="submit" :disabled="!medalPilot || medalHeld || medalSaving">
                    <Award :size="16" />
                    {{ medalHeld ? t('medals.admin.already') : t('medals.admin.award') }}
                  </button>
                  <div v-flow class="adm-medal-pilot__result">
                    <ul v-if="medalMatches.length" v-flow class="adm-medal-matches">
                      <li v-for="user in medalMatches" :key="user.id">
                        <button type="button" @click="pickMedalPilot(user)">
                          <UserAvatar :src="user.avatar_url" :color="user.avatar_color" :label="user.nickname || user.login" mini />
                          <b>{{ user.nickname }}</b>
                          <span>{{ user.first_name }} {{ user.last_name }} · #{{ formatPilotNumber(user.pilot_number) }}</span>
                        </button>
                      </li>
                    </ul>
                    <p v-else-if="medalSearching" class="adm-note">{{ t('medals.admin.searching') }}</p>
                    <p v-else-if="medalSearched && !medalPilot" class="adm-note">{{ t('medals.admin.noMatches') }}</p>
                    <p v-if="medalPilot" class="adm-medal-picked">
                      <UserAvatar :src="medalPilot.avatar_url" :color="medalPilot.avatar_color" :label="medalPilot.nickname || medalPilot.login" mini />
                      <b>{{ medalPilot.nickname }}</b>
                      <span>{{ medalPilot.first_name }} {{ medalPilot.last_name }} · #{{ formatPilotNumber(medalPilot.pilot_number) }}</span>
                    </p>
                    <span v-if="medalNotice" class="adm-saved" role="status"><Check :size="16" />{{ medalNotice }}</span>
                  </div>
                </div>
                <p v-if="medalError" class="ui-alert" role="alert">{{ medalError }}</p>
              </form>
              <div v-flow class="adm-part">
                <h3>{{ t('medals.admin.listTitle') }}</h3>
                <ul v-if="awardedMedals.length" v-flow class="adm-list">
                  <li v-for="row in awardedMedals" :key="row.id" class="adm-row">
                    <MedalArt :code="row.medal" :size="26" />
                    <div class="adm-row__text">
                      <strong>{{ row.nickname }} · {{ medalName(t, row.medal) }}</strong>
                      <span>#{{ formatPilotNumber(row.pilot_number) }} · {{ formatDateTime(row.awarded_at) }}</span>
                    </div>
                    <button class="ui-btn ui-btn--sm" type="button" @click="revokeMedal(row)">{{ t('medals.admin.revoke') }}</button>
                  </li>
                </ul>
                <p v-else class="adm-note">{{ t('medals.admin.listEmpty') }}</p>
              </div>
            </AdminBlock>

            <AdminBlock tag="form" :title="t('adminUsers.licenseTitle')" :hint="t('adminUsers.licenseHint')" :collapsed="isAdminZoneCollapsed('licenses')" @toggle="toggleAdminZone('licenses')" @submit="saveLicenseSettings">
              <div class="adm-list adm-licenses">
                <div v-for="tier in licenseTiers" :key="tier.min_rating" class="adm-license">
                  <span class="adm-license__range">{{ licenseRange(tier) }}</span>
                  <input v-model="tier.name" class="ui-input" maxlength="30" required :aria-label="`${t('fields.name')}: ${licenseRange(tier)}`" />
                  <input v-model="tier.color" type="color" :aria-label="`${t('adminUsers.licenseColor')}: ${licenseRange(tier)}`" />
                  <span class="license-badge" :style="licenseBadgeStyle(tier)">{{ tier.name }}</span>
                </div>
              </div>
              <template #actions><SaveActions :saving="licenseSaving" :saved="licenseSaved" /></template>
            </AdminBlock>

            <AdminBlock :title="t('adminUsers.steamBlacklistTitle')" :hint="t('adminUsers.steamBlacklistHint')" :collapsed="isAdminZoneCollapsed('steam-blacklist')" @toggle="toggleAdminZone('steam-blacklist')">
              <template #aside>
                <div class="adm-actions">
                  <label class="ui-btn ui-btn--sm adm-import" :aria-disabled="steamBlacklistImporting">
                    <Upload :size="15" />
                    {{ steamBlacklistImporting ? t('common.loading') : t('adminUsers.steamBlacklistImport') }}
                    <input class="ui-sr" type="file" accept=".xlsx,.csv,.tsv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" :disabled="steamBlacklistImporting" @change="importSteamBlacklist" />
                  </label>
                  <a class="ui-btn ui-btn--ghost ui-btn--sm" href="/templates/steam-blacklist-example.xlsx" download="steam-blacklist-example.xlsx"><Download :size="15" />{{ t('adminUsers.steamBlacklistTemplate') }}</a>
                </div>
              </template>
              <form class="adm-ban" @submit.prevent="addSteamBlacklistEntry">
                <label class="adm-field"><span>{{ t('adminUsers.steamBlacklistSteamId') }}</span><input v-model="steamBlacklistForm.steam_id" class="ui-input ui-mono" type="text" inputmode="numeric" pattern="[0-9]+" required /></label>
                <label class="adm-field"><span>{{ t('adminUsers.steamBlacklistReason') }}</span><input v-model="steamBlacklistForm.reason" class="ui-input" type="text" maxlength="1000" required /></label>
                <button class="ui-btn ui-btn--primary" type="submit" :disabled="steamBlacklistSaving"><Plus :size="16" />{{ t('adminUsers.steamBlacklistAdd') }}</button>
              </form>
              <ul v-if="steamBlacklist.length" v-flow class="adm-list">
                <li v-for="entry in steamBlacklist" :key="entry.id" class="adm-ban">
                  <input v-model="entry.steam_id" class="ui-input ui-mono" type="text" inputmode="numeric" pattern="[0-9]+" :aria-label="t('adminUsers.steamBlacklistSteamId')" />
                  <input v-model="entry.reason" class="ui-input" type="text" maxlength="1000" :aria-label="`${t('adminUsers.steamBlacklistReason')}: ${entry.steam_id}`" />
                  <div class="adm-row__end">
                    <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :disabled="steamBlacklistRowSaving[entry.id]" :title="t('adminUsers.steamBlacklistSave')" :aria-label="`${t('adminUsers.steamBlacklistSave')}: ${entry.steam_id}`" @click="saveSteamBlacklistEntry(entry)"><Save :size="16" /></button>
                    <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${entry.steam_id}`" @click="removeSteamBlacklistEntry(entry)"><Trash2 :size="16" /></button>
                  </div>
                </li>
              </ul>
              <p v-else class="adm-note">{{ t('adminUsers.steamBlacklistEmpty') }}</p>
              <span v-if="steamBlacklistSaved" class="adm-saved" role="status"><Check :size="16" />{{ t('common.saved') }}</span>
            </AdminBlock>
          </div>
        </div>
        </Transition>
        <Transition name="ui-swap" v-bind="pinnedView">
        <div v-show="section === 'races'" class="admin-section">
          <div class="adm-feed adm-panel">
            <RaceAssetsEditor @error="error = $event" @saved="raceCatalogue = $event" />
            <CarModsEditor :catalogue="raceCatalogue" />
            <AdminBlock tag="form" :title="t('adminUsers.fanVoteTitle')" :hint="t('adminUsers.fanVoteHint')" :collapsed="isAdminZoneCollapsed('fan-vote')" @toggle="toggleAdminZone('fan-vote')" @submit="saveFanVoteConfig">
              <div class="adm-settings">
                <label class="adm-setting"><span>{{ t('adminUsers.fanVoteDurationField') }}</span><input v-model.number="fanVoteDurationHours" class="ui-input" type="number" min="1" max="168" required /></label>
              </div>
              <template #actions><SaveActions :saving="fanVoteSaving" :saved="fanVoteSaved" /></template>
            </AdminBlock>
          </div>
        </div>
        </Transition>
        <Transition name="ui-swap" v-bind="pinnedView">
        <div v-show="section === 'teams'" class="admin-section">
          <div class="adm-feed adm-panel">
            <AdminBlock tag="form" :title="t('adminUsers.teamLimitTitle')" :hint="t('adminUsers.teamLimitHint')" :collapsed="isAdminZoneCollapsed('team-limit')" @toggle="toggleAdminZone('team-limit')" @submit="saveTeamLimit">
              <div class="adm-settings">
                <label class="adm-setting"><span>{{ t('adminUsers.teamLimitField') }}</span><input v-model.number="teamLimit" class="ui-input" type="number" min="1" max="100" required /></label>
              </div>
              <template #actions><SaveActions :saving="teamLimitSaving" :saved="settingsSaved" /></template>
            </AdminBlock>
            <AdminBlock :title="t('adminUsers.teamLiveryArchivesTitle')" :hint="t('adminUsers.teamLiveryArchivesHint')" :collapsed="isAdminZoneCollapsed('team-liveries')" @toggle="toggleAdminZone('team-liveries')">
              <div v-flow class="adm-actions">
                <button class="ui-btn" type="button" :disabled="teamLiveryArchivesDownloading" @click="downloadTeamLiveryArchives">
                  <Archive :size="16" />
                  {{ teamLiveryArchivesDownloading ? t('adminUsers.teamLiveryArchivesDownloading') : t('adminUsers.downloadTeamLiveryArchives') }}
                </button>
                <span v-if="teamLiveryArchivesDownloaded" class="adm-saved" role="status"><Check :size="16" />{{ t('adminUsers.teamLiveryArchivesDownloaded') }}</span>
              </div>
            </AdminBlock>
            <AdminBlock :title="t('teamsPage.legacy.admin.title')" :hint="t('teamsPage.legacy.admin.hint')" :collapsed="isAdminZoneCollapsed('legacy-teams')" @toggle="toggleAdminZone('legacy-teams')">
              <ul v-if="legacyTeams.length" v-flow class="adm-legacy">
                <li v-for="team in legacyTeams" :key="team.id">
                  <button
                    class="adm-legacy__team"
                    :class="{ 'is-legacy': team.is_legacy }"
                    :style="teamStyle(team.avatar_color)"
                    type="button"
                    :aria-pressed="team.is_legacy"
                    :disabled="legacyBusy[team.id]"
                    @click="toggleLegacy(team)"
                  >
                    <TeamAvatar :src="team.avatar_url" :color="team.avatar_color" :label="team.name" mini />
                    <span class="adm-legacy__code">{{ team.abbreviation }}</span>
                    <span class="adm-legacy__name" :title="team.name">{{ team.name }}</span>
                    <span v-if="team.is_legacy" class="adm-legacy__state">{{ t('teamsPage.legacy.admin.on') }}</span>
                  </button>
                </li>
              </ul>
              <p v-else class="adm-note">{{ t('teamsPage.legacy.admin.empty') }}</p>
              <p v-if="legacyError" class="ui-alert" role="alert">{{ legacyError }}</p>
            </AdminBlock>
          </div>
        </div>
        </Transition>
        <Transition name="ui-swap" v-bind="pinnedView">
        <div v-show="section === 'design'" class="admin-section">
          <div class="adm-feed adm-panel">
            <AdminBlock :title="t('adminUsers.logoTitle')" :hint="t('adminUsers.logoHint')" :collapsed="isAdminZoneCollapsed('logos')" @toggle="toggleAdminZone('logos')">
              <div v-flow class="adm-pair">
                <ImageSlot v-for="theme in ['light', 'dark']" :key="theme" :label="t(`adminUsers.${theme}Logo`)" :surface="theme" :src="brandingSettings[`${theme}_logo_url`]" :file="logoFiles[theme]" :saving="logoSaving[theme]" :saved="logoSaved[theme]" @pick="setLogoFile(theme, $event)" @upload="uploadLogo(theme)" />
              </div>
            </AdminBlock>
            <AdminBlock tag="form" :title="t('adminUsers.browserBrandingTitle')" :hint="t('adminUsers.browserBrandingHint')" :collapsed="isAdminZoneCollapsed('browser-branding')" @toggle="toggleAdminZone('browser-branding')" @submit="saveBrowserTitle">
              <div class="adm-branding">
                <ImageSlot shape="square" :label="t('adminUsers.browserIconField')" :src="brandingSettings.browser_icon_url" :file="browserIconFile" :saving="browserIconSaving" :saved="browserIconSaved" @pick="setBrowserIconFile" @upload="uploadBrowserIcon" />
                <div class="adm-part">
                  <label class="adm-field"><span>{{ t('adminUsers.browserTitleField') }}</span><input v-model="browserTitle" class="ui-input" type="text" maxlength="120" required /></label>
                  <label class="adm-field"><span>{{ t('adminUsers.browserDescriptionField') }}</span><textarea v-model="browserDescription" class="ui-textarea" maxlength="320" rows="3" /></label>
                </div>
              </div>
              <template #actions><SaveActions :saving="browserTitleSaving" :saved="browserTitleSaved" /></template>
            </AdminBlock>
            <AdminBlock :title="t('adminUsers.defaultAvatarTitle')" :hint="t('adminUsers.defaultAvatarHint')" :collapsed="isAdminZoneCollapsed('avatar')" @toggle="toggleAdminZone('avatar')">
              <ImageSlot shape="round" :label="t('adminUsers.defaultAvatarField')" :src="brandingSettings.default_avatar_url" :file="defaultAvatarFile" :saving="defaultAvatarSaving" :saved="defaultAvatarSaved" @pick="setDefaultAvatarFile" @upload="uploadDefaultAvatar" />
            </AdminBlock>
            <AdminBlock :title="t('adminUsers.weatherImagesTitle')" :hint="t('adminUsers.weatherImagesHint')" :collapsed="isAdminZoneCollapsed('weather')" @toggle="toggleAdminZone('weather')">
              <div class="adm-weather">
                <div v-for="condition in weatherConditions" :key="condition.key" class="adm-part">
                  <h3>{{ condition.label }}</h3>
                  <div v-flow class="adm-pair">
                    <ImageSlot
                      v-for="theme in ['light', 'dark']"
                      :key="theme"
                      :surface="theme"
                      :context="condition.label"
                      :label="theme === 'light' ? t('common.lightTheme') : t('common.darkTheme')"
                      :src="weatherImages[`${condition.key}_${theme}_url`]"
                      :file="weatherImageFiles[`${condition.key}_${theme}`]"
                      :saving="weatherImageSaving[`${condition.key}_${theme}`]"
                      :saved="weatherImageSaved[`${condition.key}_${theme}`]"
                      @pick="setWeatherImageFile(condition.key, theme, $event)"
                      @upload="uploadWeatherImage(condition.key, theme)"
                    />
                  </div>
                </div>
              </div>
            </AdminBlock>
            <AdminBlock :title="t('winter.adminTitle')" :hint="t('winter.adminHint')" :collapsed="isAdminZoneCollapsed('season')" @toggle="toggleAdminZone('season')">
              <div class="adm-settings">
                <label class="adm-setting adm-switch">
                  <span>{{ t('winter.adminToggle') }}</span>
                  <input type="checkbox" role="switch" :checked="season.winter" :disabled="winterSaving || !season.loaded" @change="toggleWinterMode" />
                </label>
                <div class="adm-setting adm-setting--wrap">
                  <span>{{ t('winter.paletteLabel') }}</span>
                  <SegmentedControl :model-value="season.palette" :options="winterPaletteOptions" size="sm" :aria-label="t('winter.paletteLabel')" @update:model-value="changeWinterPalette" />
                </div>
              </div>
              <p class="adm-note">{{ t('winter.paletteHint') }}</p>
              <p v-if="winterError" class="ui-alert" role="alert">{{ winterError }}</p>
            </AdminBlock>
          </div>
        </div>
        </Transition>
        <Transition name="ui-swap" v-bind="pinnedView">
        <div v-show="section === 'system'" class="admin-section">
          <div v-flow class="adm-feed adm-panel">
            <AdminBlock tag="form" :title="t('adminUsers.systemTitle')" :hint="t('adminUsers.systemHint')" :collapsed="isAdminZoneCollapsed('system')" @toggle="toggleAdminZone('system')" @submit="saveSystemSettings">
              <div class="adm-settings">
                <label class="adm-setting"><span>{{ t('adminUsers.rateLimitField') }}</span><input v-model.number="systemSettings.requests_per_user_per_minute" class="ui-input" type="number" min="1" max="10000" required /></label>
                <label class="adm-setting"><span>{{ t('adminUsers.rateLimitIpField') }}</span><input v-model.number="systemSettings.requests_per_ip_per_minute" class="ui-input" type="number" min="1" max="10000" required /></label>
                <label class="adm-setting"><span>{{ t('adminUsers.ratingCoefficientField') }}</span><input v-model.number="systemSettings.rating_change_coefficient" class="ui-input" type="number" min="0.01" max="10" step="0.01" required /></label>
                <label class="adm-setting"><span>{{ t('adminUsers.srPerRaceField') }}</span><input v-model.number="systemSettings.sr_per_race" class="ui-input" type="number" min="0" max="100" step="0.01" required /></label>
                <label class="adm-setting adm-switch"><span>{{ t('adminUsers.showSetupsField') }}</span><input v-model="systemSettings.show_setups_section" type="checkbox" role="switch" /></label>
              </div>
              <template #actions><SaveActions :saving="systemSettingsSaving" :saved="systemSettingsSaved" /></template>
            </AdminBlock>
            <RateLimitsEditor :collapsed="isAdminZoneCollapsed('rate-limits')" @toggle="toggleAdminZone('rate-limits')" />
            <AdminBlock tag="form" :title="t('adminUsers.twitchFallbackTitle')" :hint="t('adminUsers.twitchFallbackHint')" :collapsed="isAdminZoneCollapsed('twitch')" @toggle="toggleAdminZone('twitch')" @submit="saveTwitchConfig">
              <div class="adm-fields adm-fields--fill">
                <label class="adm-field"><span>{{ t('adminUsers.twitchFallbackUrl') }}</span><input v-model="twitchConfig.fallback_video_url" class="ui-input" type="text" placeholder="https://www.twitch.tv/videos/1234567890" /></label>
                <label class="adm-field"><span>{{ t('adminUsers.twitchFallbackTitleField') }}</span><input v-model="twitchConfig.fallback_video_title" class="ui-input" type="text" maxlength="120" :placeholder="t('twitch.latestVideo')" /></label>
              </div>
              <template #actions><SaveActions :saving="twitchConfigSaving" :saved="twitchConfigSaved" /></template>
            </AdminBlock>
            <AdminBlock tag="form" :title="t('adminUsers.donationTitle')" :hint="t('adminUsers.donationHint')" :collapsed="isAdminZoneCollapsed('donations')" @toggle="toggleAdminZone('donations')" @submit="saveDonationSettings">
              <label class="adm-field"><span>{{ t('adminUsers.donationUrl') }}</span><input v-model="donationSettings.donation_url" class="ui-input" type="url" placeholder="https://www.donationalerts.com/r/..." /></label>
              <div v-flow class="adm-part">
                <div class="adm-part__head">
                  <h3>{{ t('main.topDonations') }}</h3>
                  <button class="ui-btn ui-btn--sm" type="button" :disabled="donationSettings.top_donations.length >= 5" @click="addDonationEntry"><Plus :size="15" />{{ t('adminUsers.addDonation') }}</button>
                </div>
                <div v-if="donationSettings.top_donations.length" v-flow class="adm-list">
                  <div v-for="(donation, index) in donationSettings.top_donations" :key="rowKey(donation)" class="adm-donation">
                    <label class="adm-field"><span>{{ t('adminUsers.donationName') }}</span><input v-model="donation.name" class="ui-input" maxlength="80" /></label>
                    <label class="adm-field"><span>{{ t('adminUsers.donationAmount') }}</span><input v-model="donation.amount" class="ui-input" maxlength="40" placeholder="1000 RUB" /></label>
                    <label class="adm-field"><span>{{ t('adminUsers.donationMessage') }}</span><input v-model="donation.message" class="ui-input" maxlength="120" /></label>
                    <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${donation.name || index + 1}`" @click="removeDonationEntry(index)"><Trash2 :size="16" /></button>
                  </div>
                </div>
              </div>
              <template #actions><SaveActions :saving="donationSaving" :saved="donationSaved" /></template>
            </AdminBlock>
            <AuditLogPanel ref="auditLogPanel" @clear="openDangerDialog('audit')" />
            <AdminBlock v-if="canUseDangerZone" :title="t('adminUsers.dangerTitle')" :hint="t('adminUsers.dangerHint')" :collapsed="isAdminZoneCollapsed('danger')" @toggle="toggleAdminZone('danger')">
              <p v-if="dangerResult" class="adm-saved" role="status"><Check :size="16" />{{ dangerResult }}</p>
              <ul v-flow class="adm-list">
                <li v-for="key in ['backup', 'restore', 'races', 'pilots']" :key="key" class="adm-row adm-row--wrap">
                  <div class="adm-row__text">
                    <strong>{{ t(dangerActions[key].titleKey) }}</strong>
                    <span>{{ t(dangerActions[key].descriptionKey) }}</span>
                  </div>
                  <div class="adm-row__end">
                    <button class="ui-btn ui-btn--sm" :class="{ 'ui-btn--danger': key !== 'backup' }" type="button" :aria-label="t(dangerActions[key].titleKey)" @click="openDangerDialog(key)">
                      <component :is="dangerIcons[key]" :size="15" />
                      {{ t(dangerVerbs[key]) }}
                    </button>
                  </div>
                </li>
              </ul>
            </AdminBlock>
          </div>
        </div>
        </Transition>
      </div>
    </div>

    <Teleport to="body">
    <Transition name="ui-modal">
    <AdminDialog v-if="pilotRoleEditDialog" :error="error" :title="t('adminUsers.editRoleTitle')" :subtitle="t('adminUsers.editRoleHint')" :busy="pilotRoleEditSaving" @close="closePilotRoleEditor" @submit="savePilotRoleEdit">
      <div class="adm-role-sample"><PilotRoles :roles="[{ ...pilotRoleEditDialog, ...pilotRoleEditForm, image_url: pilotRoleEditPreview || pilotRoleEditDialog.image_url }]" /></div>
      <div v-flow class="adm-fields">
        <label class="adm-field"><span>{{ t('adminUsers.roleName') }}</span><input v-model="pilotRoleEditForm.name" class="ui-input" maxlength="80" required /></label>
        <label class="adm-field">
          <span>{{ t('adminUsers.roleDisplayMode') }}</span>
          <select v-model="pilotRoleEditForm.display_mode" class="ui-select">
            <option value="text">{{ t('adminUsers.roleTextMode') }}</option>
            <option value="text_image">{{ t('adminUsers.roleTextImageMode') }}</option>
            <option value="image">{{ t('adminUsers.roleImageMode') }}</option>
          </select>
        </label>
        <label class="adm-field">
          <span>{{ t('adminUsers.roleGame') }}</span>
          <select v-model="pilotRoleEditForm.game" class="ui-select">
            <option value="">{{ roleGameDefault(pilotRoleEditForm.name) }}</option>
            <option v-for="option in gameOptions(t)" :key="option.value" :value="option.value">{{ option.label }}</option>
          </select>
        </label>
        <label v-if="pilotRoleEditForm.display_mode !== 'image'" class="adm-field"><span>{{ t('adminUsers.roleBorderColor') }}</span><input v-model="pilotRoleEditForm.border_color" type="color" /></label>
        <div v-if="pilotRoleEditForm.display_mode !== 'text'" class="adm-field adm-field--full">
          <span>{{ t('adminUsers.roleImage') }}</span>
          <FilePicker :label="t('adminUsers.roleImage')" :file="pilotRoleEditFile" @pick="setPilotRoleEditFile" />
          <p class="adm-note">{{ t('adminUsers.roleImageHint') }}</p>
        </div>
      </div>
      <p class="adm-note">{{ t('adminUsers.roleGameHint') }}</p>
      <template #actions>
        <button class="ui-btn" type="button" :disabled="pilotRoleEditSaving" @click="closePilotRoleEditor">{{ t('common.cancel') }}</button>
        <button class="ui-btn ui-btn--primary" type="submit" :disabled="pilotRoleEditSaving">{{ pilotRoleEditSaving ? t('common.saving') : t('common.save') }}</button>
      </template>
    </AdminDialog>
    </Transition>

    <Transition name="ui-modal">
    <AdminDialog v-if="relatedAccountsDialog" size="lg" :title="t('adminUsers.relatedAccountsTitle')" :subtitle="`${relatedAccountsDialog.sourceUser.login} · #${formatPilotNumber(relatedAccountsDialog.sourceUser.pilot_number)}`" @close="closeRelatedAccounts">
      <p v-if="relatedAccountsLoading" class="adm-note" role="status">{{ t('adminUsers.relatedLookupLoading') }}</p>
      <p v-if="relatedAccountsError" class="ui-alert" role="status">{{ relatedAccountsError }}</p>
      <template v-if="!relatedAccountsLoading">
        <section v-for="group in relatedGroups" :key="group.key" v-flow class="adm-part">
          <h3>{{ group.title }}</h3>
          <p v-if="!group.accounts.length" class="adm-note">{{ t('adminUsers.relatedLookupEmpty') }}</p>
          <ul v-else v-flow class="adm-list">
            <li v-for="account in group.accounts" :key="account.id" class="adm-row">
              <UserAvatar mini :src="account.avatar_url" :color="account.avatar_color" :label="account.nickname || account.login" />
              <div v-flow class="adm-row__text">
                <strong>{{ account.nickname || `${account.first_name || ''} ${account.last_name || ''}`.trim() || account.login }}</strong>
                <span>@{{ account.login }} · #{{ formatPilotNumber(account.pilot_number) }} · ID {{ account.id }} · {{ roleLabel(t, account.role) }}</span>
                <span v-if="account.device_label">{{ t('adminUsers.relatedDeviceSnapshot', { value: account.device_label }) }}</span>
                <span v-if="account.device_id">{{ t('adminUsers.relatedDeviceIdSnapshot', { value: account.device_id }) }}</span>
                <span v-if="account.ip_id">{{ t('adminUsers.relatedIpSnapshot', { value: account.ip_id }) }}</span>
              </div>
              <AccountStatus :user="account" />
              <button class="ui-btn ui-btn--sm" type="button" @click="openRelatedUserCard(account)">{{ t('adminUsers.openMatchedAccount') }}</button>
            </li>
          </ul>
        </section>
      </template>
    </AdminDialog>
    </Transition>

    <Transition name="ui-modal">
    <AdminDialog v-if="activeDangerAction" :error="error" :title="t(activeDangerAction.titleKey)" :subtitle="t(activeDangerAction.descriptionKey)" :busy="dangerSaving" @close="closeDangerDialog" @submit="runDangerAction">
      <p class="ui-alert">{{ t('adminUsers.dangerModalHint', { phrase: activeDangerAction.code }) }}</p>
      <div v-if="activeDangerAction.kind === 'restore'" v-flow class="adm-field">
        <span>{{ t('adminUsers.databaseDumpFile') }}</span>
        <FilePicker :label="t('adminUsers.databaseDumpFile')" accept=".dump,.backup,application/octet-stream" :file="databaseDumpFile" @pick="setDatabaseDumpFile"><span v-if="databaseDumpFile" class="adm-note">{{ (databaseDumpFile.size / 1048576).toFixed(1) }} MB</span></FilePicker>
        <p class="adm-note">{{ t('adminUsers.databaseDumpLimit') }}</p>
      </div>
      <label class="adm-field"><span>{{ t('adminUsers.confirmationOne') }}</span><input v-model="dangerForm.confirmation" class="ui-input" autocomplete="off" :placeholder="activeDangerAction.code" required /></label>
      <label class="adm-field"><span>{{ t('adminUsers.confirmationTwo') }}</span><input v-model="dangerForm.confirmation_repeat" class="ui-input" autocomplete="off" :placeholder="activeDangerAction.code" required /></label>
      <label class="adm-field"><span>{{ t('adminUsers.dangerPassword') }}</span><input v-model="dangerForm.password" class="ui-input" type="password" autocomplete="off" required /></label>
      <template #actions>
        <button class="ui-btn" type="button" :disabled="dangerSaving" @click="closeDangerDialog">{{ t('common.cancel') }}</button>
        <button class="ui-btn" :class="activeDangerAction.kind === 'download' ? 'ui-btn--primary' : 'ui-btn--danger'" type="submit" :disabled="dangerSaving || !dangerFormValid">
          <component :is="dangerIcons[dangerDialog] || Trash2" :size="16" />
          {{ dangerSaving && activeDangerAction.kind === 'restore' ? t('adminUsers.databaseRestoring') : t(dangerVerbs[dangerDialog] || activeDangerAction.submitKey) }}
        </button>
      </template>
    </AdminDialog>
    </Transition>

    <Transition name="ui-modal">
    <AdminDialog v-if="timeoutDialogUser" :error="error" size="sm" :title="t('adminUsers.timeoutTitle')" :subtitle="t('adminUsers.timeoutUser', { login: timeoutDialogUser.login })" :busy="timeoutSaving" @close="closeTimeoutDialog" @submit="issueTimeout">
      <label class="adm-field">
        <span>{{ t('adminUsers.timeoutUntil') }}</span>
        <input v-model="timeoutUntil" class="ui-input" type="datetime-local" :min="timeoutMin()" required />
        <ZonedTimeNote :wall="timeoutUntil" :zone="adminZone" :original="adminDateOriginals.timeout_until || ''" :choice="adminDateChoices.timeout_until || null" @update:choice="adminDateChoices.timeout_until = $event" />
        <small class="adm-note">{{ t('formTime.zone', { zone: timeZoneLabel(adminZone) }) }}</small>
      </label>
      <p class="adm-note">{{ t('adminUsers.timeoutHint') }}</p>
      <template #actions>
        <button class="ui-btn" type="button" :disabled="timeoutSaving" @click="closeTimeoutDialog">{{ t('common.cancel') }}</button>
        <button class="ui-btn ui-btn--primary" type="submit" :disabled="timeoutSaving"><Timer :size="16" />{{ t('adminUsers.issueTimeout') }}</button>
      </template>
    </AdminDialog>
    </Transition>

    <Transition name="ui-modal">
    <AdminDialog v-if="pilotRoleDialogUser" :error="error" :title="t('adminUsers.rolesOfPilot')" :subtitle="`${pilotRoleDialogUser.first_name} ${pilotRoleDialogUser.last_name} · @${pilotRoleDialogUser.login}`" :busy="pilotRoleAssignSaving" @close="closePilotRoleDialog" @submit="savePilotRoles">
      <div v-if="pilotRoles.length" v-flow class="adm-list">
        <label v-for="role in pilotRoles" :key="role.id" class="adm-row adm-role-option">
          <input type="checkbox" :checked="pilotRoleSelection.includes(role.id)" @change="togglePilotRole(role.id)" />
          <PilotRoles :roles="[role]" />
        </label>
      </div>
      <p v-else class="adm-note">{{ t('adminUsers.createRoleFirst') }}</p>
      <template #actions>
        <button class="ui-btn" type="button" :disabled="pilotRoleAssignSaving" @click="closePilotRoleDialog">{{ t('common.cancel') }}</button>
        <button class="ui-btn ui-btn--primary" type="submit" :disabled="pilotRoleAssignSaving">{{ pilotRoleAssignSaving ? t('common.saving') : t('common.save') }}</button>
      </template>
    </AdminDialog>
    </Transition>

    <Transition name="ui-modal">
    <AdminDialog v-if="editDialogUser" :error="error" size="lg" :title="t('adminUsers.editProfileTitle')" :subtitle="`${editDialogUser.login} · #${formatPilotNumber(editDialogUser.pilot_number)}`" :busy="editSaving || editAvatarSaving" @close="closeEditDialog" @submit="saveUserProfile">
      <template v-if="returnPilotId" #tools>
        <button class="ui-btn ui-btn--sm" type="button" @click="returnToPilotCard"><ArrowLeft :size="15" />{{ t('adminUsers.backToPilotProfile') }}</button>
      </template>
      <div class="adm-row adm-row--wrap adm-edit-avatar">
        <button type="button" :title="t('avatar.open')" :aria-label="t('avatar.open')" @click="editAvatarViewerOpen = true">
          <UserAvatar :src="editDialogUser.avatar_url" :color="editDialogUser.avatar_color" :label="editDialogUser.nickname || editDialogUser.login" />
        </button>
        <div class="adm-row__text"><strong>{{ t('avatar.userTitle') }}</strong><span>{{ t('avatar.userHint') }}</span></div>
        <div class="adm-row__end">
          <FilePicker :label="t('avatar.userTitle')" :file="editAvatarFile" :disabled="editDialogUser.is_system_admin || editAvatarSaving" @pick="setEditAvatarFile">
            <button v-if="editAvatarFile" class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="editAvatarSaving" @click="uploadEditAvatar"><Upload :size="15" />{{ editAvatarSaving ? t('common.uploading') : t('common.upload') }}</button>
          </FilePicker>
        </div>
      </div>

      <section class="adm-part">
        <h3>{{ t('adminUsers.groupProfile') }}</h3>
        <div v-flow class="adm-fields">
          <label class="adm-field"><span>{{ t('fields.login') }}</span><input v-model="editForm.login" class="ui-input" maxlength="50" :disabled="editDialogUser.is_system_admin" required /></label>
          <label class="adm-field"><span>{{ t('fields.nickname') }}</span><input v-model="editForm.nickname" class="ui-input" maxlength="80" required /></label>
          <label class="adm-field"><span>{{ t('fields.pilotNumber') }}</span><input v-model="editForm.pilot_number" class="ui-input ui-mono" inputmode="numeric" pattern="[0-9]{3}" minlength="3" maxlength="3" placeholder="000" required /></label>
          <label class="adm-field"><span>{{ t('fields.firstName') }}</span><input v-model="editForm.first_name" class="ui-input" maxlength="50" required /></label>
          <label class="adm-field"><span>{{ t('fields.lastName') }}</span><input v-model="editForm.last_name" class="ui-input" maxlength="50" required /></label>
          <div class="adm-field"><span>{{ t('fields.country') }}</span><CountryCombobox v-model="editForm.country" :options="editCountries" /></div>
          <label class="adm-field"><span>{{ t('fields.email') }}</span><input v-model="editForm.email" class="ui-input" type="email" required /></label>
          <label class="adm-field"><span>{{ t('fields.discord') }}</span><input v-model="editForm.discord" class="ui-input" maxlength="100" /></label>
          <label v-if="canEditFullAccount" class="adm-field"><span>{{ t('fields.steamId') }}</span><input v-model="editForm.steam_id" class="ui-input ui-mono" inputmode="numeric" pattern="[0-9]+" maxlength="50" required /></label>
          <div class="adm-field">
            <span>{{ t('fields.iracingId') }}</span>
            <div v-flow class="adm-iracing">
              <input v-model="editForm.iracing_id" class="ui-input ui-mono" inputmode="numeric" :pattern="IRACING_ID_PATTERN" :title="t('iracing.id.invalid')" :placeholder="t('iracing.admin.placeholder')" :aria-label="t('fields.iracingId')" />
              <template v-if="editForm.iracing_id">
                <CopyIdButton :id="editForm.iracing_id" />
                <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :title="t('iracing.admin.clear')" :aria-label="t('iracing.admin.clear')" @click="editForm.iracing_id = ''"><X :size="16" /></button>
              </template>
            </div>
            <small class="adm-note">{{ t('iracing.admin.hint') }}</small>
          </div>
          <label class="adm-field"><span>{{ t('profile.favoriteCar') }}</span><input v-model="editForm.favorite_car" class="ui-input" maxlength="80" /></label>
          <label class="adm-field"><span>{{ t('fields.avatarColor') }}</span><input v-model="editForm.avatar_color" type="color" /></label>
        </div>
        <label class="adm-setting adm-switch"><span>{{ t('profile.showRoles') }}</span><input v-model="editForm.show_pilot_roles" type="checkbox" role="switch" /></label>
      </section>

      <section class="adm-part">
        <h3>{{ t('adminUsers.groupRacing') }}</h3>
        <div class="adm-field"><span>{{ t('fields.games') }}</span><GameCheckboxGroup v-model="editForm.games" /></div>
        <div v-flow class="adm-fields adm-fields--numbers">
          <label v-for="option in gameOptions(t)" :key="option.value" class="adm-field"><span>RER {{ option.label }}</span><input v-model.number="editForm.game_ratings[option.value]" class="ui-input ui-mono" type="number" min="10" max="10000" step="1" required /></label>
          <label class="adm-field"><span>{{ t('fields.sr') }}</span><input v-model.number="editForm.sr" class="ui-input ui-mono" type="number" min="0" max="30" step="0.1" required /></label>
        </div>
        <label class="adm-setting adm-switch">
          <span class="adm-row__text"><strong>{{ t('adminUsers.excludeFromRer') }}</strong><span>{{ t('adminUsers.excludeFromRerHint') }}</span></span>
          <input v-model="editForm.exclude_from_rer" type="checkbox" role="switch" :disabled="editDialogUser.is_system_admin" />
        </label>
      </section>

      <section v-if="canEditFullAccount" class="adm-part">
        <h3>{{ t('adminUsers.fullAccountFields') }}</h3>
        <p class="adm-note">{{ t('adminUsers.fullAccountFieldsHint') }}</p>
        <div class="adm-fields">
          <label class="adm-field">
            <span>{{ t('adminUsers.access') }}</span>
            <select v-model="editForm.role" class="ui-select" :disabled="editDialogUser.is_system_admin">
              <option v-for="role in editableRoles" :key="role" :value="role">{{ roleLabel(t, role) }}</option>
            </select>
          </label>
          <label class="adm-field">
            <span>{{ t('common.status') }}</span>
            <select v-model="editForm.status" class="ui-select" :disabled="editDialogUser.is_system_admin">
              <option v-for="status in editableStatuses" :key="status" :value="status">{{ statusLabel(t, status) }}</option>
            </select>
          </label>
          <label class="adm-field">
            <span>{{ t('fields.team') }}</span>
            <select v-model="editForm.team_id" class="ui-select">
              <option v-for="team in teamOptions" :key="team.id ?? 'none'" :value="team.id">{{ team.id ? `${team.name} · ${team.abbreviation}` : team.name }}</option>
            </select>
          </label>
          <label class="adm-field">
            <span>{{ t('profile.banEnd') }}</span>
            <input v-model="editForm.ban_end" class="ui-input" type="datetime-local" />
            <ZonedTimeNote :wall="editForm.ban_end || ''" :zone="adminZone" :original="adminDateOriginals.ban_end || ''" :choice="adminDateChoices.ban_end || null" @update:choice="adminDateChoices.ban_end = $event" />
          </label>
          <label class="adm-field">
            <span>{{ t('profile.timeoutEnd') }}</span>
            <input v-model="editForm.timeout_end" class="ui-input" type="datetime-local" />
            <ZonedTimeNote :wall="editForm.timeout_end || ''" :zone="adminZone" :original="adminDateOriginals.timeout_end || ''" :choice="adminDateChoices.timeout_end || null" @update:choice="adminDateChoices.timeout_end = $event" />
          </label>
          <label class="adm-field"><span>{{ t('adminUsers.newPassword') }}</span><input v-model="editForm.password" class="ui-input" type="password" autocomplete="new-password" minlength="8" maxlength="128" :placeholder="t('adminUsers.newPasswordHint')" /></label>
        </div>
        <h3>{{ t('adminUsers.raceCountsBySimulator') }}</h3>
        <div v-flow class="adm-fields adm-fields--numbers">
          <label v-for="option in gameOptions(t)" :key="option.value" class="adm-field"><span>{{ option.label }}</span><input v-model.number="editForm.game_rating_race_counts[option.value]" class="ui-input ui-mono" type="number" min="0" step="1" required /></label>
          <label class="adm-field"><span>{{ t('fields.ratingRaces') }}</span><input v-model.number="editForm.rating_race_count" class="ui-input ui-mono" type="number" min="0" step="1" required /></label>
        </div>
      </section>

      <template #actions>
        <button class="ui-btn" type="button" :disabled="editSaving" @click="closeEditDialog">{{ t('common.cancel') }}</button>
        <button class="ui-btn ui-btn--primary" type="submit" :disabled="editSaving"><Save :size="16" />{{ editSaving ? t('common.saving') : t('common.save') }}</button>
      </template>
    </AdminDialog>
    </Transition>
    </Teleport>
    <AvatarViewer
      v-if="editDialogUser"
      :open="editAvatarViewerOpen"
      :src="editDialogUser.avatar_url"
      :label="editDialogUser.nickname || editDialogUser.login"
      :fallback-color="editDialogUser.avatar_color"
      @close="editAvatarViewerOpen = false"
    />

    <!-- Last, and over the dialogs: a role's picture is cropped from inside one. -->
    <Teleport to="body">
      <div v-flow class="adm-croppers">
        <Transition name="ui-modal"><ImageCropper v-if="logoCropper" :source-url="logoCropper.sourceUrl" :title="t('adminUsers.logoCropTitle')" :hint="t('adminUsers.logoCropHint')" :target-width="780" :target-height="200" :saving="logoSaving[logoCropper.theme]" :error="logoCropper.error" @close="closeLogoCropper" @crop="uploadCroppedLogo" /></Transition>
        <Transition name="ui-modal"><ImageCropper v-if="browserIconCropper" :source-url="browserIconCropper.sourceUrl" :title="t('adminUsers.browserIconCropTitle')" :hint="t('adminUsers.browserIconCropHint')" :target-width="256" :target-height="256" output-type="image/png" :saving="browserIconSaving" :error="browserIconCropper.error" @close="closeBrowserIconCropper" @crop="uploadCroppedBrowserIcon" /></Transition>
        <Transition name="ui-modal"><ImageCropper v-if="defaultAvatarCropper" :source-url="defaultAvatarCropper.sourceUrl" :title="t('adminUsers.defaultAvatarCropTitle')" :hint="t('adminUsers.defaultAvatarCropHint')" :target-width="320" :target-height="320" :saving="defaultAvatarSaving" :error="defaultAvatarCropper.error" @close="closeDefaultAvatarCropper" @crop="uploadCroppedDefaultAvatar" /></Transition>
        <Transition name="ui-modal"><ImageCropper v-if="pilotRoleEditCropper" :source-url="pilotRoleEditCropper.sourceUrl" :title="t('adminUsers.roleImageCropTitle')" :hint="t('adminUsers.roleImageCropHint')" :target-width="256" :target-height="256" :saving="pilotRoleEditSaving" :error="pilotRoleEditCropper.error" @close="closePilotRoleEditCropper" @crop="uploadCroppedPilotRoleEdit" /></Transition>
        <Transition name="ui-modal"><ImageCropper v-if="pilotRoleCropper" :source-url="pilotRoleCropper.sourceUrl" :title="t('adminUsers.roleImageCropTitle')" :hint="t('adminUsers.roleImageCropHint')" :target-width="256" :target-height="256" :saving="pilotRoleSaving" :error="pilotRoleCropper.error" @close="closePilotRoleCropper" @crop="uploadCroppedPilotRole" /></Transition>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
/* Where sticky parts stop: under the site header, or at the window's top while
   the header is tucked away. The menu is 50px, the search row 64px. */
.adm-page {
  --admin-stick: calc(var(--header-h) + 10px);
  --adm-tools-top: calc(var(--admin-stick) + 50px);
  --adm-table-top: calc(var(--admin-stick) + 114px);
  --adm-card-top: calc(var(--admin-stick) + 62px);
}

:root:has(.hdr.is-hidden) .adm-page {
  --admin-stick: 8px;
}

/* The menu is a list there and scrolls away, so nothing waits under it. */
@media (max-width: 720px) {
  .adm-page {
    --adm-tools-top: auto;
    --adm-table-top: auto;
  }
}

.adm-users__tools:has(.adm-users__fold[aria-expanded='false']) {
  border-radius: var(--r-lg);
}

.adm-users__fold svg {
  transition: transform 200ms var(--ease-out);
}

.adm-users__fold[aria-expanded='false'] svg {
  transform: rotate(-90deg);
}

.adm-page__layout {
  display: grid;
  gap: 12px;
}

.adm-page__content {
  min-width: 0;
}

.admin-section {
  display: grid;
  gap: 24px;
  min-width: 0;
}

.adm-panel {
  min-width: 0;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-surface-solid);
}

.adm-feed {
  container: adm-feed / inline-size;
}

/* ---------- Pilots ---------- */
.adm-users {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 0;
  column-gap: 0;
  align-items: start;
  /* The card is as wide as ever while its column opens. */
  overflow-x: clip;
  transition:
    grid-template-columns var(--dur-2) var(--ease-ios),
    column-gap var(--dur-2) var(--ease-ios);
}

.adm-users.has-card {
  grid-template-columns: minmax(0, 1fr) 400px;
  column-gap: 16px;
}

.adm-users > .pilot-card {
  width: 400px;
}

@media (prefers-reduced-motion: reduce) {
  .adm-users {
    transition: none;
  }
}

.adm-users__list {
  container: adm-users / inline-size;
}

.adm-users__tools {
  display: grid;
  grid-template-columns: minmax(0, 1fr) repeat(3, minmax(108px, 172px)) auto;
  gap: 8px;
  padding: 12px 24px;
  border-radius: var(--r-lg) var(--r-lg) 0 0;
  background: var(--c-surface-solid);
}

@media (min-width: 641px) {
  .adm-users__tools {
    position: sticky;
    top: var(--adm-tools-top);
    z-index: 6;
    transition: top 260ms var(--ease-ios);
  }
}

@container adm-users (max-width: 640px) {
  .adm-users__tools {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
    padding: 16px;
  }

  .adm-users__tools > :first-child {
    grid-column: 1 / 3;
  }

  .adm-users__fold {
    grid-row: 1;
    grid-column: 3;
  }

  .adm-users__tools > :nth-child(4) {
    grid-column: 2 / -1;
  }

  .adm-users__tools > :nth-child(2) {
    grid-column: 1 / -1;
  }
}

.adm-users__pages {
  padding: 12px;
  border-top: 1px solid var(--c-line);
}

/* ---------- Pilot roles ---------- */
.adm-role-preview {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  object-fit: contain;
}

.adm-role-sample {
  display: grid;
  place-items: center;
  min-height: 72px;
  padding: 12px;
  border-radius: var(--r-sm);
  background: var(--c-sunken);
}

.adm-role-option {
  cursor: pointer;
}

/* ---------- Medals ---------- */
.adm-medals {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(124px, 1fr));
  gap: 8px;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.adm-medals legend {
  margin-bottom: 6px;
  padding: 0;
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
}

.adm-medal {
  position: relative;
  display: grid;
  grid-template-rows: var(--medal-art, auto) auto;
  align-content: start;
  justify-items: center;
  gap: 8px;
  padding: 12px 8px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
  line-height: 1.3;
  text-align: center;
  cursor: pointer;
  transition: border-color var(--dur-1), background-color var(--dur-1), color var(--dur-1);
}

.adm-medal > .medal {
  align-self: end;
}

.adm-medal:hover {
  border-color: var(--c-blue-line);
}

.adm-medal.is-picked {
  border-color: var(--bm-blue-bright);
  background: var(--c-blue-soft);
  color: var(--c-text);
}

.adm-medal:has(input:focus-visible) {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.adm-medal-pilot {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 8px;
}

.adm-medal-pilot__result {
  display: grid;
  grid-column: 1 / -1;
  gap: 8px;
}

.adm-medal-pilot__result:empty {
  display: none;
}

.adm-medal-matches {
  display: grid;
  max-height: 260px;
  margin: 0;
  padding: 4px;
  overflow: auto;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-sm);
  background: var(--c-elevated);
  list-style: none;
}

.adm-medal-matches button,
.adm-medal-picked {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 13px;
}

.adm-medal-matches button {
  width: 100%;
  min-height: 44px;
  padding: 4px 8px;
  border: 0;
  border-radius: var(--r-xs);
  background: transparent;
  color: var(--c-text);
  text-align: left;
  cursor: pointer;
}

.adm-medal-matches button:hover,
.adm-medal-matches button:focus-visible {
  background: var(--c-blue-soft);
}

.adm-medal-matches span,
.adm-medal-picked span {
  overflow: hidden;
  color: var(--c-text-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.adm-medal-picked {
  margin: 0;
}

/* ---------- Rows of fields ---------- */
.adm-license,
.adm-ban,
.adm-donation {
  display: grid;
  align-items: end;
  gap: 8px 12px;
  padding: 10px 0;
}

.adm-license:first-child,
.adm-donation:first-child {
  padding-top: 0;
}

.adm-license {
  grid-template-columns: 96px minmax(0, 320px) 56px 104px;
  align-items: center;
}

.adm-licenses {
  max-width: 620px;
}

.adm-license__range {
  color: var(--c-text-2);
  font-family: var(--font-mono);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.adm-license .license-badge {
  justify-self: start;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.adm-ban {
  grid-template-columns: minmax(0, 220px) minmax(0, 1fr) auto;
}

form.adm-ban {
  padding: 0;
}

.adm-donation {
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr) minmax(0, 1.6fr) auto;
}

.adm-import {
  position: relative;
  cursor: pointer;
}

.adm-import:focus-within {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

@container adm-feed (max-width: 640px) {
  .adm-license {
    grid-template-columns: 1fr auto;
  }

  .adm-license .license-badge {
    grid-row: 1;
    grid-column: 2;
    justify-self: end;
  }

  .adm-ban,
  .adm-donation {
    grid-template-columns: minmax(0, 1fr) auto;
    padding-block: 14px;
  }

  .adm-ban > :nth-child(2),
  .adm-ban > button,
  form.adm-ban > *,
  .adm-donation > .adm-field:not(:first-child) {
    grid-column: 1 / -1;
  }

  .adm-ban > .adm-row__end,
  .adm-donation > button {
    grid-row: 1;
    grid-column: 2;
  }

  .adm-medal-pilot {
    grid-template-columns: minmax(0, 1fr);
  }
}

/* ---------- LEGACY teams: outlined and tinted in the team colour when on ---------- */
.adm-legacy {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 270px), 1fr));
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.adm-legacy__team {
  display: grid;
  grid-template-columns: auto auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 48px;
  padding: 6px 12px 6px 8px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--c-text-2);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color var(--dur-1), background-color var(--dur-1), color var(--dur-1);
}

.adm-legacy__team:hover {
  border-color: color-mix(in srgb, var(--team) 55%, var(--c-line-strong));
}

.adm-legacy__team.is-legacy {
  border-color: color-mix(in srgb, var(--team) 65%, var(--c-line));
  background: color-mix(in srgb, var(--team) 12%, transparent);
  color: var(--c-text);
}

.adm-legacy__team:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.adm-legacy__team:disabled {
  cursor: progress;
  opacity: 0.7;
}

.adm-legacy__code {
  padding: 3px 7px;
  border-radius: 6px;
  background: var(--team);
  color: var(--team-ink);
  font-size: 12px;
  font-weight: 750;
  line-height: 1.2;
}

.adm-legacy__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.adm-legacy__state {
  color: color-mix(in srgb, var(--team) 30%, var(--c-text));
  font-size: 12px;
  font-weight: 700;
}

/* ---------- Pictures ---------- */
.adm-pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.adm-weather {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
  gap: 28px 32px;
}

.adm-branding {
  display: grid;
  grid-template-columns: 160px minmax(0, 1fr);
  gap: 20px;
}

@container adm-feed (max-width: 640px) {
  .adm-branding {
    grid-template-columns: minmax(0, 1fr);
  }
}

/* ---------- Dialog of the profile ---------- */
.adm-iracing {
  display: flex;
  align-items: center;
  gap: 6px;
}

.adm-iracing .ui-input {
  flex: 1;
  min-width: 0;
}

.adm-edit-avatar > button {
  flex: 0 0 auto;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  cursor: zoom-in;
}

.adm-edit-avatar :deep(.user-avatar) {
  width: 64px;
  height: 64px;
}

.adm-fields--numbers {
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 130px), 1fr));
}
</style>
