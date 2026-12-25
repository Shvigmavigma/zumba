<script setup>
import { formatInTimeZone } from '../timezone'
import { computed, ref, watch, onMounted, onBeforeUnmount, useId } from 'vue'
import { motion } from 'motion-v'
import { reducedMotion } from '../ui/motion/env'
import { useI18n } from 'vue-i18n'
import { Clock3, Cloud, CloudRain, CloudSun, CloudLightning, MapPin, Sun } from 'lucide-vue-next'
import { API_BASE } from '../api'
import { servers, timing, selectTimingServer } from '../liveTiming'
import { formatDuration } from './race/raceTime'
import { mapIsPortrait, mapPoint } from './race/liveMapGeometry'
import { readGameTime } from './race/liveGameTime'
import { MINI, createMiniTracker } from './race/liveMiniSectors'
import SegmentedControl from '../ui/SegmentedControl.vue'
import ScrambleNumber from '../ui/fx/ScrambleNumber.vue'

const { locale } = useI18n()
const words = (ru, en) => locale.value === 'en' ? en : ru
const serverList = computed(() => Object.values(servers))
const serverGlowId = `live-server-glow-${useId()}`
const serverSpring = { type: 'spring', stiffness: 420, damping: 36, mass: 0.9 }
const sessionTypes = computed(() => ({
  0: words('Бронирование', 'Booking'), 1: words('Практика', 'Practice'),
  2: words('Квалификация', 'Qualifying'), 3: words('Гонка', 'Race'),
  4: words('Хотлап', 'Hotlap')
}))
function serverTrack(track) {
  if (!track) return '—'
  const name = track.startsWith('csp/') ? track.split('/../').at(-1) : track
  return name.replace(/^(ks|rt|fn)_/, '').replace(/[_-]+/g, ' ')
}
const session = computed(() => timing.session)
const online = computed(() => (session.value?.drivers || []).filter(d => d.online).sort((a, b) => a.position - b.position))
// The best laps of the session, everyone who set one, connected or not.
const ranked = computed(() => (session.value?.drivers || []).filter(d => d.best > 0).sort((a, b) => a.best - b.best))
const record = computed(() => ranked.value[0])
const trackName = computed(() => (session.value?.track || '').replace(/^(rt|ks)_/, '').replaceAll('_', ' '))
const sessionName = computed(() => {
  const name = session.value?.name || ''
  return locale.value === 'en' ? name : ({Practice:'Практика', Qualifying:'Квалификация', Race:'Гонка'}[name] || name)
})
// Two views: the session (who is on track now, their lap as it happens) and
// the best laps set so far.
const mode = ref('session')
const now = ref(Date.now())
let clock
const sessionClock = computed(() => {
  const s = session.value
  if (!s || !Number.isFinite(s.elapsedMs) || s.elapsedMs < 0) return { label: words('Осталось времени','Time remaining'), value: '—' }
  const elapsed = s.elapsedMs + timing.snapshotAgeMs + (timing.stale ? 0 : Math.max(0, now.value - timing.receivedAt))
  const waiting = Math.max(0, Number(s.waitSeconds) || 0) * 1000
  if (elapsed < waiting) return { label: words('До начала сессии','Session starts in'), value: clockLabel(waiting - elapsed) }
  if (!(s.durationMinutes > 0)) {
    return s.laps > 0
      ? { label: words('Кругов','Laps'), value: String(s.laps) }
      : { label: words('Осталось времени','Time remaining'), value: '—' }
  }
  return { label: words('Осталось времени','Time remaining'), value: clockLabel(Math.max(0, s.durationMinutes * 60000 + waiting - elapsed)) }
})
function clockLabel(ms) {
  const seconds = Math.ceil(ms / 1000)
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor(seconds % 3600 / 60)
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
const sessionSectors = computed(() => [0, 1, 2].map(index => {
  const times = (session.value?.drivers || []).map(driver => driver.personalSectors?.[index]).filter(time => time > 0)
  return times.length ? Math.min(...times) : null
}))
function sectorClass(driver, value, index) {
  if (!(value > 0)) return ''
  if (mode.value === 'session') {
    const flags = driver.currentSectorFlags?.[index]
    if (flags?.cuts) return ''
    if (flags?.session) return 'record'
    if (flags?.personal) return 'personal-sector'
    return ''
  }
  if (value === sessionSectors.value[index]) return 'record'
  if (value === driver.personalSectors?.[index]) return 'personal-sector'
  return ''
}
const sectorOptions = computed(() => [
  { value: 'session', label: words('Сессия','Session') },
  { value: 'best', label: words('Лучший круг','Best lap') }
])
const sectorTime = value => value > 0 ? (value / 1000).toFixed(3) : '—'
const gap = driver => driver === record.value || !record.value ? '—' : '+' + ((driver.best - record.value.best) / 1000).toFixed(3)

// Mini sectors of the lap each car is on (see race/liveMiniSectors.js). The
// tracker is plain JS; `miniTick` tells the table when to read it again.
// Only the live stream (positions twice a second) is precise enough to time
// them; the leaderboard snapshot is too sparse and is not used for it.
let tracker = createMiniTracker()
const miniTick = ref(0)
const perSector = computed(() => session.value?.minis?.perSector || 0)
let lastElapsed = null
function resetMinis() {
  tracker = createMiniTracker()
  miniTick.value += 1
}
watch(session, value => {
  if (!value) return
  // A new session on the same track: the clock went back, the bests are gone.
  if (Number.isFinite(value.elapsedMs) && lastElapsed !== null && value.elapsedMs < lastElapsed - 5000) resetMinis()
  lastElapsed = Number.isFinite(value.elapsedMs) ? value.elapsedMs : lastElapsed
  tracker.configure(value.minis, value.drivers)
  miniTick.value += 1
})
const laps = computed(() => {
  void miniTick.value
  return Object.fromEntries(online.value.map(driver => [driver.slot, tracker.lap(driver.slot)]))
})
function miniClass(driver, sector, step) {
  const lap = laps.value[driver.slot]
  if (!lap) return ''
  const index = sector * perSector.value + step
  const mini = lap.minis[index]
  if (mini) return 'is-' + mini.state
  const ghost = lap.ghost[index]
  return [index === lap.active ? 'is-active' : '', ghost ? 'is-ghost is-' + ghost.state : ''].filter(Boolean).join(' ')
}
function deltaOf(driver) {
  const delta = laps.value[driver.slot]?.delta
  if (delta === null || delta === undefined || driver.pit) return null
  // Hundredths are as fine as positions twice a second can time honestly.
  const hundredths = Math.round(delta / 10)
  return { text: (hundredths > 0 ? '+' : hundredths < 0 ? '−' : '±') + (Math.abs(hundredths) / 100).toFixed(2), gain: hundredths < 0, loss: hundredths > 0 }
}
const miniLegend = computed(() => [
  { state: MINI.SESSION, label: words('Лучший в сессии', 'Session best') },
  { state: MINI.PERSONAL, label: words('Личный лучший', 'Personal best') },
  { state: MINI.SLOWER, label: words('Медленнее личного', 'Slower than personal') }
])
const map = ref(null)
const loadingMap = ref(false)
const trackInfo = ref(null)
const weather = computed(() => {
  const code = String(session.value?.weather || '').toLowerCase().split('_type=')[0]
  if (/thunder|storm/.test(code)) return { label: words('Гроза', 'Thunderstorm'), icon: CloudLightning }
  if (/rain|drizzle|shower/.test(code)) return { label: words('Дождь', 'Rain'), icon: CloudRain }
  if (/overcast|broken|heavy.cloud|dark.cloud/.test(code)) return { label: words('Пасмурно', 'Overcast'), icon: Cloud }
  if (/few.cloud|scattered|partly|light.cloud|mid.cloud/.test(code)) return { label: words('Переменная облачность', 'Partly cloudy'), icon: CloudSun }
  if (/clear|sunny/.test(code)) return { label: words('Ясно', 'Clear'), icon: Sun }
  if (/cloud/.test(code)) return { label: words('Пасмурно', 'Cloudy'), icon: Cloud }
  return null
})
const location = computed(() => {
  if (session.value?.track === 'monza' && session.value?.layout === 'monza_wec_2026') {
    return words('Италия · Ломбардия · Монца', 'Italy · Lombardy · Monza')
  }
  const info = trackInfo.value
  if (!info) return ''
  const country = info.country === 'USA' ? words('США', 'USA') : info.country
  const region = info.region || (session.value?.track === 'cota_2022' ? words('Техас', 'Texas') : '')
  const city = info.city === 'Austin' ? words('Остин', 'Austin') : info.city
  return [country, region, city].filter(Boolean).join(' · ')
})
const flipMap = computed(() => session.value?.track === 'monza' && session.value?.layout === 'monza_wec_2026')
const gameTime = computed(() => {
  return readGameTime(session.value?.weather)
})
const positions = ref({})
let socket
let reconnectTimer
let socketTrack
let socketLayout
let closed = false
let reconnectDelay = 1000
function connectPositions() {
  if (closed || document.hidden) return
  const url = new URL(API_BASE + '/live-timing/ac/positions', window.location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('server_id', timing.serverId)
  const connection = new WebSocket(url)
  socket = connection
  connection.onopen = () => { reconnectDelay = 1000 }
  connection.onmessage = event => {
    if (socket !== connection) return
    const message = JSON.parse(event.data)
    if ('track' in message) {
      if (socketTrack !== message.track || socketLayout !== message.layout) positions.value = {}
      socketTrack = message.track
      socketLayout = message.layout
    } else if (socketTrack === session.value?.track && socketLayout === session.value?.layout) {
      positions.value[message.slot] = { x: message.x, z: message.z }
      if (Number.isFinite(message.s) && Number.isFinite(message.t)) {
        const driver = online.value.find(item => item.slot === message.slot)
        if (tracker.update(message.slot, message.s, message.t, { pit: Boolean(driver?.pit) })) miniTick.value += 1
      }
    }
  }
  connection.onclose = () => {
    if (socket !== connection) return
    socket = null
    if (!closed && !document.hidden) {
      reconnectTimer = setTimeout(connectPositions, reconnectDelay)
      reconnectDelay = Math.min(reconnectDelay * 2, 10000)
    }
  }
  connection.onerror = () => connection.close()
}
function onVisibilityChange() {
  if (document.hidden) {
    clearTimeout(reconnectTimer)
    socket?.close()
  } else if (!socket) {
    connectPositions()
  }
}
watch(() => timing.serverId, () => {
  clearTimeout(reconnectTimer)
  const previous = socket
  socket = null
  previous?.close()
  positions.value = {}
  socketTrack = undefined
  socketLayout = undefined
  reconnectDelay = 1000
  lastElapsed = null
  resetMinis()
  connectPositions()
})
onMounted(() => {
  clock = window.setInterval(() => { now.value = Date.now() }, 1000)
  connectPositions()
  document.addEventListener('visibilitychange', onVisibilityChange)
})
onBeforeUnmount(() => {
  clearInterval(clock)
  closed = true
  clearTimeout(reconnectTimer)
  socket?.close()
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
const mapQuery = computed(() => session.value ? new URLSearchParams({track: session.value.track, layout: session.value.layout, server_id: timing.serverId}).toString() : '')
watch(mapQuery, async (query, _, cleanup) => {
  trackInfo.value = null
  if (!query) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  try {
    const response = await fetch(API_BASE + '/live-timing/ac/track-info?' + query, { signal: controller.signal })
    if (response.ok) trackInfo.value = await response.json()
  } catch {
    // The map and timing continue to work while track metadata is unavailable.
  }
}, { immediate: true })
watch(mapQuery, async (query, _, cleanup) => {
  map.value = null
  if (!query) return
  const controller = new AbortController()
  let timer
  cleanup(() => { controller.abort(); clearTimeout(timer) })
  async function load() {
    loadingMap.value = true
    try {
      const response = await fetch(API_BASE + '/live-timing/ac/map?' + query, { signal: controller.signal })
      if (!response.ok) throw new Error('Map unavailable')
      const data = await response.json()
      if (!controller.signal.aborted) map.value = data
    } catch {
      if (!controller.signal.aborted) timer = setTimeout(load, 60000)
    } finally {
      if (!controller.signal.aborted) loadingMap.value = false
    }
  }
  await load()
}, { immediate: true })
const dots = computed(() => {
  if (!map.value || !timing.active) return []
  const g = map.value.geometry
  return online.value.map(d => {
    const live = positions.value[d.slot]
    const pos = live && socketTrack === session.value?.track && socketLayout === session.value?.layout ? live : d
    return { driver: d, ...mapPoint(pos, g, flipMap.value) }
  }).filter(p => Number.isFinite(p.left) && Number.isFinite(p.top))
})
const time = ms => ms > 0 ? formatDuration(ms) : '—'

// The track settles into its card once its picture has loaded (see .outline).
const mapShown = ref(false)
watch(map, () => { mapShown.value = false })
</script>
<template>
  <section class="live ui-shell ui-shell--wide">
    <header class="line"><h1 v-split>Live Timing</h1></header>
    <div class="servers">
      <div v-for="(server, index) in serverList" :key="server.id" v-reveal="{ delay: index * 120, y: 24 }" class="server-reveal">
        <button type="button" class="server-card" data-snow :class="{ 'server-card--selected': timing.serverId === server.id }"
                :aria-label="words('Открыть Live Timing BMRL #', 'Open Live Timing BMRL #') + server.id"
                :aria-pressed="timing.serverId === server.id" @click="selectTimingServer(server.id)">
          <motion.span v-if="timing.serverId === server.id && !reducedMotion" class="server-glow" :layoutId="serverGlowId" :transition="serverSpring" />
          <span v-else-if="timing.serverId === server.id" class="server-glow" />
          <span class="server-heading"><span class="server-title">BMRL #{{ server.id }}</span><span class="server-status"><i v-if="server.active" class="ui-dot ui-dot--live live-dot" />{{ !server.loaded ? words('Подключение…', 'Connecting…') : server.active ? words('На связи', 'Online') : words('Недоступен', 'Offline') }}</span></span>
          <span class="server-details">
            <span><span class="server-label">{{ words('Трасса', 'Track') }}</span><span class="server-value server-track">{{ serverTrack(server.track) }}</span></span>
            <span><span class="server-label">{{ words('Сессия', 'Session') }}</span><span class="server-value">{{ server.active ? (sessionTypes[server.sessionType] || '—') : '—' }}</span></span>
            <span><span class="server-label">{{ words('Пилоты', 'Drivers') }}</span><span class="server-value">{{ server.active ? server.clients + ' / ' + server.capacity : '—' }}</span></span>
          </span>
        </button>
      </div>
    </div>
    <Transition name="timing-swap" mode="out-in">
      <p v-if="!session" :key="timing.serverId + '-state'" class="timing-unavailable" role="status">{{ timing.loaded ? words('Подробный Live Timing временно недоступен', 'Detailed live timing is temporarily unavailable') : words('Загрузка Live Timing…', 'Loading live timing…') }}</p>
      <div v-else :key="timing.serverId" class="timing-content">
      <p v-if="!timing.active || timing.stale" role="status">{{ words('Показаны последние полученные данные.','Showing the last received snapshot.') }}</p>
      <div class="cards">
        <section v-reveal="{ y: 24 }" class="summary" data-snow>
          <div>
            <div v-reveal="{ delay: 100, y: 8, blur: 0 }" class="ey">Assetto Corsa <span>{{ sessionName }}</span></div>
            <h2 v-reveal="{ delay: 160, y: 14, blur: 4 }" class="track">{{ trackName }}</h2><div v-reveal="{ delay: 200, y: 8 }" class="layout">{{ session.layout }}</div>
          </div>
          <div v-reveal="{ delay: 240, y: 12, blur: 4 }" class="metrics">
            <div class="best-lap">{{ words('Лучший круг сессии','Session best') }}<strong class="record">{{ time(record?.best) }}</strong>{{ record?.name }}</div>
            <div class="session-clock">{{ sessionClock.label }}<strong>{{ sessionClock.value }}</strong></div>
          </div>
        </section>
        <section v-reveal="{ delay: 240, y: 24 }" class="mapcard" data-snow>
          <Transition name="label-left" appear>
            <div v-if="location" class="map-location"><MapPin :size="16" aria-hidden="true" /><span>{{ location }}</span></div>
          </Transition>
          <Transition name="label-right" appear>
            <div v-if="weather" class="map-weather"><component :is="weather.icon" :size="19" aria-hidden="true" /><span>{{ weather.label }}</span></div>
          </Transition>
          <div v-if="map" class="outline" :class="{ 'outline--rotated': mapIsPortrait(map.geometry), 'outline--flipped': flipMap, 'outline--in': mapShown }"
               :style="{ aspectRatio: mapIsPortrait(map.geometry) ? map.geometry.HEIGHT + ' / ' + map.geometry.WIDTH : map.geometry.WIDTH + ' / ' + map.geometry.HEIGHT, '--map-ratio': map.geometry.WIDTH / map.geometry.HEIGHT, '--display-ratio': mapIsPortrait(map.geometry) ? map.geometry.HEIGHT / map.geometry.WIDTH : map.geometry.WIDTH / map.geometry.HEIGHT }">
            <img :src="map.image" :alt="trackName" @load="mapShown = true">
            <span v-for="p in dots" :key="p.driver.slot" class="dot" :class="{ pit: p.driver.pit }" :style="{left:p.left+'%', top:p.top+'%'}" :title="p.driver.name">{{ p.driver.position }}</span>
          </div>
          <small v-else>{{ loadingMap ? words('Загрузка карты…','Loading map…') : words('Карта недоступна','Map unavailable') }}</small>
          <div class="map-temperatures">
            <div>{{ words('Воздух','Air') }}<strong><ScrambleNumber :value="session.air ?? '—'" :delay="200" />°C</strong></div>
            <div>{{ words('Асфальт','Track') }}<strong><ScrambleNumber :value="session.road ?? '—'" :delay="320" />°C</strong></div>
          </div>
          <div class="map-time"><Clock3 :size="16" aria-hidden="true" /><span>{{ words('Время на трассе','Track time') }}<strong>{{ gameTime?.estimated ? '≈ ' : '' }}<ScrambleNumber :value="gameTime?.value || '—'" :delay="440" /></strong></span></div>
        </section>
      </div>
      <section v-reveal="{ delay: 480, y: 24 }" class="board" data-snow>
        <div class="boardhead line">
          <div>
            <h2>{{ mode === 'session' ? words('Таблица сессии','Session') : words('Лучшие круги','Best laps') }}</h2>
            <small v-if="mode === 'session'">{{ online.length }} {{ words('на трассе','on track') }}</small>
            <small v-else>{{ ranked.length }} {{ words('с зачётным кругом','with a timed lap') }}</small>
          </div>
          <div class="modes">
            <ul v-if="mode === 'session' && perSector" class="legend" :aria-label="words('Мини-секторы','Mini sectors')">
              <li v-for="item in miniLegend" :key="item.state"><i class="mini" :class="'is-' + item.state" aria-hidden="true" />{{ item.label }}</li>
            </ul>
            <SegmentedControl v-model="mode" :options="sectorOptions" navigation-style :aria-label="words('Вид таблицы','Table view')" />
          </div>
        </div>
        <Transition name="board-swap" mode="out-in">
          <!-- On track now: each lap as it happens. Sector times of the lap
               under way, the mini sectors driven so far under each of them,
               and the time won or lost against the driver's own best. -->
          <div v-if="mode === 'session'" key="session" class="scroll"><table class="timing-table timing-table--session">
            <thead><tr>
              <th>{{ words('Пилот / машина','Driver / car') }}</th><th>{{ words('Круги','Laps') }}</th>
              <th v-for="label in ['S1','S2','S3']" :key="label" class="sector-head">{{ label }}</th>
              <th>{{ words('Δ к лучшему','Δ to best') }}</th><th>{{ words('Последний круг','Last lap') }}</th><th>{{ words('Лучший круг','Best lap') }}</th>
            </tr></thead>
            <tbody>
              <tr v-if="!online.length"><td colspan="8" class="empty">{{ words('На трассе пока нет пилотов','No drivers on track') }}</td></tr>
              <tr v-for="d in online" :key="d.name+'-'+d.slot" :class="{ 'is-pit': d.pit }">
                <td><div class="who">
                  <span class="plate" :class="{ 'plate--empty': !d.number }">{{ d.number || '' }}</span>
                  <span class="who__text"><strong>{{ d.name }}</strong><small>{{ d.car }}</small></span>
                  <span v-if="d.pit" class="pit-chip">{{ words('Боксы','Pit') }}</span>
                </div></td>
                <td>{{ d.laps }}</td>
                <td v-for="(s,i) in d.current" :key="i" class="sector">
                  <span :class="sectorClass(d, s, i)">{{ sectorTime(s) }}</span>
                  <span v-if="perSector" class="minis" aria-hidden="true">
                    <i v-for="step in perSector" :key="step" class="mini" :class="miniClass(d, i, step - 1)" />
                  </span>
                </td>
                <td><span v-if="deltaOf(d)" class="delta" :class="{ 'delta--gain': deltaOf(d).gain, 'delta--loss': deltaOf(d).loss }">{{ deltaOf(d).text }}</span><span v-else class="muted">—</span></td>
                <td>{{ time(d.last) }}</td>
                <td :class="{ record: d.best > 0 && record?.best === d.best }">{{ time(d.best) }}</td>
              </tr>
            </tbody>
          </table></div>
          <!-- The best lap of everyone who set one, fastest first. -->
          <div v-else key="best" class="scroll"><table class="timing-table timing-table--best">
            <thead><tr>
              <th>{{ words('Поз.','Pos.') }}</th><th>{{ words('Пилот / машина','Driver / car') }}</th><th>{{ words('Круги','Laps') }}</th>
              <th>S1</th><th>S2</th><th>S3</th><th>{{ words('Лучший круг','Best lap') }}</th><th>{{ words('Отставание','Gap') }}</th>
            </tr></thead>
            <tbody>
              <tr v-if="!ranked.length"><td colspan="8" class="empty">{{ words('Зачётных кругов пока нет','No timed laps yet') }}</td></tr>
              <tr v-for="(d, index) in ranked" :key="d.name+'-'+d.slot">
                <td>{{ index + 1 }}</td>
                <td><div class="who">
                  <span class="plate" :class="{ 'plate--empty': !d.number }">{{ d.number || '' }}</span>
                  <span class="who__text"><strong>{{ d.name }}</strong><small>{{ d.car }}</small></span>
                </div></td>
                <td>{{ d.laps }}</td>
                <td v-for="(s,i) in d.bestSectors" :key="i" :class="sectorClass(d, s, i)">{{ sectorTime(s) }}</td>
                <td :class="{ record: index === 0 }">{{ time(d.best) }}</td>
                <td class="muted">{{ gap(d) }}</td>
              </tr>
            </tbody>
          </table></div>
        </Transition>
      </section>
      <small v-reveal="{ delay: 600, y: 8 }" class="updated">{{ words('Обновлено','Updated') }} {{ formatInTimeZone(timing.updated * 1000, { hour: '2-digit', minute: '2-digit', second: '2-digit' }) }}</small>
      </div>
    </Transition>
  </section>
</template>
<style scoped>
/* Width, gutters and centring come from .ui-shell--wide, as on every page
   and in the footer. Timing colours: purple, the best anyone has done this
   session; green, the driver's own best; yellow, slower than that. */
.live {
  --lt-session: #b98cff;
  --lt-personal: #5de39a;
  --lt-slower: #ffc23d;
  margin-block: 24px 48px;
  color: var(--c-text);
}
:root[data-theme=light] .live {
  --lt-session: #7c3aed;
  --lt-personal: #16834b;
  --lt-slower: #c98a00;
}
.line,.metrics,.modes,.mapcard {display:flex;align-items:center;gap:14px}
.line,.mapcard {justify-content:space-between}
.line h1 {font-size:clamp(30px,4vw,48px);margin:0}
header.line {margin-bottom:16px}
header span,.live small,.metrics {font-size:13px;color:var(--c-text-2)}
.cards {display:grid;grid-template-columns:0.94fr 1.28fr;gap:16px;margin-bottom:18px}
.servers {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:18px}
.server-reveal {min-width:0}
.server-card {position:relative;isolation:isolate;display:block;width:100%;height:100%;padding:22px 28px;border:1px solid var(--c-line-strong);border-radius:20px;background:linear-gradient(110deg,var(--c-surface-solid),var(--c-blue-soft));color:inherit;font:inherit;text-align:left;cursor:pointer;transition:border-color var(--dur-2) var(--ease-out),box-shadow var(--dur-2) var(--ease-out),background-color var(--dur-2) var(--ease-out),transform var(--dur-2) var(--ease-out)}
.server-card:hover {border-color:var(--c-blue-line);box-shadow:inset 0 1px 0 var(--c-highlight);transform:translateY(-2px)}
.server-card:active {transform:scale(.985)}
.server-card:focus-visible {outline:2px solid var(--bm-blue-bright);outline-offset:3px}
.server-card--selected {border-color:color-mix(in srgb,var(--bm-blue-bright) 70%,transparent)}
.server-glow {position:absolute;inset:-1px;z-index:-1;border-radius:inherit;pointer-events:none;background:radial-gradient(120% 90% at 0% 0%,color-mix(in srgb,var(--bm-blue) 34%,transparent),transparent 62%),color-mix(in srgb,var(--bm-blue) 10%,var(--c-surface-solid));box-shadow:0 16px 40px color-mix(in srgb,var(--bm-blue) 30%,transparent),inset 0 1px 0 rgba(255,255,255,.12)}
.server-heading {display:flex;align-items:center;justify-content:space-between;gap:12px}
.server-title {font-size:22px;font-weight:700;transition:color var(--dur-3) var(--ease-out)}
/* The server being watched: its name lights up as it is picked, then keeps a
   soft glow. */
.server-card--selected .server-title {color:var(--c-accent-text);text-shadow:0 0 14px color-mix(in srgb,var(--bm-blue-bright) 32%,transparent);animation:server-name-lit 1300ms var(--ease-out)}
@keyframes server-name-lit {
  0% {text-shadow:0 0 0 transparent}
  22% {text-shadow:0 0 22px color-mix(in srgb,var(--bm-blue-bright) 85%,transparent),0 0 2px color-mix(in srgb,var(--bm-blue-bright) 60%,transparent)}
  100% {text-shadow:0 0 14px color-mix(in srgb,var(--bm-blue-bright) 32%,transparent)}
}
.server-status {display:flex;align-items:center;gap:8px;color:var(--c-text-2);font-size:13px}
.server-details {display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) auto;gap:18px;margin:22px 0 0}
.server-label,.server-value {display:block}
.server-label {color:var(--c-text-2);font-size:12px}
.server-value {margin:5px 0 0;font-weight:600;overflow-wrap:anywhere}
.timing-swap-enter-active {transition:opacity 420ms var(--ease-out),transform 560ms var(--ease-ios),filter 420ms var(--ease-out)}
.timing-swap-leave-active {transition:opacity 180ms var(--ease-out),transform 200ms var(--ease-out),filter 180ms var(--ease-out)}
.timing-swap-enter-from {opacity:0;filter:blur(8px);transform:translate3d(0,18px,0) scale(.995)}
.timing-swap-leave-to {opacity:0;filter:blur(4px);transform:scale(.99)}
.server-track {text-transform:capitalize}
.timing-unavailable {color:var(--c-text-2);font-size:14px}
.summary,.mapcard,.board {border:1px solid var(--c-line-strong);border-radius:20px;background:var(--c-surface-solid);overflow:hidden}
.summary,.mapcard {padding:22px 28px}
.summary,.mapcard {background:linear-gradient(110deg,var(--c-surface-solid),var(--c-blue-soft))}
.summary {display:flex;flex-direction:column;justify-content:flex-start;gap:32px}
.ey,.layout,th {font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--c-text-2)}
.ey span {margin-left:10px;border:1px solid var(--c-line-strong);border-radius:7px;padding:3px 8px;letter-spacing:0}
.track {text-transform:capitalize;margin:10px 0 2px;font-size:clamp(30px,4vw,48px)}
.metrics {display:grid;grid-template-columns:1fr 1fr;gap:20px 24px;align-items:start}
.metrics div {border-left:1px solid var(--c-line-strong);padding-left:14px}
.metrics .best-lap {grid-column:1 / -1}
.metrics .session-clock {grid-column:1 / -1}
.metrics strong {display:block;font:600 clamp(20px,1.6vw,24px)/1.35 var(--font-mono);color:var(--c-text)}
.metrics .best-lap strong {font-size:clamp(30px,3vw,42px)}
.live .record {color:var(--lt-session)}
.mapcard {position:relative;justify-content:center;padding-top:68px;padding-bottom:80px}
.map-location,.map-weather {position:absolute;top:24px;display:flex;align-items:center;gap:7px;color:var(--c-text-2);font-size:13px;line-height:1.35}
.map-location {left:28px;max-width:43%}
.map-weather {right:28px;max-width:43%;text-align:right;justify-content:flex-end}
.map-location svg,.map-weather svg {flex:none;color:var(--c-accent-text)}
.map-temperatures {position:absolute;left:28px;right:28px;bottom:20px;display:flex;justify-content:flex-start;gap:32px;color:var(--c-text-2);font-size:13px}
.map-temperatures div {border-left:1px solid var(--c-line-strong);padding-left:14px}
.map-temperatures strong {display:block;color:var(--c-text);font:600 22px/1.35 var(--font-mono)}
.map-time {position:absolute;right:28px;bottom:20px;display:flex;align-items:center;gap:8px;color:var(--c-text-2);font-size:13px}
.map-time svg {color:var(--c-accent-text);flex:none}
.map-time strong {display:block;color:var(--c-text);font:600 22px/1.35 var(--font-mono)}
/* Location and weather slide in from their own sides; the weather icon
   settles with a small turn. */
.label-left-enter-active,.label-right-enter-active {transition:opacity 520ms var(--ease-out),transform 680ms var(--ease-ios),filter 520ms var(--ease-out)}
.label-right-enter-active {transition-delay:120ms}
.label-left-enter-from,.label-right-enter-from {opacity:0;filter:blur(6px)}
.label-left-enter-from {transform:translateX(-16px)}
.label-right-enter-from {transform:translateX(16px)}
.map-weather svg {animation:weather-settle 760ms var(--ease-spring) 220ms backwards}
@keyframes weather-settle {from {opacity:0;transform:scale(.55) rotate(-24deg)}}
.outline {position:relative;width:min(100%,400px,calc(260px * var(--display-ratio)));flex:none;opacity:0}
/* The track settles into its card: it comes in larger and blurred and
   shrinks to its own size (a transform, so its box never changes). */
.outline--in {opacity:1;animation:track-settle 1100ms var(--ease-ios)}
@keyframes track-settle {
  from {opacity:0;transform:scale(1.42);filter:blur(10px)}
  55% {opacity:1}
  to {opacity:1;transform:none;filter:none}
}
.outline::before {content:'';position:absolute;inset:-12%;z-index:0;pointer-events:none;background:radial-gradient(ellipse,rgba(3,8,20,.48),transparent 70%)}
.outline img {position:relative}
/* Daylight: no dark pool behind the map, and the white circuit drawn in ink. */
:root[data-theme='light'] .outline::before {display:none}
:root[data-theme='light'] .outline img {filter:invert(1);opacity:.82}
:root[data-theme='light'] .summary,:root[data-theme='light'] .mapcard {background:var(--c-surface-solid)}
.outline img {width:100%;display:block}.dot {position:absolute;transform:translate(-50%,-50%);transition:left .4s linear,top .4s linear;border:2px solid #102034;background:#78baff;color:#091422;border-radius:100px;min-width:21px;padding:1px 3px;text-align:center;font:700 12px/16px var(--font-mono)}.dot.pit {background:#ffc66c}
.outline--rotated img {position:absolute;left:50%;top:50%;width:calc(100% * var(--map-ratio));max-width:none;transform:translate(-50%, -50%) rotate(90deg)}
.outline--rotated.outline--flipped img {transform:translate(-50%, -50%) rotate(270deg)}
.outline--flipped:not(.outline--rotated) img {transform:rotate(180deg)}
.boardhead {padding:18px 24px;flex-wrap:wrap}.boardhead h2 {margin:0;font-size:22px}
.modes {gap:20px;flex-wrap:wrap;justify-content:flex-end}
.legend {display:flex;flex-wrap:wrap;gap:6px 16px;margin:0;padding:0;list-style:none;color:var(--c-text-2);font-size:12px}
.legend li {display:flex;align-items:center;gap:7px}
.board-swap-enter-active {transition:opacity 320ms var(--ease-out),transform 420ms var(--ease-ios)}
.board-swap-leave-active {transition:opacity 140ms var(--ease-out)}
.board-swap-enter-from {opacity:0;transform:translateY(8px)}
.board-swap-leave-to {opacity:0}
.scroll {overflow-x:auto}.live table {width:100%;min-width:890px;border-collapse:collapse;text-align:left}
th,td {padding:13px 10px;border-top:1px solid var(--c-line);white-space:nowrap}
th:first-child,td:first-child {padding-left:24px}th:last-child,td:last-child {padding-right:24px}
th {text-align:left;font-size:11px}thead {background:var(--c-surface-2)}
td {font:500 15px var(--font-mono);vertical-align:middle}
tbody tr {transition:background-color var(--dur-2) var(--ease-out)}
tbody tr:hover {background:var(--c-blue-soft)}
.live .personal-sector {color:var(--lt-personal)}
.empty {color:var(--c-text-2);font:14px var(--font-body)}
.muted {color:var(--c-text-3)}
/* Driver: race number on a small plate, name and car. */
/* max-content: the table must not squeeze the name and the pit chip into the
   next column (a flex box under-reports its minimum width inside a cell). */
.who {display:flex;align-items:center;gap:12px;width:max-content;font:14px var(--font-body)}
.who__text {display:grid;flex:none}
.who small {color:var(--c-text-2);font-size:12px}
.plate--empty {visibility:hidden}
.plate {display:inline-grid;flex:none;place-items:center;min-width:36px;height:26px;padding:0 6px;border:1px solid var(--c-line-strong);border-radius:8px;background:var(--c-sunken);color:var(--c-text);font:700 13px/1 var(--font-mono)}
.pit-chip {flex:none;padding:3px 8px;border:1px solid color-mix(in srgb,var(--lt-slower) 50%,transparent);border-radius:var(--r-pill);color:var(--lt-slower);font:700 10.5px/1 var(--font-mono);letter-spacing:.08em;text-transform:uppercase}
tr.is-pit td {color:var(--c-text-2)}
/* Sector time over its mini sectors. */
.sector {min-width:84px}
.sector > span:first-child {display:block}
.minis {display:flex;gap:2px;margin-top:6px}
.mini {display:block;flex:none;width:8px;height:10px;border-radius:2px;background:var(--c-line-strong)}
.mini.is-session {background:var(--lt-session)}
.mini.is-personal {background:var(--lt-personal)}
.mini.is-slower {background:var(--lt-slower)}
.mini.is-pit {background:var(--c-text-3)}
/* Ahead of the car: last lap's colours, faint. */
.mini.is-ghost {opacity:.28}
/* Where the car is now. */
.mini.is-active {opacity:1;background:transparent;box-shadow:inset 0 0 0 1.5px var(--c-text-2);animation:mini-here 1.4s ease-in-out infinite}
.minis .mini:is(.is-session,.is-personal,.is-slower,.is-pit):not(.is-ghost) {animation:mini-in 420ms var(--ease-spring) backwards}
@keyframes mini-in {from {opacity:0;transform:scaleY(.3)}}
@keyframes mini-here {50% {box-shadow:inset 0 0 0 1.5px var(--c-text)}}
/* Won or lost against the own best so far this lap. */
.delta {display:inline-block;padding:4px 9px;border-radius:var(--r-pill);background:var(--c-sunken);font:600 13px/1 var(--font-mono)}
.delta--gain {color:var(--lt-personal);background:color-mix(in srgb,var(--lt-personal) 14%,transparent)}
.delta--loss {color:var(--lt-slower);background:color-mix(in srgb,var(--lt-slower) 14%,transparent)}
.updated {display:block;margin-top:12px}
@media(max-width:850px){.cards{grid-template-columns:1fr}.metrics{gap:12px}.mapcard,.summary{padding:18px}.mapcard{padding-top:74px;padding-bottom:76px}.map-location{left:18px;top:20px}.map-weather{right:18px;top:20px}.map-temperatures{left:18px;right:18px;bottom:16px;gap:18px}.map-time{right:18px;bottom:16px}.boardhead{padding:14px}.modes{flex-wrap:wrap}}
@media(max-width:700px){.servers{grid-template-columns:1fr}.server-card{padding:18px}.server-details{gap:12px}}
@media(prefers-reduced-motion:reduce){
  .dot,.server-card,.timing-swap-enter-active,.timing-swap-leave-active,.label-left-enter-active,.label-right-enter-active,.board-swap-enter-active,.board-swap-leave-active,tbody tr{transition:none}
  .server-card:hover{transform:none}
  .outline--in,.map-weather svg,.mini,.server-card--selected .server-title{animation:none}
}
</style>
