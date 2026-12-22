<script setup>
// An account's status. An active one stays quiet, so the others stand out.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { statusLabel } from '../../i18nLabels'
import { formatDateTime } from '../../timezone'

const props = defineProps({
  user: { type: Object, required: true }
})
const { t } = useI18n()
// No blue for the unapproved: the winter palettes turn it into the ban's red.
const TONES = { banned: 'red', timeout: 'amber', rejected: 'red' }
const tone = computed(() => TONES[props.user.status] || '')
const until = computed(() => {
  const end = { timeout: props.user.timeout_end, banned: props.user.ban_end }[props.user.status]
  return end ? t('adminUsers.timeoutUntilShort', { date: formatDateTime(end, { dateStyle: 'short', timeStyle: 'short' }) }) : ''
})
</script>

<template>
  <span v-if="user.status === 'active'" class="account-status"><i aria-hidden="true"></i>{{ statusLabel(t, user.status) }}</span>
  <span v-else class="ui-chip" :class="tone && `ui-chip--${tone}`" :title="until || undefined">{{ statusLabel(t, user.status) }}</span>
</template>

<style scoped>
.account-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--c-text-2);
  font-size: 13px;
}

.account-status i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--bm-green);
}

.ui-chip {
  white-space: nowrap;
}
</style>
