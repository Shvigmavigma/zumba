<script setup>
// The bell in the header: opens the notifications page and shows how many are unread.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Bell } from 'lucide-vue-next'
import { notificationState, refreshUnread, startNotificationPolling, stopNotificationPolling } from '../notifications'
import { state } from '../store'

const { t } = useI18n()
const count = computed(() => notificationState.unread)
const label = computed(() => (count.value ? t('notifications.bellUnread', { count: count.value }) : t('notifications.bell')))

onMounted(startNotificationPolling)
onBeforeUnmount(stopNotificationPolling)
watch(() => state.user?.id, refreshUnread)

// A badge that was already shown bumps when the count grows; restarted on the next frame.
const bumping = ref(false)
watch(count, (next, previous) => {
  if (!previous || next <= previous) return
  bumping.value = false
  requestAnimationFrame(() => { bumping.value = true })
})
</script>

<template>
  <RouterLink class="bell ui-btn ui-btn--ghost ui-btn--icon" to="/notifications" :aria-label="label" :title="label">
    <Bell :size="18" />
    <Transition name="bell-badge">
      <span v-if="count" class="bell__badge ui-num" :class="{ 'is-bumping': bumping }" aria-hidden="true" @animationend="bumping = false">{{ count > 99 ? '99+' : count }}</span>
    </Transition>
  </RouterLink>
</template>

<style scoped>
.bell {
  position: relative;
  /* .ui-btn clips its contents for the primary sheen; the badge must sit over the edge. */
  overflow: visible;
}

.bell__badge {
  position: absolute;
  top: 2px;
  right: 2px;
  display: grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  border-radius: var(--r-pill);
  background: var(--bm-red);
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  pointer-events: none;
}

.bell-badge-enter-active {
  transition: transform var(--dur-3) var(--ease-spring), opacity var(--dur-2) var(--ease-out);
}

/* Exits are faster than entries and never ease-in: the badge gets out of the way at once. */
.bell-badge-leave-active {
  transition: transform var(--dur-1) var(--ease-out), opacity var(--dur-1) var(--ease-out);
}

.bell__badge.is-bumping {
  animation: bell-bump var(--dur-3) var(--ease-spring);
}

@keyframes bell-bump {
  40% {
    transform: scale(1.25);
  }
}

.bell-badge-enter-from,
.bell-badge-leave-to {
  opacity: 0;
  transform: scale(0.4);
}

@media (prefers-reduced-motion: reduce) {
  .bell-badge-enter-active,
  .bell-badge-leave-active {
    transition: none;
  }

  .bell__badge.is-bumping {
    animation: none;
  }
}
</style>
