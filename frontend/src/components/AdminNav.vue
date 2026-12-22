<script setup>
// The panel's sections, marked the way the site header marks its own: a pill
// glides to the open section, a softer one follows the pointer.
import { ref } from 'vue'
import { Flag, Palette, Settings2, UsersRound, UserRound } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ADMIN_SECTIONS } from '../adminSections'
import LayoutPill from '../ui/motion/LayoutPill.vue'

defineProps({ section: { type: String, required: true } })

const { t } = useI18n()
const router = useRouter()
const hovered = ref(null)
const pillSpring = { stiffness: 480, damping: 40 }
const icons = { users: UserRound, races: Flag, teams: UsersRound, design: Palette, system: Settings2 }

function openSection(event) {
  void router.push(`/admin/${event.target.value}`)
}
</script>

<template>
  <nav class="admin-nav" :aria-label="t('adminUsers.sectionsAria')">
    <ul class="admin-nav__list" @mouseleave="hovered = null">
      <li v-for="key in ADMIN_SECTIONS" :key="key">
        <RouterLink class="admin-nav__link" :class="{ 'is-active': key === section }" :to="`/admin/${key}`" :aria-current="key === section ? 'page' : undefined" @mouseenter="hovered = key">
          <LayoutPill v-if="key === section" class="admin-nav__pill" layout-id="admin-nav-active" v-bind="pillSpring" />
          <LayoutPill v-else-if="hovered === key" class="admin-nav__hover" layout-id="admin-nav-hover" v-bind="pillSpring" fade-in />
          <span class="admin-nav__label"><component :is="icons[key]" :size="17" aria-hidden="true" />{{ t(`adminUsers.sections.${key}`) }}</span>
        </RouterLink>
      </li>
    </ul>
    <select class="ui-select admin-nav__select" :value="section" :aria-label="t('adminUsers.sectionsAria')" @change="openSection">
      <option v-for="key in ADMIN_SECTIONS" :key="key" :value="key">{{ t(`adminUsers.sections.${key}`) }}</option>
    </select>
  </nav>
</template>

<style scoped>
/* A row that stays on screen. A column beside the content left a tall empty strip
   once the page was scrolled, and took width the users table needs. */
.admin-nav {
  position: sticky;
  top: var(--admin-stick);
  z-index: 20;
  min-width: 0;
  transition: top 260ms var(--ease-ios);
}

.admin-nav__list {
  display: flex;
  gap: 2px;
  margin: 0;
  padding: 4px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-pill);
  background: var(--c-surface-solid);
  list-style: none;
}

.admin-nav__link {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 40px;
  padding: 0 16px;
  border-radius: var(--r-pill);
  color: var(--c-text-2);
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  transition: color var(--dur-2) var(--ease-out);
}

.admin-nav__link:hover,
.admin-nav__link.is-active {
  color: var(--c-text);
}

.admin-nav__link:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.admin-nav__pill,
.admin-nav__hover {
  position: absolute;
  inset: 0;
  border-radius: inherit;
}

.admin-nav__pill {
  border: 1px solid var(--c-blue-line);
  background: var(--c-blue-soft);
  box-shadow: inset 0 1px 0 var(--c-highlight);
}

/* The header's short telemetry underline. */
.admin-nav__pill::after {
  position: absolute;
  bottom: 4px;
  left: 50%;
  width: 16px;
  height: 2px;
  border-radius: 2px;
  background: var(--bm-blue-bright);
  box-shadow: 0 0 10px var(--bm-blue-bright);
  content: '';
  transform: translateX(-50%);
}

.admin-nav__hover {
  background: color-mix(in srgb, var(--c-text) 6%, transparent);
}

.admin-nav__label {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.admin-nav__select {
  display: none;
  width: 100%;
}

@media (prefers-reduced-motion: reduce) {
  .admin-nav {
    transition: none;
  }
}

@media (max-width: 720px) {
  .admin-nav {
    position: static;
  }

  .admin-nav__list {
    display: none;
  }

  .admin-nav__select {
    display: block;
  }
}
</style>
