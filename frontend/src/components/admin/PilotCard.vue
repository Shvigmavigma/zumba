<script setup>
// The chosen account: who it is, what can be done with it, then everything
// known about it. Beside the list on a wide window, over the page on a narrow
// one (the page decides and passes `overlay`).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowLeft, Ban, CircleCheck, Edit3, Monitor, Shield, Timer, TimerOff, Trash2, Undo2, X } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import PilotRoles from '../PilotRoles.vue'
import UserAvatar from '../UserAvatar.vue'
import AccountStatus from './AccountStatus.vue'
import { pinned } from '../../ui/motion/pin'
import { roleLabel } from '../../i18nLabels'
import { formatPilotNumber } from '../../pilotDisplay'

const props = defineProps({
  user: { type: Object, required: true },
  /** [{ key, title, rows: [{ label, value, searchBy?, searchValue? }] }] */
  groups: { type: Array, required: true },
  roles: { type: Array, required: true },
  busy: { type: Boolean, default: false },
  overlay: { type: Boolean, default: false },
  canEdit: { type: Boolean, default: false },
  /** The administrator's own account cannot be deleted. */
  isSelf: { type: Boolean, default: false },
  canReturn: { type: Boolean, default: false },
  restriction: { type: String, default: '' },
  matchNote: { type: String, default: '' }
})
const emit = defineEmits(['close', 'return', 'role', 'titles', 'edit', 'timeout', 'end-timeout', 'ban', 'unban', 'remove', 'matches', 'search'])
const { t } = useI18n()

const root = ref(null)
const system = computed(() => props.user.is_system_admin)
/** Administrators cannot be banned or timed out before their role is taken away. */
const untouchable = computed(() => system.value || props.user.role === 'admin' || props.busy)
const waiting = computed(() => ['unapproved', 'rejected'].includes(props.user.status))

function text(value) {
  if (Array.isArray(value)) return value.length ? value.join(', ') : ''
  return value === null || value === undefined ? '' : String(value)
}

function onKeydown(event) {
  if (event.key !== 'Escape' || event.defaultPrevented) return
  if (document.querySelector('.adm-dialog, .banner-crop-lightbox')) return
  if (root.value?.contains(event.target) || event.target === document.body) emit('close')
}

let opener = null
onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  opener = document.activeElement
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (root.value?.contains(document.activeElement) && opener?.isConnected) opener.focus({ preventScroll: true })
})
// Over the page the card takes the focus; beside the list it leaves it there,
// so the next pilot is one Tab away.
watch(() => props.overlay, async (overlay) => {
  if (!overlay) return
  await nextTick()
  root.value?.focus({ preventScroll: true })
}, { immediate: true })
watch(() => props.user.id, () => { if (root.value) root.value.scrollTop = 0 })
</script>

<template>
  <div class="pilot-card" :class="{ 'is-overlay': overlay }" @mousedown.self="emit('close')">
    <section v-flow ref="root" class="pilot-card__panel" :role="overlay ? 'dialog' : 'region'" :aria-modal="overlay || undefined" :aria-label="t('adminUsers.userDetailsTitle')" tabindex="-1">
      <Transition name="ui-swap" v-bind="pinned">
      <div :key="user.id" v-flow class="pilot-card__body">
      <header class="pilot-card__head">
        <UserAvatar :src="user.avatar_url" :color="user.avatar_color" :label="user.nickname || user.login" />
        <div v-flow class="pilot-card__name">
          <h2>{{ user.nickname || user.login }}</h2>
          <p class="adm-note"><template v-if="user.nickname && user.nickname !== user.login">@{{ user.login }} · </template>#{{ formatPilotNumber(user.pilot_number) }} · {{ user.first_name }} {{ user.last_name }}</p>
          <AccountStatus :user="user" />
        </div>
        <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :title="t('common.close')" :aria-label="t('common.close')" @click="emit('close')"><X :size="18" /></button>
      </header>

      <p v-if="restriction" class="adm-note">{{ restriction }}</p>

      <div v-flow class="adm-actions">
        <button v-if="canEdit" class="ui-btn ui-btn--primary ui-btn--sm" type="button" @click="emit('edit')"><Edit3 :size="15" />{{ t('common.edit') }}</button>
        <button v-if="user.status === 'timeout'" class="ui-btn ui-btn--sm" type="button" :disabled="system || busy" @click="emit('end-timeout')"><TimerOff :size="15" />{{ t('adminUsers.endTimeout') }}</button>
        <button v-else class="ui-btn ui-btn--sm" type="button" :disabled="untouchable" @click="emit('timeout')"><Timer :size="15" />{{ t('adminUsers.issueTimeout') }}</button>
        <button v-if="waiting" class="ui-btn ui-btn--sm" type="button" :disabled="system || busy" @click="emit('unban')"><CircleCheck :size="15" />{{ t('adminUsers.activate') }}</button>
        <button v-if="user.status === 'banned'" class="ui-btn ui-btn--sm" type="button" :disabled="system || busy" @click="emit('unban')"><Undo2 :size="15" />{{ t('common.unban') }}</button>
        <button v-else class="ui-btn ui-btn--danger ui-btn--sm" type="button" :disabled="untouchable" @click="emit('ban')"><Ban :size="15" />{{ t('common.ban') }}</button>
        <button v-if="canReturn" class="ui-btn ui-btn--sm" type="button" @click="emit('return')"><ArrowLeft :size="15" />{{ t('adminUsers.backToPilotProfile') }}</button>
      </div>

      <div v-flow class="adm-settings pilot-card__settings">
        <label class="adm-setting">
          <span>{{ t('adminUsers.access') }}</span>
          <select class="ui-select" :value="user.role" :disabled="system || busy" @change="emit('role', $event.target.value)">
            <option v-for="role in roles" :key="role" :value="role">{{ roleLabel(t, role) }}</option>
          </select>
        </label>
        <div class="adm-setting">
          <span v-flow class="pilot-card__titles">
            {{ t('adminUsers.rolesOfPilot') }}
            <PilotRoles :roles="user.pilot_roles" :limit="50" />
          </span>
          <button class="ui-btn ui-btn--sm" type="button" :disabled="system" :aria-label="t('adminUsers.editPilotRoles')" @click="emit('titles')">{{ t('adminUsers.change') }}</button>
        </div>
        <div v-if="user.device_id || user.ip_id" class="adm-setting">
          <span class="pilot-card__titles">
            {{ t('adminUsers.relatedAccountsTitle') }}
            <span class="pilot-card__match" :class="{ 'is-warn': matchNote }">{{ matchNote || t('adminUsers.relatedLookupEmpty') }}</span>
          </span>
          <button class="ui-btn ui-btn--sm" type="button" :aria-label="t('adminUsers.showRelatedAccounts')" @click="emit('matches')"><Monitor :size="15" />{{ t('adminUsers.show') }}</button>
        </div>
      </div>

      <section v-for="group in groups" :key="group.key" class="pilot-card__group">
        <h3>{{ group.title }}</h3>
        <dl>
          <div v-for="row in group.rows" :key="row.label">
            <dt>{{ row.label }}</dt>
            <dd>
              <button v-if="row.searchBy && text(row.searchValue).trim()" type="button" :title="t('adminUsers.searchForValue')" @click="emit('search', row)">{{ text(row.value) || t('common.none') }}</button>
              <template v-else>{{ text(row.value) || t('common.none') }}</template>
            </dd>
          </div>
        </dl>
      </section>

      <footer class="pilot-card__foot">
        <p class="adm-note"><Shield :size="14" aria-hidden="true" />{{ t('adminUsers.passwordHashHidden') }}</p>
        <button class="ui-btn ui-btn--danger ui-btn--sm" type="button" :disabled="system || isSelf || busy" @click="emit('remove')"><Trash2 :size="15" />{{ t('adminUsers.deleteAccount') }}</button>
      </footer>
      </div>
      </Transition>
    </section>
  </div>
</template>

<style scoped>
.pilot-card__body {
  display: grid;
  align-content: start;
  gap: 20px;
  min-width: 0;
}

.pilot-card__panel {
  position: relative;
  min-width: 0;
  padding: 20px;
  overflow-y: auto;
  overscroll-behavior: contain;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-lg);
  background: var(--c-elevated);
  outline: none;
}

.pilot-card:not(.is-overlay) {
  position: sticky;
  top: var(--adm-card-top, 0);
  min-width: 0;
  transition: top 260ms var(--ease-ios);
}

/* Beside the list it slides in with the room the list makes (AdminUserList). */
.pilot-card:not(.is-overlay) .pilot-card__panel {
  animation: pilot-card-fade 200ms var(--ease-out);
  max-height: calc(100dvh - var(--adm-card-top, 0px) - 16px);
  scrollbar-width: thin;
  /* Firefox draws the scrollbar over the rounded corners. */
  clip-path: inset(0 round var(--r-lg));
}

.pilot-card.is-overlay {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  justify-items: end;
  background: var(--c-overlay);
  animation: pilot-card-fade 160ms var(--ease-out);
}

.pilot-card.is-overlay .pilot-card__panel {
  width: min(440px, 100%);
  height: 100dvh;
  padding-bottom: calc(20px + env(safe-area-inset-bottom, 0px));
  border-width: 0 0 0 1px;
  border-radius: 0;
  box-shadow: var(--shadow-2);
  animation: pilot-card-in 220ms var(--ease-out);
}

@keyframes pilot-card-fade {
  from {
    opacity: 0;
  }
}

@keyframes pilot-card-in {
  from {
    transform: translateX(32px);
  }
}

.pilot-card__head {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: start;
  gap: 14px;
}

.pilot-card__head :deep(.user-avatar) {
  width: 56px;
  height: 56px;
}

.pilot-card__name {
  display: grid;
  justify-items: start;
  gap: 4px;
  min-width: 0;
}

.pilot-card__name h2 {
  max-width: 100%;
  overflow-wrap: anywhere;
}

.pilot-card__settings {
  padding-block: 12px;
  border-block: 1px solid var(--c-line);
}

.pilot-card__settings .ui-select {
  flex: 0 0 160px;
  width: 160px;
}

.pilot-card__settings .ui-btn {
  flex: 0 0 auto;
}

.pilot-card__titles {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.pilot-card__match {
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 400;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.pilot-card__match.is-warn {
  color: color-mix(in srgb, var(--bm-amber) 62%, var(--c-text));
  font-weight: 550;
}

.pilot-card__group {
  display: grid;
  gap: 8px;
}

.pilot-card__group dl {
  display: grid;
  gap: 6px;
  margin: 0;
}

.pilot-card__group dl > div {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: 12px;
  font-size: 13px;
  line-height: 1.45;
}

.pilot-card__group dt {
  color: var(--c-text-2);
}

.pilot-card__group dd {
  min-width: 0;
  margin: 0;
  color: var(--c-text);
  overflow-wrap: anywhere;
}

.pilot-card__group dd button {
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: underline;
  text-decoration-color: var(--c-line-strong);
  text-underline-offset: 3px;
  overflow-wrap: anywhere;
  cursor: pointer;
}

.pilot-card__group dd button:hover {
  color: var(--c-accent-text);
  text-decoration-color: currentColor;
}

.pilot-card__group dd button:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.pilot-card__foot {
  display: grid;
  justify-items: start;
  gap: 14px;
  padding-top: 16px;
  border-top: 1px solid var(--c-line);
}

.pilot-card__foot svg {
  margin-right: 6px;
  vertical-align: -2px;
}

@media (prefers-reduced-motion: reduce) {
  .pilot-card,
  .pilot-card.is-overlay,
  .pilot-card .pilot-card__panel,
  .pilot-card.is-overlay .pilot-card__panel {
    animation: none;
    transition: none;
  }
}
</style>
