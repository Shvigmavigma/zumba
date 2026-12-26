import { nextTick } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
// Only the home page ships in the main bundle; every other screen loads on demand.
import MainMenu from './pages/MainMenu.vue'
import { covered } from './pages/wrapped/flat/curtain'
import { state } from './store'
import { prefersReducedMotion } from './ui/motion/env'

const PilotList = () => import('./pages/PilotList.vue')
const PilotDetails = () => import('./pages/PilotDetails.vue')
const Login = () => import('./pages/Login.vue')
const Registration = () => import('./pages/Registration.vue')
const Profile = () => import('./pages/Profile.vue')
const ProfileEdit = () => import('./pages/ProfileEdit.vue')
const RaceDetails = () => import('./pages/RaceDetails.vue')
const RaceEdit = () => import('./pages/RaceEdit.vue')
const RaceAdminList = () => import('./pages/RaceAdminList.vue')
const RaceCalendar = () => import('./pages/RaceCalendar.vue')
const AppealModeration = () => import('./pages/AppealModeration.vue')
const BannerEdit = () => import('./pages/BannerEdit.vue')
const NewsManage = () => import('./pages/NewsManage.vue')
const AdminUserList = () => import('./pages/AdminUserList.vue')
const UserEditModeration = () => import('./pages/UserEditModeration.vue')
const TeamList = () => import('./pages/TeamList.vue')
const HallOfFame = () => import('./pages/HallOfFame.vue')
const ChampionshipList = () => import('./pages/ChampionshipList.vue')
const FuelCalculator = () => import('./pages/FuelCalculator.vue')
const Competitions = () => import('./pages/Competitions.vue')
const CompetitionBracket = () => import('./pages/CompetitionBracket.vue')
const LegalIndex = () => import('./pages/LegalIndex.vue')
const LegalDocuments = () => import('./pages/LegalDocuments.vue')
const NotFound = () => import('./pages/NotFound.vue')

/** The bracket and its pairs are shown without the site's header and footer. */
export const isStandaloneCompetition = (route) => route.name === 'competition-bracket' || (route.name === 'competition-view' && Boolean(route.query.match))
// Which of the three page frames a route is drawn in (App.vue, main.js).
const frameOf = (route) => route.name === 'wrapped' ? 'wrapped' : isStandaloneCompetition(route) ? 'standalone' : 'site'
const WRAPPED_YEAR = __WRAPPED_YEAR__ || new Date().getFullYear()

/** A list fills in after its page opens: the place to go back to may not exist yet.
    Resolves to false once the visitor scrolls by themselves. */
async function tallEnough(top) {
  const until = performance.now() + 600
  const touched = new AbortController()
  const { signal } = touched
  for (const name of ['wheel', 'touchstart', 'keydown']) addEventListener(name, () => touched.abort(), { signal, passive: true })
  while (!signal.aborted && document.documentElement.scrollHeight - innerHeight < top && performance.now() < until) await new Promise(requestAnimationFrame)
  const left = !signal.aborted
  touched.abort()
  return left
}

const router = createRouter({
  history: createWebHistory(),
  async scrollBehavior(to, from, savedPosition) {
    if (to.path === from.path) return false
    // The leaving page is pinned to the screen (ui/motion/pin.js), so nothing waits for its fade.
    if (!savedPosition) return { top: 0 }
    // Another page may have been opened meanwhile.
    return await tallEnough(savedPosition.top) && router.currentRoute.value.path === to.path && savedPosition
  },
  routes: [
    { path: '/', component: MainMenu, meta: { design: true } },
    { path: '/wrapped/:year(\\d{4})/:id(\\d+)?', name: 'wrapped', component: () => import('./pages/wrapped/Wrapped.vue') },
    // Links without a year open the latest season.
    { path: '/wrapped/:id(\\d{1,3})?', redirect: to => ({ name: 'wrapped', params: { year: WRAPPED_YEAR, id: to.params.id }, query: to.query }) },
    { path: '/live/ac', component: () => import('./pages/LiveTiming.vue'), meta: { design: true } },
    { path: '/pilots', component: PilotList, meta: { design: true } },
    { path: '/pilots/:id', component: PilotDetails, meta: { design: true } },
    { path: '/teams', component: TeamList, meta: { design: true } },
    { path: '/championships', component: ChampionshipList, meta: { design: true } },
    { path: '/hall-of-fame', component: HallOfFame, meta: { design: true } },
    { path: '/fuel-calculator', component: FuelCalculator, meta: { design: true } },
    { path: '/login', component: Login, meta: { design: true } },
    { path: '/register', component: Registration, meta: { design: true } },
    { path: '/profile', component: Profile, meta: { auth: true, design: true } },
    { path: '/profile/edit', component: ProfileEdit, meta: { auth: true, design: true } },
    { path: '/races/new', component: RaceEdit, meta: { roles: ['admin', 'moder'] } },
    { path: '/races/manage', component: RaceAdminList, meta: { roles: ['admin', 'moder'] } },
    { path: '/races/:id', component: RaceDetails, meta: { auth: true, design: true } },
    { path: '/races/:id/edit', component: RaceEdit, meta: { roles: ['admin', 'moder'] } },
    { path: '/calendar', component: RaceCalendar, meta: { design: true } },
    { path: '/appeals', component: AppealModeration, meta: { roles: ['admin', 'moder', 'marshall'] } },
    { path: '/banners', component: BannerEdit, meta: { roles: ['admin', 'moder', 'smm'] } },
    { path: '/news/manage', component: NewsManage, meta: { roles: ['admin', 'moder', 'smm'] } },
    { path: '/admin', redirect: '/admin/users' },
    // One view key for all sections: switching them keeps what is typed in the forms.
    { path: '/admin/:section(users|races|teams|design|system)', component: AdminUserList, meta: { roles: ['admin'], design: true, viewKey: '/admin' } },
    {
      path: '/moderation',
      component: () => import('./pages/ModerationHub.vue'),
      meta: { roles: ['admin', 'moder'], design: true, viewKey: '/moderation' },
      redirect: '/moderation/users',
      children: [
        { path: 'users', component: UserEditModeration },
        { path: 'crews', component: () => import('./pages/CrewModeration.vue') }
      ]
    },
    { path: '/notifications', component: () => import('./pages/Notifications.vue'), meta: { auth: true, design: true } },
    { path: '/competitions/manage', name: 'competition-manage', component: Competitions, meta: { roles: ['admin', 'moder'] } },
    { path: '/competitions/bracket/:token', name: 'competition-bracket', component: CompetitionBracket },
    { path: '/competitions/view/:token', name: 'competition-view', component: Competitions },
    { path: '/legal', component: LegalIndex, meta: { design: true } },
    { path: '/privacy-policy', component: LegalDocuments, meta: { design: true, legalDocument: 'privacy' } },
    { path: '/terms', component: LegalDocuments, meta: { design: true, legalDocument: 'terms' } },
    { path: '/cookies', component: LegalDocuments, meta: { design: true, legalDocument: 'cookies' } },
    { path: '/:pathMatch(.*)*', component: NotFound, meta: { design: true } }
  ]
})

router.beforeEach((to) => {
  if ((to.meta.auth || to.meta.roles) && !state.user) {
    return '/register'
  }
  if ((to.meta.auth || to.meta.roles) && state.user?.status !== 'active') {
    return '/'
  }
  if (to.meta.roles && !to.meta.roles.includes(state.user?.role)) {
    return '/'
  }
})

// Another frame replaces the whole tree, header included, which no <Transition>
// spans: the browser crossfades the two screens instead.
// Not under the band of Wrapped, which covers the change by itself.
router.beforeResolve((to, from) => {
  if (!from.matched.length || frameOf(to) === frameOf(from) || !document.startViewTransition || covered() || prefersReducedMotion()) return
  return new Promise((proceed) => {
    const root = document.documentElement
    root.classList.add('is-frame-swap')
    const swap = document.startViewTransition(() => new Promise((shown) => {
      const stop = router.afterEach(() => {
        stop()
        nextTick(shown)
      })
      proceed()
    }))
    // Skipped by the browser (a hidden tab, a second transition): the page still changes.
    swap.ready.catch(() => {})
    swap.finished.finally(() => root.classList.remove('is-frame-swap'))
  })
})

export default router
