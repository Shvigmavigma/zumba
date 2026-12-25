<script setup>
// The accounts, one compact line each. A line opens the account's card, where
// everything else about it is; the list itself changes nothing.
import { Monitor } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import LicenseBadge from '../LicenseBadge.vue'
import PilotRoles from '../PilotRoles.vue'
import UserAvatar from '../UserAvatar.vue'
import AccountStatus from './AccountStatus.vue'
import { roleLabel } from '../../i18nLabels'
import { formatPilotNumber, formatRating, ratingForGame, teamShortName } from '../../pilotDisplay'

defineProps({
  users: { type: Array, required: true },
  selectedId: { type: Number, default: null },
  game: { type: String, default: 'ACC' },
  loading: { type: Boolean, default: false },
  /** Tooltip with the logins behind a device or IP match. */
  matchNote: { type: Function, required: true }
})
const emit = defineEmits(['open', 'matches'])
const { t } = useI18n()

function matchCount(user) {
  return Math.max(Number(user.same_device_account_count || 1), Number(user.same_ip_account_count || 1))
}

function fullName(user) {
  return [user.first_name, user.last_name].filter(Boolean).join(' ')
}

function openFromRow(event, user) {
  if (!event.target.closest('button, a')) emit('open', user)
}
</script>

<template>
  <div>
    <table class="pilot-table">
      <thead>
        <tr>
          <th>{{ t('fields.user') }}</th>
          <th class="pilot-table__titles">{{ t('adminUsers.rolesOfPilot') }}</th>
          <th class="pilot-table__access">{{ t('adminUsers.access') }}</th>
          <th class="pilot-table__rating">RER {{ game }}</th>
          <th class="pilot-table__status">{{ t('common.status') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="user in users" :key="user.id" :class="{ 'is-selected': user.id === selectedId }" @click="openFromRow($event, user)">
          <td>
            <div class="pilot-table__who">
              <UserAvatar mini :src="user.avatar_url" :color="user.avatar_color" :label="user.login" />
              <div>
                <button class="pilot-table__open" type="button" :aria-expanded="user.id === selectedId" @click="emit('open', user)">{{ user.login }}</button>
                <span class="pilot-table__meta">#{{ formatPilotNumber(user.pilot_number) }} · {{ teamShortName(user.team_name, user.team_abbreviation) }} · {{ fullName(user) }}</span>
              </div>
            </div>
          </td>
          <td class="pilot-table__titles"><PilotRoles :roles="user.pilot_roles" :limit="1" /></td>
          <td class="pilot-table__access"><span :class="{ 'is-staff': user.role !== 'pilot' }">{{ roleLabel(t, user.role) }}</span></td>
          <td class="pilot-table__rating"><span class="pilot-table__rer"><b>{{ formatRating(ratingForGame(user, game)) }}</b><LicenseBadge :user="user" :game="game" /></span></td>
          <td class="pilot-table__status">
            <div>
              <AccountStatus :user="user" />
              <button v-if="matchCount(user) > 1" class="ui-chip ui-chip--amber pilot-table__match" type="button" :title="matchNote(user)" :aria-label="`${t('adminUsers.showRelatedAccounts')}: ${user.login}`" @click="emit('matches', user)">
                <Monitor :size="13" aria-hidden="true" /><span class="pilot-table__match-text">{{ t('adminUsers.matchesShort', { count: matchCount(user) }) }}</span><span class="pilot-table__match-count">{{ matchCount(user) }}</span>
              </button>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="!users.length" class="pilot-table__empty" :class="{ 'is-loading': loading }" role="status">{{ loading ? t('common.loading') : t('adminUsers.empty') }}</p>
  </div>
</template>

<style scoped>
.pilot-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
  color: var(--c-text);
  font-size: 14px;
}

.pilot-table th {
  position: sticky;
  top: var(--adm-table-top, 0);
  z-index: 5;
  height: 36px;
  padding: 0 12px;
  border-bottom: 1px solid var(--c-line-strong);
  background: var(--c-surface-solid);
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
  text-align: left;
  transition: top 260ms var(--ease-ios);
}

.pilot-table td {
  height: 56px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--c-line);
  vertical-align: middle;
}

.pilot-table th:first-child,
.pilot-table td:first-child {
  padding-left: 24px;
}

.pilot-table th:last-child,
.pilot-table td:last-child {
  padding-right: 24px;
}

.pilot-table tbody tr {
  cursor: pointer;
}

.pilot-table tbody tr:last-child td {
  border-bottom: 0;
}

@media (hover: hover) and (pointer: fine) {
  .pilot-table tbody tr:hover {
    background: color-mix(in srgb, var(--c-text) 4%, transparent);
  }
}

.pilot-table tbody tr.is-selected {
  background: var(--c-blue-soft);
}

.pilot-table__titles {
  width: 22%;
}

.pilot-table__access {
  width: 128px;
}

.pilot-table__rating {
  width: 168px;
}

.pilot-table__status {
  width: 268px;
}

.pilot-table__who {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 12px;
}

.pilot-table__who > div:last-child {
  display: grid;
  justify-items: start;
  min-width: 0;
}

.pilot-table__open {
  overflow: hidden;
  max-width: 100%;
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--c-text);
  font: inherit;
  font-weight: 650;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: pointer;
}

.pilot-table__open:focus-visible,
.pilot-table__match:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.pilot-table__meta {
  overflow: hidden;
  max-width: 100%;
  color: var(--c-text-2);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pilot-table__access span {
  color: var(--c-text-2);
}

.pilot-table__access .is-staff {
  color: var(--c-accent-text);
  font-weight: 650;
}

.pilot-table__rer {
  display: flex;
  align-items: center;
  gap: 10px;
}

.pilot-table__rer b {
  min-width: 4ch;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.pilot-table__status > div {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
}

.pilot-table__match {
  cursor: pointer;
}

.pilot-table__match-count {
  display: none;
}

.pilot-table__empty.is-loading {
  /* The rows are on their way: what is below the list waits under the fold. */
  min-height: 80vh;
}

.pilot-table__empty {
  margin: 0;
  padding: 48px 24px;
  color: var(--c-text-2);
  text-align: center;
}

/* The card is open, or the window is narrow: what the card repeats goes first. */
@container adm-users (max-width: 1040px) {
  .pilot-table__titles {
    display: none;
  }
}

@container adm-users (max-width: 800px) {
  .pilot-table__access {
    display: none;
  }

  .pilot-table__status {
    width: 232px;
  }
}

@container adm-users (max-width: 640px) {
  .pilot-table thead,
  .pilot-table__rating {
    display: none;
  }

  .pilot-table__status {
    width: 158px;
  }

  .pilot-table__match-text {
    display: none;
  }

  .pilot-table__match-count {
    display: inline;
  }

  .pilot-table__status > div {
    justify-content: flex-end;
  }

  .pilot-table td {
    height: 60px;
    padding-inline: 8px;
  }

  .pilot-table td:first-child {
    padding-left: 16px;
  }

  .pilot-table td:last-child {
    padding-right: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .pilot-table th {
    transition: none;
  }
}
</style>
