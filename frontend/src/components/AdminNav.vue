<script setup>
import { Flag, Palette, Settings2, UsersRound, UserRound } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ADMIN_SECTIONS } from '../adminSections'

defineProps({ section: { type: String, required: true } })

const { t } = useI18n()
const router = useRouter()
const icons = { users: UserRound, races: Flag, teams: UsersRound, design: Palette, system: Settings2 }

function openSection(event) {
  void router.push(`/admin/${event.target.value}`)
}
</script>

<template>
  <nav class="admin-nav" :aria-label="t('adminUsers.sectionsAria')">
    <ul class="admin-nav__list">
      <li v-for="key in ADMIN_SECTIONS" :key="key">
        <RouterLink class="admin-nav__link" :class="{ 'is-active': key === section }" :to="`/admin/${key}`" :aria-current="key === section ? 'page' : undefined">
          <component :is="icons[key]" :size="18" aria-hidden="true" />
          <span>{{ t(`adminUsers.sections.${key}`) }}</span>
        </RouterLink>
      </li>
    </ul>
    <select class="admin-nav__select" :value="section" :aria-label="t('adminUsers.sectionsAria')" @change="openSection">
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
  transition: top 260ms cubic-bezier(0.32, 0.72, 0, 1);
}

.admin-nav__list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 0;
  padding: 4px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel);
  list-style: none;
}

.admin-nav__link {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 40px;
  padding: 8px 12px;
  border-radius: 8px;
  color: var(--muted);
  font-weight: 600;
  text-decoration: none;
  transition: background-color 150ms ease, color 150ms ease, transform 160ms cubic-bezier(0.23, 1, 0.32, 1);
}

@media (hover: hover) and (pointer: fine) {
  .admin-nav__link:hover {
    background: var(--panel-muted);
    color: var(--text);
  }
}

.admin-nav__link:active {
  transform: scale(0.97);
}

.admin-nav__link:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.admin-nav__link.is-active {
  background: var(--panel-muted);
  color: var(--primary-strong);
  box-shadow: inset 0 0 0 1px var(--border);
}

.admin-nav__select {
  display: none;
  width: 100%;
}

@media (prefers-reduced-motion: reduce) {
  .admin-nav__link:active {
    transform: none;
  }

  .admin-nav {
    transition: none;
  }
}

@media (max-width: 640px) {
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
