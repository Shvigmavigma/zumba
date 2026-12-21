<script setup>
// Staff moderation in one place: pilot profiles and crews as tabs, each with
// the number of requests waiting. The tabs are child routes, so each one works
// as a link.
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '../ui/PageHeader.vue'
import SegmentedControl from '../ui/SegmentedControl.vue'
import { moderationCounts, refreshModerationCounts } from '../moderationCounts'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const tab = computed(() => route.path.startsWith('/moderation/crews') ? 'crews' : 'users')

function label(key, count) {
  return count ? `${t(key)} · ${count}` : t(key)
}

const tabs = computed(() => [
  { value: 'users', label: label('moderation.tabs.pilots', moderationCounts.users) },
  { value: 'crews', label: label('moderation.tabs.crews', moderationCounts.crews) }
])

function open(value) {
  if (value !== tab.value) router.replace(`/moderation/${value}`)
}

onMounted(refreshModerationCounts)
</script>

<template>
  <div class="ui-page ui-shell moderation-hub">
    <PageHeader :title="t('nav.moderation')" />
    <SegmentedControl :model-value="tab" :options="tabs" :aria-label="t('moderation.tabs.aria')" @update:model-value="open" />
    <RouterView v-slot="{ Component }">
      <Transition name="hub-tab" mode="out-in">
        <component :is="Component" embedded />
      </Transition>
    </RouterView>
  </div>
</template>

<style scoped>
.moderation-hub {
  align-content: start;
}

/* The pilot page is an older section with its own outer margin: the grid gap spaces it here. */
.moderation-hub > :deep(section.section) {
  margin: 0;
}

/* Tabs are switched often: a short crossfade, no slide. */
.hub-tab-enter-active {
  transition: opacity 200ms var(--ease-out);
}

.hub-tab-leave-active {
  transition: opacity 100ms var(--ease-out);
}

.hub-tab-enter-from,
.hub-tab-leave-to {
  opacity: 0;
}
</style>
