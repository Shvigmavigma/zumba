<script setup>
// Crew championship: the crews' table. Each pilot also scores the crew's
// points for every stage they drove in; that table is the standings board
// below it.
import { useI18n } from 'vue-i18n'
import { Users } from 'lucide-vue-next'
import { formatPilotNumber } from '../../pilotDisplay'

defineProps({
  standings: { type: Array, default: () => [] }
})
const { t } = useI18n()
</script>

<template>
  <section class="crew-table ui-card" aria-labelledby="crew-table-title">
    <header class="ui-card__head">
      <div class="ui-card__title">
        <p class="ui-eyebrow ui-eyebrow--accent">{{ t('crews.standings.eyebrow') }}</p>
        <h2 id="crew-table-title"><Users :size="18" />{{ t('crews.standings.title') }}</h2>
      </div>
    </header>
    <div class="crew-table__scroll">
      <table class="crew-table__table">
        <thead>
          <tr>
            <th class="is-num">#</th>
            <th>{{ t('crews.standings.crew') }}</th>
            <th class="is-num">{{ t('crews.standings.starts') }}</th>
            <th class="is-num">{{ t('crews.standings.wins') }}</th>
            <th class="is-num">{{ t('crews.standings.podiums') }}</th>
            <th class="is-num">{{ t('crews.standings.points') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in standings" :key="item.crew_id">
            <td class="is-num ui-num">{{ index + 1 }}</td>
            <td>
              <strong>{{ item.name }}</strong>
              <span class="ui-faint crew-table__meta ui-num">#{{ formatPilotNumber(item.race_number) }}<template v-if="item.car_model"> · {{ item.car_model }}</template></span>
            </td>
            <td class="is-num ui-num">{{ item.starts }}</td>
            <td class="is-num ui-num">{{ item.wins }}</td>
            <td class="is-num ui-num">{{ item.wins + item.second_places + item.third_places }}</td>
            <td class="is-num ui-num crew-table__points">{{ item.points }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.crew-table h2 {
  display: flex;
  align-items: center;
  gap: 8px;
}

.crew-table__scroll {
  overflow-x: auto;
}

.crew-table__table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.crew-table__table th {
  padding: 8px 12px;
  border-bottom: 1px solid var(--c-line);
  color: var(--c-text-3);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-align: left;
  text-transform: uppercase;
}

.crew-table__table td {
  padding: 12px;
  border-bottom: 1px solid var(--c-line);
  vertical-align: middle;
}

.crew-table__table td strong {
  display: block;
}

.crew-table__table .is-num {
  text-align: right;
  white-space: nowrap;
}

.crew-table__meta {
  font-size: 12px;
}

.crew-table__points {
  color: var(--c-accent-text);
  font-weight: 700;
}
</style>
