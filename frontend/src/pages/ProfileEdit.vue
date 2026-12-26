<script setup>
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft, AtSign, CheckCircle2, Clock3, ImageUp, LoaderCircle, Mail, MessageCircle, Save, Upload, UserRound } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { api } from '../api'
import AvatarViewer from '../components/AvatarViewer.vue'
import CardLookPicker from '../components/CardLookPicker.vue'
import CountryCombobox from '../components/CountryCombobox.vue'
import GameCheckboxGroup from '../components/GameCheckboxGroup.vue'
import IracingIdCard from '../components/IracingIdCard.vue'
import PilotLicenseCard from '../components/PilotLicenseCard.vue'
import UserAvatar from '../components/UserAvatar.vue'
import FormField from '../ui/FormField.vue'
import PageHeader from '../ui/PageHeader.vue'
import SwitchToggle from '../ui/SwitchToggle.vue'
import EmptyState from '../ui/EmptyState.vue'
import { pinned } from '../ui/motion/pin'
import { countryOptionsWithCurrent } from '../countries'
import { DEFAULT_LICENSE_TIERS, ratingForGame, ratingLicenseTier } from '../pilotDisplay'
import { cardLooks, validCardLook, withCardLook } from '../pilotTitle'
import { IRACING_GAME } from '../iracing'
import { changedProfileFields, editableProfile } from '../profileChanges'
import { setSession, state } from '../store'

const { t } = useI18n()
const route = useRoute()
const initial = editableProfile(state.user)
const form = ref({
  ...initial,
  country: initial.country || '',
  iracing_id: initial.iracing_id || '',
  show_pilot_roles: initial.show_pilot_roles !== false,
  games: initial.games?.length ? [...initial.games] : ['ACC']
})
const error = ref('')
const saved = ref(false)
const savedKind = ref('')
const savedForReview = ref(false)
const saving = ref(false)
const avatarFile = ref(null)
const avatarSaving = ref(false)
const avatarViewerOpen = ref(false)
const countries = computed(() => countryOptionsWithCurrent(state.locale, form.value.country))
const displayName = computed(() => state.user?.nickname || state.user?.login || t('nav.profile'))
const raceAssets = ref({ games: {} })
const favoriteCarOptions = computed(() => {
  const games = raceAssets.value.games || {}
  const sources = Object.values(games).flatMap((game) => (game?.classes || []).flatMap((item) => item.cars || []))
  const current = form.value.favorite_car ? [form.value.favorite_car] : []
  return [...new Set([...current, ...sources])].sort((a, b) => a.localeCompare(b))
})
// Only a look picked here is sent: the profile at hand may be older than a
// choice made on another device.
const pickedLook = ref(null)
const cardLook = computed({
  get: () => validCardLook(state.user, pickedLook.value || state.user?.card_look),
  set: (look) => { pickedLook.value = look }
})
// Titles come from the roles, so a pilot who hides those has no title to wear.
const preview = computed(() => ({
  ...withCardLook({ ...state.user, ...form.value }, cardLook.value),
  avatar_url: state.user.avatar_url,
  ...(form.value.show_pilot_roles ? {} : { pilot_roles: [] })
}))
const looks = computed(() => cardLooks(state.user))
const canChooseLook = computed(() => looks.value.length > 0)
// A title is printed on the licence of its own simulator, so that one is shown.
const previewGame = computed(() => {
  const look = looks.value.find((item) => item.look === cardLook.value) || looks.value[0]
  return (form.value.show_pilot_roles && look?.game) || form.value.games?.[0] || 'ACC'
})
const previewTier = computed(() => ratingLicenseTier(ratingForGame(state.user, previewGame.value), state.licenseTiers || DEFAULT_LICENSE_TIERS))

// The entry forms link here for the ID: the simulator is ticked, so its card is open.
const IRACING_ANCHOR = '#iracing'
// The router scrolls to the top once the previous page has faded out.
const ANCHOR_SCROLL_MS = 300
if (route.hash === IRACING_ANCHOR && !form.value.games.includes(IRACING_GAME)) form.value.games.push(IRACING_GAME)
const showIracing = computed(() => form.value.games.includes(IRACING_GAME))

onMounted(async () => {
  if (route.hash === IRACING_ANCHOR) window.setTimeout(() => document.querySelector(IRACING_ANCHOR)?.scrollIntoView(), ANCHOR_SCROLL_MS)
  try {
    raceAssets.value = await api('/race-assets')
  } catch {
    raceAssets.value = { games: {} }
  }
})

function setAvatarFile(event) {
  avatarFile.value = event.target.files?.[0] || null
}

async function submit() {
  error.value = ''
  saved.value = false
  savedKind.value = ''
  saving.value = true
  // Favourite car, role badges and the card's look apply at once; the rest goes to a moderator,
  // so only fields that really changed are sent for review.
  // An ID typed and then hidden with its simulator is not sent.
  const values = showIracing.value ? form.value : { ...form.value, iracing_id: editableProfile(state.user).iracing_id }
  const changes = changedProfileFields(values, state.user)
  try {
    const user = await api('/users/me', {
      method: 'PATCH',
      body: {
        ...changes,
        favorite_car: form.value.favorite_car || null,
        show_pilot_roles: form.value.show_pilot_roles !== false,
        ...(pickedLook.value ? { card_look: cardLook.value } : {})
      }
    })
    setSession(state.token, user)
    pickedLook.value = null
    saved.value = true
    savedKind.value = 'profile'
    // Taking back a request leaves nothing to review.
    savedForReview.value = Object.keys(changes).length > 0 && user.role !== 'admin' && Boolean(user.pending_profile_changes)
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function uploadAvatar() {
  if (!avatarFile.value) return
  error.value = ''
  saved.value = false
  savedKind.value = ''
  avatarSaving.value = true
  try {
    const payload = new FormData()
    payload.append('file', avatarFile.value)
    const user = await api('/users/me/avatar', {
      method: 'POST',
      body: payload
    })
    setSession(state.token, user)
    avatarFile.value = null
    saved.value = true
    savedKind.value = 'avatar'
  } catch (err) {
    error.value = err.message
  } finally {
    avatarSaving.value = false
  }
}
</script>

<template>
  <div v-flow class="ui-page ui-shell ui-shell--wide edit">
    <PageHeader :eyebrow="t('profileEdit.eyebrow')" :title="t('profile.editTitle')" :lead="t('profileEdit.lead')">
      <template #actions>
        <RouterLink class="ui-btn ui-btn--ghost ui-btn--sm" to="/profile"><ArrowLeft :size="16" />{{ t('profileEdit.back') }}</RouterLink>
      </template>
    </PageHeader>

    <template v-if="state.user">
      <div v-flow class="edit__notes">
        <p v-if="state.user.status === 'unapproved'" class="ui-alert ui-alert--info"><Clock3 :size="17" />{{ t('profile.waitingApproval') }}</p>
        <p v-if="state.user.pending_profile_changes" class="ui-alert ui-alert--info"><Clock3 :size="17" />{{ t('profile.pendingChanges') }}</p>
      </div>

      <div class="edit__layout">
        <div class="edit__main">
          <section v-reveal class="ui-card">
            <header class="ui-card__title"><h2>{{ t('profileEdit.sections.avatar') }}</h2></header>
            <div class="avatar">
              <button class="avatar__preview" type="button" :title="t('avatar.open')" @click="avatarViewerOpen = true">
                <UserAvatar class="avatar__img" :src="state.user.avatar_url" :color="form.avatar_color" :label="displayName" />
              </button>
              <div class="avatar__body">
                <p class="avatar__hint">{{ t('avatar.userHint') }}</p>
                <div class="avatar__row">
                  <label class="ui-btn ui-btn--outline ui-btn--sm avatar__pick">
                    <ImageUp :size="16" />{{ t('profileEdit.chooseFile') }}
                    <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="setAvatarFile" />
                  </label>
                  <span class="avatar__file">{{ avatarFile?.name || t('profileEdit.noFile') }}</span>
                  <button class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="avatarSaving || !avatarFile" @click="uploadAvatar">
                    <LoaderCircle v-if="avatarSaving" class="edit__spin" :size="16" />
                    <Upload v-else :size="16" />
                    {{ t('profileEdit.uploadAvatar') }}
                  </button>
                </div>
                <label class="avatar__color">
                  <input v-model="form.avatar_color" type="color" :aria-label="t('avatar.backgroundColor')" />
                  <span>
                    <b>{{ t('avatar.backgroundColor') }}</b>
                    <small>{{ t('profileEdit.colorHint') }}</small>
                  </span>
                  <code class="ui-mono">{{ form.avatar_color }}</code>
                </label>
              </div>
            </div>
          </section>

          <form v-flow id="profile-edit-form" class="edit__form" @submit.prevent="submit">
            <section v-if="canChooseLook" v-reveal class="ui-card">
              <header class="ui-card__title">
                <h2>{{ t('profileEdit.sections.look') }}</h2>
                <p class="edit__hint">{{ form.show_pilot_roles ? t('profileEdit.look.hint') : t('profileEdit.look.rolesHidden') }}</p>
              </header>
              <CardLookPicker v-model="cardLook" :pilot="{ ...state.user, avatar_color: form.avatar_color }" :disabled="!form.show_pilot_roles" />
            </section>

            <section v-reveal class="ui-card">
              <header class="ui-card__title"><h2>{{ t('profileEdit.sections.personal') }}</h2></header>
              <div class="ui-form-row">
                <FormField v-slot="{ id, describedBy }" :label="t('fields.email')" :hint="t('profileEdit.hints.email')" :icon="Mail" required>
                  <input :id="id" v-model="form.email" class="ui-input" type="email" required :aria-describedby="describedBy" />
                </FormField>
                <FormField v-slot="{ id, describedBy }" :label="t('fields.nickname')" :hint="t('profileEdit.hints.nickname')" :icon="AtSign" required :count="form.nickname?.length || 0" :max="80">
                  <input :id="id" v-model="form.nickname" class="ui-input" required maxlength="80" :aria-describedby="describedBy" />
                </FormField>
              </div>
              <div class="ui-form-row">
                <FormField v-slot="{ id, describedBy }" :label="t('fields.firstName')" :hint="t('profileEdit.hints.firstName')" :icon="UserRound" required>
                  <input :id="id" v-model="form.first_name" class="ui-input" required maxlength="50" :aria-describedby="describedBy" />
                </FormField>
                <FormField v-slot="{ id, describedBy }" :label="t('fields.lastName')" :hint="t('profileEdit.hints.lastName')" :icon="UserRound" required>
                  <input :id="id" v-model="form.last_name" class="ui-input" required maxlength="50" :aria-describedby="describedBy" />
                </FormField>
              </div>
              <div class="ui-form-row">
                <FormField v-slot="{ id, describedBy }" :label="t('fields.country')" :hint="t('profileEdit.hints.country')" :optional-label="t('profileEdit.optional')">
                  <CountryCombobox v-model="form.country" :options="countries" :trigger-id="id" :described-by="describedBy" />
                </FormField>
                <FormField v-slot="{ id, describedBy }" :label="t('fields.discord')" :hint="t('profileEdit.hints.discord')" :icon="MessageCircle" :optional-label="t('profileEdit.optional')">
                  <input :id="id" v-model="form.discord" class="ui-input" :aria-describedby="describedBy" />
                </FormField>
              </div>
            </section>

            <section v-reveal class="ui-card">
              <header class="ui-card__title"><h2>{{ t('profileEdit.sections.racing') }}</h2></header>
              <FormField v-slot="{ describedBy }" :label="t('fields.games')" :hint="t('profileEdit.hints.games')" required>
                <GameCheckboxGroup v-model="form.games" :aria-describedby="describedBy" />
              </FormField>
              <FormField v-slot="{ id, describedBy }" :label="t('profile.favoriteCar')" :hint="t('profileEdit.hints.favoriteCar')" :optional-label="t('profileEdit.optional')">
                <select :id="id" v-model="form.favorite_car" class="ui-select" :aria-describedby="describedBy">
                  <option value="">{{ t('common.none') }}</option>
                  <option v-for="car in favoriteCarOptions" :key="car" :value="car">{{ car }}</option>
                </select>
              </FormField>
            </section>

            <Transition name="ui-swap" v-bind="pinned"><IracingIdCard v-if="showIracing" v-model="form.iracing_id" :user="state.user" /></Transition>

            <section v-reveal class="ui-card">
              <header class="ui-card__title"><h2>{{ t('profileEdit.sections.privacy') }}</h2></header>
              <SwitchToggle v-model="form.show_pilot_roles" :label="t('profile.showRoles')" :hint="t('profile.showRolesHint')" />
            </section>
          </form>
        </div>

        <aside class="edit__side">
          <p class="ui-eyebrow">{{ t('profileEdit.preview') }}</p>
          <PilotLicenseCard :pilot="preview" :game="previewGame" :rating="ratingForGame(state.user, previewGame)" :tier="previewTier" />
          <div v-flow class="edit__save ui-glass">
            <Transition name="ui-swap" mode="out-in">
              <p v-if="error" key="error" class="ui-alert" role="alert">{{ error }}</p>
              <div v-else-if="saved" key="saved" class="ui-alert ui-alert--success" role="status">
                <CheckCircle2 :size="17" />
                <span>
                  {{ savedKind === 'avatar' ? t('profileEdit.savedAvatar') : t('profileEdit.savedProfile') }}
                  <template v-if="savedKind === 'profile' && savedForReview"> {{ t('profile.changesAfterModeration') }}</template>
                </span>
              </div>
            </Transition>
            <button v-spark class="ui-btn ui-btn--primary ui-btn--lg ui-btn--block" type="submit" form="profile-edit-form" :disabled="saving">
              <LoaderCircle v-if="saving" class="edit__spin" :size="18" />
              <Save v-else :size="18" />
              {{ saving ? t('profileEdit.saving') : t('profileEdit.save') }}
            </button>
          </div>
        </aside>
      </div>
    </template>

    <EmptyState v-else :title="t('nav.login')">
      <RouterLink class="ui-btn ui-btn--primary ui-btn--sm" to="/login">{{ t('nav.login') }}</RouterLink>
    </EmptyState>

    <AvatarViewer
      :open="avatarViewerOpen"
      :src="state.user?.avatar_url"
      :label="displayName"
      :fallback-color="form.avatar_color"
      @close="avatarViewerOpen = false"
    />
  </div>
</template>

<style scoped>
.edit__notes {
  display: grid;
  gap: 8px;
}

.edit__notes:empty {
  display: none;
}

.edit__layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(300px, 380px);
  gap: clamp(16px, 2vw, 24px);
  align-items: start;
}

.edit__main,
.edit__form {
  display: grid;
  gap: clamp(14px, 1.8vw, 20px);
}

.edit__side {
  position: sticky;
  top: calc(var(--header-h) + 20px);
  display: grid;
  gap: 12px;
}

.edit__save {
  display: grid;
  gap: 12px;
  padding: 14px;
  border-radius: var(--r-xl);
}

.edit__hint {
  margin: 0;
  color: var(--c-text-2);
  font-size: 13.5px;
}

.edit__spin {
  animation: edit-spin 900ms linear infinite;
}

@keyframes edit-spin {
  to {
    transform: rotate(360deg);
  }
}

.avatar {
  display: flex;
  align-items: flex-start;
  gap: 20px;
}

.avatar__preview {
  flex: 0 0 auto;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: none;
  cursor: zoom-in;
  transition: transform var(--dur-3) var(--ease-ios);
}

.avatar__preview:hover {
  transform: scale(1.04);
}

.avatar__img {
  width: 96px;
  height: 96px;
}

.avatar__body {
  display: grid;
  flex: 1 1 auto;
  gap: 14px;
  min-width: 0;
}

.avatar__hint {
  margin: 0;
  color: var(--c-text-2);
  font-size: 13.5px;
}

.avatar__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.avatar__pick input {
  display: none;
}

.avatar__file {
  flex: 1 1 120px;
  min-width: 0;
  overflow: hidden;
  color: var(--c-text-3);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.avatar__color {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
  background: var(--c-sunken);
  cursor: pointer;
}

.avatar__color input {
  flex: none;
  width: 40px;
  height: 40px;
  min-height: 0;
  padding: 0;
  overflow: hidden;
  border: 0;
  border-radius: 12px;
  background: none;
  cursor: pointer;
}

.avatar__color input::-webkit-color-swatch-wrapper {
  padding: 0;
}

.avatar__color input::-webkit-color-swatch {
  border: 0;
  border-radius: 12px;
}

.avatar__color input::-moz-color-swatch {
  border: 0;
  border-radius: 12px;
}

.avatar__color span {
  display: grid;
  flex: 1 1 auto;
  gap: 2px;
}

.avatar__color b {
  font-size: 13.5px;
  font-weight: 600;
}

.avatar__color small {
  color: var(--c-text-3);
  font-size: 12px;
}

.avatar__color code {
  flex: none;
  color: var(--c-text-2);
  font-size: 12px;
  text-transform: uppercase;
  white-space: nowrap;
}

@media (max-width: 980px) {
  .edit__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .edit__side {
    position: static;
  }
}

@media (max-width: 560px) {
  .avatar {
    flex-direction: column;
  }
}
</style>
