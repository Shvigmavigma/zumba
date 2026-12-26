<script setup>
import { computed, defineAsyncComponent, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { Moon, Sun } from 'lucide-vue-next'
import { api } from './api'
import { useTimingPolling } from './liveTiming'
import { brandingSettings, ensureBrandingSettings } from './brandingSettings'
import { setSession, state } from './store'
import { isStandaloneCompetition } from './router'
import AmbientBackground from './ui/fx/AmbientBackground.vue'
import ConfirmDialog from './ui/ConfirmDialog.vue'
import InkFilters from './ui/fx/InkFilters.vue'
import { pinnedView } from './ui/motion/pin'
import AppHeader from './shell/AppHeader.vue'
import AppFooter from './shell/AppFooter.vue'
import MobileTabBar from './shell/MobileTabBar.vue'
import { syncPreferences, toggleTheme } from './shell/preferences'
import { themePilot } from './shell/themePilot'
import { loadSeason, season } from './winter/season'

// Overlays nobody sees on first paint load as chunks of their own, right after
// the app starts: the ⌘K palette (its shortcut works once it has loaded) and
// the notice shown only to accounts awaiting moderation.
const CommandPalette = defineAsyncComponent(() => import('./shell/CommandPalette.vue'))
const AccountModerationNotice = defineAsyncComponent(() => import('./components/AccountModerationNotice.vue'))
// The winter dress is a separate chunk, fetched only while winter mode is on.
const WinterLayer = defineAsyncComponent(() => import('./winter/WinterLayer.vue'))
// The light-theme pilot (WebGL, his own math library and art) is only seen
// when someone switches to the light theme: it is a chunk of its own, loaded
// the first time the scene is asked for and prefetched once the page is idle.
const loadThemePilot = () => import('./shell/ThemePilot.vue')
const ThemePilot = defineAsyncComponent(loadThemePilot)
const themePilotWanted = ref(themePilot.open)
watch(() => themePilot.open, (open) => { if (open) themePilotWanted.value = true })

const { t, locale } = useI18n()
const route = useRoute()
useTimingPolling(route)

const isStandalone = computed(() => isStandaloneCompetition(route))
// Mirrors what AccountModerationNotice shows site-wide, so its padded wrapper
// is not left empty for everyone else.
const hasModerationNotice = computed(() => state.user?.status === 'unapproved'
  || (state.user?.status === 'rejected' && state.user?.last_rejection?.request_type === 'registration'))
const themeTitle = computed(() => (state.theme === 'dark' ? t('common.darkTheme') : t('common.lightTheme')))

syncPreferences(locale)

async function refreshSession() {
  if (!state.token) return
  try {
    const user = await api('/auth/me')
    setSession(state.token, user)
  } catch {
    // Keep the cached session on transient startup failures.
  }
}

function prepareDevice() {
  // Set the anonymous marker for every visitor and associate it with the
  // current account when an access token is available.
  api('/auth/device').catch(() => {})
}

onMounted(() => {
  const idle = window.requestIdleCallback || ((callback) => window.setTimeout(callback, 3000))
  idle(() => { loadThemePilot().catch(() => {}) }, { timeout: 8000 })
  ensureBrandingSettings().catch(() => {})
  loadSeason()
  refreshSession().finally(prepareDevice)
})
</script>

<template>
  <AmbientBackground />
  <WinterLayer v-if="season.winter && !isStandalone" />
  <InkFilters />

  <div v-if="isStandalone" class="standalone">
    <div class="standalone__bar ui-glass">
      <RouterLink class="standalone__brand" to="/" :aria-label="t('ui.nav.home')">
        <img class="standalone__logo standalone__logo--light" :src="brandingSettings.light_logo_url" alt="BMRL" />
        <img class="standalone__logo standalone__logo--dark" :src="brandingSettings.dark_logo_url" alt="BMRL" />
      </RouterLink>
      <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :aria-label="themeTitle" :title="themeTitle" @click="toggleTheme">
        <Sun v-if="state.theme === 'dark'" :size="18" />
        <Moon v-else :size="18" />
      </button>
    </div>
    <main class="standalone__main">
      <RouterView v-slot="{ Component, route: viewRoute }">
        <Transition name="route" v-bind="pinnedView">
          <div :key="viewRoute.path">
            <component :is="Component" />
          </div>
        </Transition>
      </RouterView>
    </main>
  </div>

  <div v-else class="app">
    <AppHeader />
    <main class="app__main">
      <div v-if="hasModerationNotice" class="app__notice ui-shell ui-shell--wide">
        <AccountModerationNotice scope="global" />
      </div>
      <RouterView v-slot="{ Component, route: viewRoute }">
        <Transition name="route" v-bind="pinnedView">
          <!-- Redesigned pages own their layout; legacy screens keep the classic .page container.
               A page with tabs as child routes names one key, so a tab switch is not a page change. -->
          <div :key="viewRoute.meta.viewKey || viewRoute.path" class="app__view" :class="{ page: !viewRoute.meta.design }">
            <component :is="Component" />
          </div>
        </Transition>
      </RouterView>
    </main>
    <AppFooter />
    <MobileTabBar />
    <CommandPalette />
  </div>
  <ThemePilot v-if="themePilotWanted" />
  <ConfirmDialog />
</template>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
}

.app__main {
  flex: 1 0 auto;
  min-width: 0;
  /* The footer starts below the first screen: a page still loading is short, and
     the footer used to show under it and jump away when the data came. */
  min-height: 100vh;
  min-height: 100svh;
}

.app__notice {
  padding-top: 16px;
}

.standalone {
  min-height: 100dvh;
  padding: 12px var(--gutter) 40px;
}

.standalone__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: min(var(--shell-wide), 100%);
  margin: 0 auto 20px;
  padding: 8px 8px 8px 18px;
  border-radius: 22px;
}

.standalone__brand {
  display: flex;
  align-items: center;
  height: 40px;
}

.standalone__logo {
  height: 28px;
  width: auto;
}

.standalone__logo--dark,
:root[data-theme='dark'] .standalone__logo--light {
  display: none;
}

:root[data-theme='dark'] .standalone__logo--dark {
  display: block;
}

.standalone__main {
  width: min(var(--shell-wide), 100%);
  margin: 0 auto;
}
</style>
