<script setup>
// The pilot's notifications: crew invitations (accept or decline right here),
// answers to their invitations and moderation results. Opening the page does
// not mark anything read; reading one, or "mark all read", does. Selection
// mode picks notifications to delete, like photos in a gallery.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Bell, BellOff, Check, CheckCheck, ExternalLink, ListChecks, Trash2, X } from 'lucide-vue-next'
import { api } from '../api'
import EmptyState from '../ui/EmptyState.vue'
import PageHeader from '../ui/PageHeader.vue'
import SegmentedControl from '../ui/SegmentedControl.vue'
import { crewApi } from '../crews'
import { notificationLink, notificationState, refreshUnread } from '../notifications'
import { formatInTimeZone } from '../timezone'
import { askConfirm } from '../ui/confirm'

const PAGE_SIZE = 30
const { t } = useI18n()
const items = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(false)
const error = ref('')
const busyId = ref(null)
const filter = ref('all')
// Invitations answered on this page: their buttons give way to the answer.
const answered = ref({})
const selecting = ref(false)
const selected = ref(new Set())
const deleting = ref(false)

const filterOptions = computed(() => [
  { value: 'all', label: t('notifications.filterAll') },
  { value: 'unread', label: t('notifications.filterUnread') }
])

async function load(append = false) {
  error.value = ''
  if (append) loadingMore.value = true
  else loading.value = true
  try {
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(append ? items.value.length : 0) })
    if (filter.value === 'unread') params.set('unread_only', 'true')
    const page = await api(`/notifications?${params.toString()}`)
    items.value = append ? [...items.value, ...page] : page
    hasMore.value = page.length === PAGE_SIZE
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function setFilter(value) {
  filter.value = value
  selected.value = new Set()
  load()
}

function title(item) {
  return t(`notifications.kinds.${item.kind}.title`, item.params || {})
}

function text(item) {
  const params = item.params || {}
  if (item.kind === 'crew_invitation_declined' && params.joined_other) return t('notifications.kinds.crew_invitation_declined.joinedOther', params)
  return t(`notifications.kinds.${item.kind}.text`, params)
}

function when(item) {
  return formatInTimeZone(item.created_at, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
}

async function markRead(item) {
  if (item.read_at) return
  try {
    const updated = await api(`/notifications/${item.id}/read`, { method: 'POST' })
    // The read route does not recompute whether an invitation is still open: keep the listed flag.
    items.value = items.value.map((entry) => (entry.id === item.id ? { ...updated, actionable: entry.actionable } : entry))
    notificationState.unread = Math.max(0, notificationState.unread - 1)
  } catch (err) {
    error.value = err.message
  }
}

async function markAllRead() {
  try {
    const result = await api('/notifications/read-all', { method: 'POST' })
    notificationState.unread = Number(result?.unread) || 0
    const now = new Date().toISOString()
    items.value = items.value.map((entry) => ({ ...entry, read_at: entry.read_at || now }))
  } catch (err) {
    error.value = err.message
  }
}

/** Accepting one invitation closes the pilot's other invitations of that event. */
async function refreshActionable() {
  try {
    const params = new URLSearchParams({ limit: String(Math.min(Math.max(items.value.length, 1), 100)), offset: '0' })
    if (filter.value === 'unread') params.set('unread_only', 'true')
    const page = await api(`/notifications?${params.toString()}`)
    const flags = new Map(page.map((entry) => [entry.id, entry.actionable]))
    items.value = items.value.map((entry) => (flags.has(entry.id) ? { ...entry, actionable: flags.get(entry.id) } : entry))
  } catch {
    // The buttons stay; the backend still refuses an invitation that is no longer open.
  }
}

async function answer(item, accept) {
  busyId.value = item.id
  error.value = ''
  try {
    if (accept) await crewApi.accept(item.params.member_id)
    else await crewApi.decline(item.params.member_id)
    answered.value = { ...answered.value, [item.id]: accept ? 'accepted' : 'declined' }
    await markRead(item)
    await refreshActionable()
  } catch (err) {
    error.value = err.message
  } finally {
    busyId.value = null
  }
}

const allSelected = computed(() => items.value.length > 0 && items.value.every((item) => selected.value.has(item.id)))

function setSelecting(value) {
  selecting.value = value
  selected.value = new Set()
}

function toggle(item) {
  const next = new Set(selected.value)
  if (!next.delete(item.id)) next.add(item.id)
  selected.value = next
}

function toggleAll() {
  selected.value = new Set(allSelected.value ? [] : items.value.map((item) => item.id))
}

/** Deletes the given notifications, or every one of the pilot's without ids. */
async function remove(ids = null) {
  if (!await askConfirm(ids ? t('notifications.confirmSelected', { count: ids.length }) : t('notifications.confirmAll'))) return
  deleting.value = true
  error.value = ''
  try {
    const result = ids
      ? await api('/notifications/delete', { method: 'POST', body: JSON.stringify({ ids }) })
      : await api('/notifications', { method: 'DELETE' })
    notificationState.unread = Number(result?.unread) || 0
    items.value = ids ? items.value.filter((item) => !ids.includes(item.id)) : []
    if (!ids) hasMore.value = false
    setSelecting(false)
    if (!items.value.length && hasMore.value) await load()
  } catch (err) {
    error.value = err.message
  } finally {
    deleting.value = false
  }
}

const unreadCount = computed(() => notificationState.unread)

onMounted(async () => {
  await load()
  refreshUnread()
})
</script>

<template>
  <div class="ui-page ui-shell notes">
    <PageHeader :eyebrow="t('notifications.eyebrow')" :title="t('notifications.title')" :lead="t('notifications.lead')">
      <template #actions>
        <button class="ui-btn ui-btn--outline" type="button" :disabled="!unreadCount" @click="markAllRead"><CheckCheck :size="16" />{{ t('notifications.markAll') }}</button>
        <button class="ui-btn ui-btn--danger" type="button" :disabled="loading || deleting || !items.length" @click="remove()"><Trash2 :size="16" />{{ t('notifications.deleteAll') }}</button>
      </template>
    </PageHeader>

    <div class="notes__bar" :class="{ 'is-selecting': selecting }">
      <SegmentedControl v-if="!selecting" :model-value="filter" :options="filterOptions" :aria-label="t('notifications.filterAria')" @update:model-value="setFilter" />
      <button v-if="!selecting" class="ui-btn ui-btn--outline" type="button" :disabled="loading || !items.length" @click="setSelecting(true)"><ListChecks :size="16" />{{ t('notifications.select') }}</button>
      <template v-else>
        <strong class="notes__count" aria-live="polite">{{ t('notifications.selected', { count: selected.size }) }}</strong>
        <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" :disabled="deleting" @click="toggleAll">{{ allSelected ? t('notifications.selectNone') : t('notifications.selectAll') }}</button>
        <button class="ui-btn ui-btn--danger ui-btn--sm" type="button" :disabled="deleting || !selected.size" @click="remove([...selected])"><Trash2 :size="15" />{{ t('notifications.deleteSelected') }}</button>
        <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="deleting" @click="setSelecting(false)">{{ t('notifications.cancelSelect') }}</button>
      </template>
    </div>

    <Transition name="ui-fade"><p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p></Transition>

    <EmptyState v-if="loading" loading :title="t('ui.common.loading')" />
    <Transition v-else name="notes-empty"><EmptyState v-if="!items.length" :icon="BellOff" :title="filter === 'unread' ? t('notifications.emptyUnread') : t('notifications.empty')" :text="t('notifications.emptyText')" /></Transition>

    <TransitionGroup v-if="!loading" tag="ul" name="ui-list" class="notes__list">
      <li v-for="item in items" :key="item.id" class="note" :class="{ 'is-unread': !item.read_at, 'is-selected': selected.has(item.id) }">
        <!-- In selection mode the checkbox's label covers the whole card. -->
        <label v-if="selecting" class="note__pick"><input type="checkbox" :checked="selected.has(item.id)" :disabled="deleting" :aria-label="t('notifications.selectItem', { title: title(item) })" @change="toggle(item)" /></label>
        <span v-else class="note__icon" aria-hidden="true"><Bell :size="18" /></span>
        <div class="note__main">
          <div class="note__head">
            <strong>{{ title(item) }}</strong>
            <span class="ui-faint note__time">{{ when(item) }}</span>
          </div>
          <p class="note__text">{{ text(item) }}</p>
          <p v-if="item.kind === 'crew_rejected' && item.params.reason" class="note__reason">{{ t('notifications.reason') }}: {{ item.params.reason }}</p>

          <div v-if="!selecting" class="note__actions">
            <Transition v-if="item.kind === 'crew_invitation' && item.params.member_id" name="ui-pop" mode="out-in">
              <span v-if="answered[item.id]" class="ui-chip note__answered" :class="answered[item.id] === 'accepted' ? 'ui-chip--green' : ''">{{ t(`notifications.answered.${answered[item.id]}`) }}</span>
              <span v-else-if="item.actionable" class="note__choice">
                <button class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="busyId === item.id" @click="answer(item, true)"><Check :size="15" />{{ t('crews.invite.accept') }}</button>
                <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="busyId === item.id" @click="answer(item, false)"><X :size="15" />{{ t('crews.invite.decline') }}</button>
              </span>
            </Transition>
            <RouterLink v-if="notificationLink(item)" class="ui-btn ui-btn--ghost ui-btn--sm" :to="notificationLink(item)" @click="markRead(item)"><ExternalLink :size="15" />{{ t('notifications.open') }}</RouterLink>
            <button v-if="!item.read_at" class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="markRead(item)"><Check :size="15" />{{ t('notifications.markRead') }}</button>
          </div>
        </div>
      </li>
    </TransitionGroup>

    <div v-if="hasMore && !loading" class="notes__more">
      <button class="ui-btn ui-btn--outline" type="button" :disabled="loadingMore" @click="load(true)">{{ t('notifications.more') }}</button>
    </div>
  </div>
</template>

<style scoped>
.notes {
  display: grid;
  gap: 16px;
  max-width: 820px;
}

.notes__bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 46px;
}

/* The selection's buttons stay in reach on a long list. */
.notes__bar.is-selecting {
  position: sticky;
  top: calc(var(--header-h, 72px) + 8px);
  z-index: 5;
  padding: 6px 8px 6px 16px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-elevated);
}

.notes__count {
  margin-right: auto;
}

.notes__list {
  position: relative;
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.note {
  position: relative;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-surface);
}

.note,
.note__icon {
  transition:
    background-color var(--dur-2) var(--ease-out),
    border-color var(--dur-2) var(--ease-out),
    color var(--dur-2) var(--ease-out);
}

.notes__list > .ui-list-leave-active {
  inset-inline: 0;
}

.notes__list:empty {
  display: none;
}

.notes-empty-enter-active {
  transition: opacity var(--dur-2) var(--ease-out) 200ms;
}

.notes-empty-enter-from {
  opacity: 0;
}

.note__choice {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.note__answered {
  align-self: center;
}

@media (prefers-reduced-motion: reduce) {
  .note,
  .note__icon {
    transition: none;
  }
}

.note.is-unread {
  border-color: var(--c-blue-line);
  background: var(--c-blue-soft);
}

.note.is-selected {
  border-color: var(--bm-blue);
}

.note__pick {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  cursor: pointer;
}

.note__pick input {
  height: 18px;
  min-height: 0;
  box-shadow: none;
}

.note__pick::after {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  content: '';
}

.note__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--c-sunken);
  color: var(--c-text-3);
}

.note.is-unread .note__icon {
  color: var(--c-accent-text);
}

.note__main {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.note__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 12px;
}

.note__time {
  font-size: 12px;
}

.note__text,
.note__reason {
  margin: 0;
  color: var(--c-text-2);
  font-size: 14px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.note__reason {
  padding: 8px 12px;
  border-left: 2px solid var(--bm-red);
  border-radius: var(--r-xs);
  background: var(--c-sunken);
  color: var(--c-text);
}

.note__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}

.notes__more {
  display: flex;
  justify-content: center;
}
</style>
