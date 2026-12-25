<script setup>
// Stands where an iRacing entry or invitation would be answered when the
// pilot's iRacing ID is not confirmed yet, and leads to it in the profile.
import { useI18n } from 'vue-i18n'
import { ArrowRight, Clock3, IdCard } from 'lucide-vue-next'

defineProps({
  /** 'required' or 'pending' (iracingEntryBlock). */
  reason: { type: String, required: true },
  invitation: { type: Boolean, default: false }
})
const { t } = useI18n()
</script>

<template>
  <div class="gate" role="status">
    <Clock3 v-if="reason === 'pending'" class="gate__icon" :size="28" aria-hidden="true" />
    <IdCard v-else class="gate__icon" :size="28" aria-hidden="true" />
    <div>
      <strong>{{ reason === 'pending' ? t('iracing.gate.pendingTitle') : t(invitation ? 'iracing.gate.inviteRequiredTitle' : 'iracing.gate.requiredTitle') }}</strong>
      <p>{{ reason === 'pending' ? t(invitation ? 'iracing.gate.invitePendingText' : 'iracing.gate.pendingText') : t(invitation ? 'iracing.gate.inviteRequiredText' : 'iracing.gate.requiredText') }}</p>
    </div>
    <RouterLink v-if="reason === 'pending'" class="ui-btn ui-btn--outline" to="/profile/edit#iracing">{{ t('iracing.gate.openProfile') }}</RouterLink>
    <RouterLink v-else class="ui-btn ui-btn--primary" to="/profile/edit#iracing">{{ t('iracing.gate.fill') }}<ArrowRight :size="17" /></RouterLink>
  </div>
</template>

<style scoped>
.gate {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 18px;
  padding: 18px;
  border: 1px solid var(--c-blue-line);
  border-radius: var(--r-lg);
  background: var(--c-blue-soft);
}

.gate__icon {
  color: var(--c-accent-text);
}

.gate > div {
  display: grid;
  gap: 4px;
}

.gate strong {
  font-size: 16px;
}

.gate p {
  margin: 0;
  color: var(--c-text-2);
  font-size: 14px;
}

@media (max-width: 640px) {
  .gate {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .gate .ui-btn {
    grid-column: 1 / -1;
  }
}
</style>
