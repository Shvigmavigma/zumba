import { createApp } from 'vue'
import { createI18n } from 'vue-i18n'
import App from './App.vue'
import router from './router'
import { installChunkRecovery } from './chunkRecovery'
import { bindI18n, ensureLocaleMessages, initialMessages } from './i18n/locales'
import { state } from './store'
import { installUi } from './ui/plugin'
import './styles.css'
import './design/index.css'

const i18n = createI18n({
  legacy: false,
  locale: state.locale,
  fallbackLocale: 'en',
  messages: initialMessages
})
bindI18n(i18n)

installChunkRecovery(router)

const app = createApp(App)
installUi(app)
app.use(router).use(i18n)
// English copy is a chunk of its own; mount once the chosen language is in.
ensureLocaleMessages(state.locale).catch(() => {}).finally(() => app.mount('#app'))
