import { createApp, h } from 'vue'
import { RouterView } from 'vue-router'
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

// A direct Wrapped link needs only static files. Leave the session, seasonal
// effects and live timing pollers unmounted until the visitor returns to the site.
const app = createApp({
  render() {
    const route = router.currentRoute.value
    return route.name === 'wrapped' ? h(RouterView, { key: route.path }) : h(App)
  }
})
installUi(app)
app.use(router).use(i18n)
// English copy is a chunk of its own; mount once the chosen language is in.
Promise.all([ensureLocaleMessages(state.locale), router.isReady()]).catch(() => {}).finally(() => app.mount('#app'))
