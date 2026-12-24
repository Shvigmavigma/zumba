<script setup>
// Crews of a crew race or crew championship: registration of a crew, the
// pilot's own crew and invitations, the list of crews, and the staff tools
// (manual registration, rename, pilots). Every rule is checked again by the
// backend; the panel explains the rules before the pilot runs into them.
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Car, Check, Hash, Info, Mail, Pencil, Send, ShieldCheck, Trash2, UserPlus, Users, X } from 'lucide-vue-next'
import FormField from '../../ui/FormField.vue'
import EmptyState from '../../ui/EmptyState.vue'
import IracingGate from '../IracingGate.vue'
import LiveryField from '../LiveryField.vue'
import CrewCard from './CrewCard.vue'
import PilotPicker from './PilotPicker.vue'
import { formatPilotNumber } from '../../pilotDisplay'
import { iracingBlockedPilots, iracingEntryBlock } from '../../iracing'
import { liveryForCar, liveryIssue, liveryValue } from '../../livery'
import { state } from '../../store'
import { CREW_NAME_MAX_LENGTH, crewApi, crewNameIssue, crewPilotName, normalizeCrewName } from '../../crews'

const props = defineProps({
  kind: { type: String, default: 'race' },
  eventId: { type: [Number, String], required: true },
  allowedCars: { type: Array, default: () => [] },
  game: { type: String, default: 'ACC' },
  canManage: { type: Boolean, default: false },
  maxCrews: { type: Number, default: 0 }
})
const emit = defineEmits(['changed'])
const { t } = useI18n()

const data = ref(null)
const loadError = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)

// Pilot: a new crew.
const form = ref(emptyForm())
const invitees = ref([])
const formTouched = ref(false)
// Pilot: their crew.
const renaming = ref(false)
const renameValue = ref('')
const detailsOpen = ref(false)
const detailsCar = ref('')
const detailsNumber = ref('')
const detailsLivery = ref('')
// Staff.
const staffOpen = ref(false)
const staffForm = ref(emptyForm())
const staffCreator = ref(null)
const staffMembers = ref([])
const staffRenameId = ref(null)
const staffRenameValue = ref('')
const staffAddId = ref(null)

function emptyForm() {
  return { name: '', car: props.allowedCars[0] || '', number: '', livery: '' }
}

const maxPilots = computed(() => Number(data.value?.event?.crew_max_pilots) || 0)
const crews = computed(() => data.value?.crews || [])
const myCrew = computed(() => crews.value.find((crew) => crew.id === data.value?.my_crew_id) || null)
const isCreator = computed(() => Boolean(myCrew.value && state.user && myCrew.value.creator_id === state.user.id))
const invitations = computed(() => data.value?.my_invitations || [])
const otherCrews = computed(() => crews.value.filter((crew) => crew.id !== myCrew.value?.id))
const approvedCount = computed(() => crews.value.filter((crew) => crew.status === 'approved').length)
const registrationOpen = computed(() => Boolean(data.value?.registration_open))
const changesOpen = computed(() => Boolean(data.value?.changes_open))
const cars = computed(() => props.allowedCars || [])
const isAc = computed(() => props.game === 'AC')

// Without a confirmed iRacing ID a pilot can neither register a crew nor accept a place in one.
const iracingBlock = computed(() => iracingEntryBlock({ game: props.game, championship_id: props.kind === 'championship' ? props.eventId : null }, state.user))

function activeSeats(crew) {
  return crew.members.filter((member) => ['accepted', 'invited', 'queued'].includes(member.status))
}
function crewMemberIds(crew) {
  return activeSeats(crew).map((member) => member.user_id)
}

const myCrewSeatsLeft = computed(() => (myCrew.value ? maxPilots.value - activeSeats(myCrew.value).length : 0))
// After a decline, an approved crew invites a replacement without moderation.
const nextInviteIsImmediate = computed(() => Boolean(myCrew.value && myCrew.value.status === 'approved' && myCrew.value.replacement_slots > 0))
const formSeatsLeft = computed(() => maxPilots.value - 1 - invitees.value.length)

function nameError(value, touched = true) {
  if (!touched && !String(value || '').trim()) return ''
  const issue = crewNameIssue(value)
  return issue ? t(`crews.name.${issue}`, { max: CREW_NAME_MAX_LENGTH }) : ''
}

function numberError(value, ownCrewId = null) {
  const raw = String(value || '').trim()
  if (!raw) return ''
  if (!/^\d{1,3}$/.test(raw) || Number(raw) < 1) return t('raceDetails.invalidRacePilotNumber')
  const owner = crews.value.find((crew) => Number(crew.race_number) === Number(raw) && crew.id !== ownCrewId)
  return owner ? t('crews.form.numberTaken', { number: formatPilotNumber(Number(raw)), name: owner.display_name }) : ''
}

const formNameError = computed(() => nameError(form.value.name, formTouched.value))
const formNumberError = computed(() => numberError(form.value.number))
const renameError = computed(() => nameError(renameValue.value))
const staffNameError = computed(() => nameError(staffForm.value.name, false))
const staffRenameError = computed(() => nameError(staffRenameValue.value))
const formValid = computed(() => !crewNameIssue(form.value.name) && form.value.number && !formNumberError.value && !liveryIssue(form.value.livery) && (form.value.car || !cars.value.length))

async function load() {
  loadError.value = ''
  try {
    data.value = await crewApi.list(props.kind, props.eventId)
  } catch (err) {
    loadError.value = err.message
  }
}

/** The error to show; a missing iRacing ID is told with the names of the pilots it is about. */
function errorText(err, pilots) {
  const known = [...pilots, state.user, ...crews.value.flatMap((crew) => crew.members.map((member) => member.user))]
  const blocked = iracingBlockedPilots(err, (id) => crewPilotName(known.find((pilot) => Number(pilot?.id) === id), `ID ${id}`))
  if (!blocked) return err.message
  return [
    blocked.missing && t('iracing.crew.missing', { names: blocked.missing }),
    blocked.pending && t('iracing.crew.pending', { names: blocked.pending }),
    t('iracing.crew.outcome')
  ].filter(Boolean).join(' ')
}

/** Runs a crew action on these pilots: the list comes back from the server after every change. */
async function run(action, success = '', pilots = []) {
  error.value = ''
  notice.value = ''
  busy.value = true
  try {
    const result = await action()
    if (result && result.crews) data.value = result
    else await load()
    notice.value = success
    emit('changed')
    return true
  } catch (err) {
    error.value = errorText(err, pilots)
    return false
  } finally {
    busy.value = false
  }
}

function addInvitee(pilot) {
  if (formSeatsLeft.value <= 0 || invitees.value.some((item) => item.id === pilot.id) || pilot.id === state.user?.id) return
  invitees.value = [...invitees.value, pilot]
}

function removeInvitee(id) {
  invitees.value = invitees.value.filter((item) => item.id !== id)
}

async function registerCrew() {
  formTouched.value = true
  if (!formValid.value) return
  const ok = await run(() => crewApi.register(props.kind, props.eventId, {
    name: normalizeCrewName(form.value.name),
    car_model: form.value.car || cars.value[0] || 'TBD',
    race_number: Number(form.value.number),
    ...(isAc.value ? { livery: liveryValue(form.value.livery) } : {}),
    invite_user_ids: invitees.value.map((pilot) => pilot.id)
  }), t('crews.notice.registered'), invitees.value)
  if (ok) {
    form.value = emptyForm()
    invitees.value = []
    formTouched.value = false
  }
}

function startRename() {
  renameValue.value = myCrew.value.name
  renaming.value = true
}

async function saveRename() {
  if (crewNameIssue(renameValue.value)) return
  if (normalizeCrewName(renameValue.value) === myCrew.value.name) {
    renaming.value = false
    return
  }
  if (myCrew.value.status === 'approved' && !window.confirm(t('crews.confirm.renameModeration'))) return
  if (await run(() => crewApi.update(myCrew.value.id, { name: normalizeCrewName(renameValue.value) }), t('crews.notice.renamed'))) renaming.value = false
}

function startDetails() {
  detailsCar.value = myCrew.value.car_model || cars.value[0] || ''
  detailsNumber.value = myCrew.value.race_number ? String(myCrew.value.race_number) : ''
  detailsLivery.value = myCrew.value.livery || ''
  detailsOpen.value = true
}

const detailsNumberError = computed(() => (myCrew.value ? numberError(detailsNumber.value, myCrew.value.id) : ''))

watch(detailsCar, (value) => {
  if (detailsOpen.value) detailsLivery.value = liveryForCar(detailsLivery.value, myCrew.value?.livery, value === myCrew.value?.car_model)
})

async function saveDetails() {
  if (!detailsNumber.value || detailsNumberError.value) return
  if (await run(() => crewApi.update(myCrew.value.id, { car_model: detailsCar.value, race_number: Number(detailsNumber.value), ...(isAc.value ? { livery: liveryValue(detailsLivery.value) } : {}) }), t('crews.notice.saved'))) detailsOpen.value = false
}

async function invite(pilot) {
  if (!myCrew.value) return
  const immediate = nextInviteIsImmediate.value
  if (!immediate && myCrew.value.status === 'approved' && !window.confirm(t('crews.confirm.inviteModeration'))) return
  await run(() => crewApi.invite(myCrew.value.id, pilot.id), immediate ? t('crews.notice.invitedNow', { name: crewPilotName(pilot) }) : t('crews.notice.invitedLater', { name: crewPilotName(pilot) }), [pilot])
}

async function removeMember(member) {
  const name = crewPilotName(member.user)
  const message = myCrew.value.status === 'approved' ? t('crews.confirm.removeModeration', { name }) : t('crews.confirm.remove', { name })
  if (!window.confirm(message)) return
  await run(() => crewApi.removeMember(myCrew.value.id, member.user_id), t('crews.notice.removed', { name }))
}

async function deleteCrew(crew) {
  if (!window.confirm(t('crews.confirm.delete', { name: crew.display_name }))) return
  await run(async () => {
    await crewApi.remove(crew.id)
    return null
  }, t('crews.notice.deleted'))
}

async function accept(invitation) {
  await run(() => crewApi.accept(invitation.member_id), t('crews.notice.accepted', { name: invitation.crew.display_name }))
}

async function decline(invitation) {
  if (!window.confirm(t('crews.confirm.decline', { name: invitation.crew.display_name }))) return
  await run(() => crewApi.decline(invitation.member_id), t('crews.notice.declined'))
}

// ---- staff

function addStaffMember(pilot) {
  if (staffMembers.value.some((item) => item.id === pilot.id) || staffCreator.value?.id === pilot.id) return
  if (1 + staffMembers.value.length >= maxPilots.value) return
  staffMembers.value = [...staffMembers.value, pilot]
}

async function registerManually() {
  if (crewNameIssue(staffForm.value.name) || !staffCreator.value || !staffForm.value.number || numberError(staffForm.value.number)) {
    error.value = t('crews.staff.fillAll')
    return
  }
  const ok = await run(() => crewApi.registerManually(props.kind, props.eventId, {
    name: normalizeCrewName(staffForm.value.name),
    car_model: staffForm.value.car || cars.value[0] || 'TBD',
    race_number: Number(staffForm.value.number),
    creator_id: staffCreator.value.id,
    member_user_ids: staffMembers.value.map((pilot) => pilot.id)
  }), t('crews.notice.registeredByStaff'), [staffCreator.value, ...staffMembers.value])
  if (ok) {
    staffForm.value = emptyForm()
    staffCreator.value = null
    staffMembers.value = []
    staffOpen.value = false
  }
}

function startStaffRename(crew) {
  staffRenameId.value = crew.id
  staffRenameValue.value = crew.name
}

async function saveStaffRename(crew) {
  if (crewNameIssue(staffRenameValue.value)) return
  if (await run(() => crewApi.staffUpdate(crew.id, { name: normalizeCrewName(staffRenameValue.value) }), t('crews.notice.renamed'))) staffRenameId.value = null
}

async function staffAdd(crew, pilot) {
  await run(() => crewApi.staffAddMember(crew.id, pilot.id), t('crews.notice.added', { name: crewPilotName(pilot) }), [pilot])
  staffAddId.value = null
}

async function staffRemove(crew, member) {
  const name = crewPilotName(member.user)
  if (!window.confirm(t('crews.confirm.remove', { name }))) return
  await run(() => crewApi.staffRemoveMember(crew.id, member.user_id), t('crews.notice.removed', { name }))
}

const title = computed(() => {
  if (myCrew.value) return t('crews.panel.myCrew')
  if (registrationOpen.value && state.user) return t('crews.panel.register')
  return t('crews.panel.title')
})

watch(() => props.allowedCars, () => {
  if (!form.value.car) form.value.car = props.allowedCars[0] || ''
  if (!staffForm.value.car) staffForm.value.car = props.allowedCars[0] || ''
})
watch(() => props.eventId, load)
onMounted(load)
defineExpose({ reload: load })
</script>

<template>
  <section id="race-registration" class="crews ui-card" aria-labelledby="crews-title">
    <header class="ui-card__head">
      <div class="ui-card__title">
        <p class="ui-eyebrow ui-eyebrow--accent">{{ t('crews.panel.eyebrow', { max: maxPilots }) }}</p>
        <h2 id="crews-title">{{ title }}</h2>
      </div>
      <span class="ui-chip ui-chip--blue"><Users :size="14" />{{ maxCrews ? t('crews.panel.countOf', { count: approvedCount, max: maxCrews }) : t('crews.panel.count', { count: approvedCount }) }}</span>
    </header>

    <p v-if="loadError" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ loadError }}</p>
    <EmptyState v-else-if="!data" loading compact :title="t('ui.common.loading')" />

    <template v-else>
      <Transition name="ui-fade"><p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p></Transition>
      <Transition name="ui-fade"><p v-if="notice" class="ui-alert ui-alert--success" role="status"><Check :size="18" />{{ notice }}</p></Transition>

      <!-- Invitations to this pilot -->
      <div v-if="invitations.length" class="crews__block">
        <h3 class="crews__subtitle"><Mail :size="16" />{{ t('crews.invite.title') }}</h3>
        <p v-if="myCrew" class="ui-alert ui-alert--info"><Info :size="18" />{{ t('crews.invite.alreadyInCrew', { name: myCrew.display_name }) }}</p>
        <CrewCard v-for="invitation in invitations" :key="invitation.member_id" :crew="invitation.crew" :max-pilots="maxPilots">
          <p class="crews__lead">{{ t('crews.invite.from', { name: crewPilotName(invitation.invited_by, t('crews.invite.someone')) }) }}</p>
          <IracingGate v-if="iracingBlock && !myCrew" :reason="iracingBlock" invitation />
          <div class="crews__actions">
            <button class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="busy || Boolean(myCrew) || Boolean(iracingBlock) || !changesOpen" @click="accept(invitation)"><Check :size="16" />{{ t('crews.invite.accept') }}</button>
            <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="busy || !changesOpen" @click="decline(invitation)"><X :size="16" />{{ t('crews.invite.decline') }}</button>
          </div>
          <p class="ui-faint crews__note">{{ t('crews.invite.ignoreNote') }}</p>
        </CrewCard>
      </div>

      <!-- The pilot's crew -->
      <div v-if="myCrew" class="crews__block">
        <CrewCard :crew="myCrew" :max-pilots="maxPilots" show-status mine :removable="isCreator && changesOpen" :busy="busy" @remove="removeMember">
          <p v-if="myCrew.status === 'pending'" class="ui-alert ui-alert--info"><Info :size="18" />{{ myCrew.ever_approved ? t('crews.mine.pendingAgain') : t('crews.mine.pending') }}</p>
          <p v-else-if="myCrew.status === 'rejected'" class="ui-alert" role="alert">
            <AlertTriangle :size="18" /><span><b>{{ t('crews.mine.rejected') }}</b> {{ myCrew.rejection_reason }}<br />{{ isCreator ? t('crews.mine.rejectedFix') : '' }}</span>
          </p>
          <p v-if="!changesOpen" class="ui-faint crews__note">{{ t('crews.mine.locked') }}</p>

          <template v-if="isCreator && changesOpen">
            <!-- Rename -->
            <Transition name="ui-pop" mode="out-in">
            <form v-if="renaming" class="crews__inline" @submit.prevent="saveRename">
              <FormField v-slot="{ id, describedBy, invalid }" :label="t('crews.form.name')" :error="renameError" :count="normalizeCrewName(renameValue).length" :max="CREW_NAME_MAX_LENGTH" required>
                <input :id="id" v-model="renameValue" class="ui-input" :maxlength="CREW_NAME_MAX_LENGTH + 8" :aria-describedby="describedBy" :aria-invalid="invalid" />
              </FormField>
              <p v-if="myCrew.status === 'approved'" class="ui-faint crews__note">{{ t('crews.mine.renameNote') }}</p>
              <div class="crews__actions">
                <button class="ui-btn ui-btn--primary ui-btn--sm" type="submit" :disabled="busy || Boolean(renameError)">{{ t('common.save') }}</button>
                <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="renaming = false">{{ t('common.cancel') }}</button>
              </div>
            </form>

            <!-- Car and number -->
            <form v-else-if="detailsOpen" class="crews__inline" @submit.prevent="saveDetails">
              <div class="crews__row">
                <FormField v-slot="{ id }" :label="t('common.car')" :icon="Car">
                  <select :id="id" v-model="detailsCar" class="ui-select">
                    <option v-if="!cars.length" value="">TBD</option>
                    <option v-for="item in cars" :key="item">{{ item }}</option>
                  </select>
                </FormField>
                <FormField v-slot="{ id, invalid }" :label="t('crews.form.number')" :error="detailsNumberError" :icon="Hash" required>
                  <input :id="id" v-model="detailsNumber" class="ui-input crews__number" inputmode="numeric" maxlength="3" required :aria-invalid="invalid" />
                </FormField>
              </div>
              <LiveryField v-if="isAc" v-model="detailsLivery" />
              <div class="crews__actions">
                <button class="ui-btn ui-btn--primary ui-btn--sm" type="submit" :disabled="busy || Boolean(detailsNumberError)">{{ t('common.save') }}</button>
                <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="detailsOpen = false">{{ t('common.cancel') }}</button>
              </div>
            </form>

            <div v-else class="crews__actions">
              <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="busy" @click="startRename"><Pencil :size="15" />{{ t('crews.mine.rename') }}</button>
              <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="busy" @click="startDetails"><Car :size="15" />{{ t('crews.mine.details') }}</button>
              <button class="ui-btn ui-btn--danger ui-btn--sm" type="button" :disabled="busy" @click="deleteCrew(myCrew)"><Trash2 :size="15" />{{ t('crews.mine.delete') }}</button>
            </div>
            </Transition>

            <!-- Invite -->
            <div v-if="myCrewSeatsLeft > 0" class="crews__invite">
              <PilotPicker :label="t('crews.mine.invite')" :game="game" :exclude-ids="[...crewMemberIds(myCrew), state.user.id]" :disabled="busy" @pick="invite" />
              <p class="ui-faint crews__note">
                {{ nextInviteIsImmediate ? t('crews.mine.inviteNow') : myCrew.status === 'approved' ? t('crews.mine.inviteModeration') : t('crews.mine.inviteAfterApproval') }}
              </p>
            </div>
            <p v-else class="ui-faint crews__note">{{ t('crews.mine.full', { max: maxPilots }) }}</p>
          </template>
        </CrewCard>
      </div>

      <!-- A new crew -->
      <template v-else-if="state.user && registrationOpen">
        <IracingGate v-if="iracingBlock" :reason="iracingBlock" />
        <form v-else class="crews__form" novalidate @submit.prevent="registerCrew">
          <p class="crews__lead">{{ t('crews.form.lead', { max: maxPilots }) }}</p>
          <FormField
            v-slot="{ id, describedBy, invalid }"
            :label="t('crews.form.name')"
            :hint="t('crews.form.nameHint', { max: CREW_NAME_MAX_LENGTH })"
            :error="formNameError"
            :count="normalizeCrewName(form.name).length"
            :max="CREW_NAME_MAX_LENGTH"
            :icon="Users"
            required
          >
            <input :id="id" v-model="form.name" class="ui-input" :maxlength="CREW_NAME_MAX_LENGTH + 8" autocomplete="off" :aria-describedby="describedBy" :aria-invalid="invalid" @blur="formTouched = true" />
          </FormField>
          <div class="crews__row">
            <FormField v-slot="{ id, describedBy }" :label="t('common.car')" :hint="t('racePage.form.carHint')" :icon="Car">
              <select :id="id" v-model="form.car" class="ui-select" :aria-describedby="describedBy">
                <option v-if="!cars.length" value="">TBD</option>
                <option v-for="item in cars" :key="item">{{ item }}</option>
              </select>
            </FormField>
            <FormField v-slot="{ id, describedBy, invalid }" :label="t('crews.form.number')" :hint="t('crews.form.numberHint')" :error="formNumberError" :icon="Hash" required>
              <input :id="id" v-model="form.number" class="ui-input crews__number" inputmode="numeric" maxlength="3" placeholder="001" required :aria-describedby="describedBy" :aria-invalid="invalid" />
            </FormField>
          </div>
          <LiveryField v-if="isAc" v-model="form.livery" />

          <div v-if="maxPilots > 1" class="crews__invite">
            <PilotPicker v-if="formSeatsLeft > 0" :label="t('crews.form.invite')" :game="game" :exclude-ids="[...invitees.map((pilot) => pilot.id), state.user.id]" :disabled="busy" @pick="addInvitee" />
            <TransitionGroup tag="ul" name="ui-list" class="crews__chips">
              <li v-for="pilot in invitees" :key="pilot.id" class="ui-chip">
                {{ crewPilotName(pilot) }}
                <button class="crews__chip-x" type="button" :aria-label="t('crews.form.removeInvitee', { name: crewPilotName(pilot) })" @click="removeInvitee(pilot.id)"><X :size="13" /></button>
              </li>
            </TransitionGroup>
            <p class="ui-faint crews__note">{{ t('crews.form.inviteNote', { left: Math.max(formSeatsLeft, 0) }) }}</p>
          </div>

          <div class="crews__submit">
            <button class="ui-btn ui-btn--primary ui-btn--lg" type="submit" :disabled="busy || !formValid"><Send :size="17" />{{ t('crews.form.submit') }}</button>
          </div>
        </form>
      </template>
      <p v-else-if="state.user && !registrationOpen && !myCrew" class="ui-faint crews__note">{{ t('crews.panel.closed') }}</p>

      <!-- All crews -->
      <div class="crews__block">
        <h3 class="crews__subtitle"><Users :size="16" />{{ t(myCrew ? 'crews.panel.others' : 'crews.panel.list') }}</h3>
        <p v-if="!otherCrews.length" class="ui-faint crews__note">{{ t(myCrew ? 'crews.panel.emptyOthers' : 'crews.panel.empty') }}</p>
        <TransitionGroup tag="div" name="ui-list" class="crews__list">
          <CrewCard
            v-for="crew in otherCrews"
            :key="crew.id"
            :crew="crew"
            :max-pilots="maxPilots"
            :show-status="canManage"
            :removable="canManage"
            :busy="busy"
            @remove="(member) => staffRemove(crew, member)"
          >
            <template v-if="canManage">
              <p v-if="crew.status === 'rejected' && crew.rejection_reason" class="ui-faint crews__note">{{ t('crews.mine.rejected') }} {{ crew.rejection_reason }}</p>
              <Transition name="ui-pop" mode="out-in">
              <form v-if="staffRenameId === crew.id" class="crews__inline" @submit.prevent="saveStaffRename(crew)">
                <FormField v-slot="{ id, invalid }" :label="t('crews.form.name')" :error="staffRenameError" :count="normalizeCrewName(staffRenameValue).length" :max="CREW_NAME_MAX_LENGTH" required>
                  <input :id="id" v-model="staffRenameValue" class="ui-input" :aria-invalid="invalid" />
                </FormField>
                <div class="crews__actions">
                  <button class="ui-btn ui-btn--primary ui-btn--sm" type="submit" :disabled="busy || Boolean(staffRenameError)">{{ t('common.save') }}</button>
                  <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="staffRenameId = null">{{ t('common.cancel') }}</button>
                </div>
              </form>
              <PilotPicker v-else-if="staffAddId === crew.id" :label="t('crews.staff.addPilot')" :game="game" :exclude-ids="crewMemberIds(crew)" :disabled="busy" @pick="(pilot) => staffAdd(crew, pilot)" />
              </Transition>
              <div class="crews__actions">
                <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" :disabled="busy" @click="startStaffRename(crew)"><Pencil :size="15" />{{ t('crews.staff.rename') }}</button>
                <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" :disabled="busy || activeSeats(crew).length >= maxPilots" @click="staffAddId = staffAddId === crew.id ? null : crew.id"><UserPlus :size="15" />{{ t('crews.staff.addPilot') }}</button>
                <RouterLink v-if="crew.status === 'pending'" class="ui-btn ui-btn--ghost ui-btn--sm" to="/moderation/crews"><ShieldCheck :size="15" />{{ t('crews.staff.moderate') }}</RouterLink>
                <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" :disabled="busy" @click="deleteCrew(crew)"><Trash2 :size="15" />{{ t('crews.staff.delete') }}</button>
              </div>
            </template>
          </CrewCard>
        </TransitionGroup>
      </div>

      <!-- Staff: a crew registered by hand -->
      <div v-if="canManage" class="crews__block crews__staff">
        <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :aria-expanded="staffOpen" @click="staffOpen = !staffOpen"><ShieldCheck :size="15" />{{ t('crews.staff.manual') }}</button>
        <Transition name="ui-pop">
        <form v-if="staffOpen" class="crews__form" novalidate @submit.prevent="registerManually">
          <p class="ui-faint crews__note">{{ t('crews.staff.manualNote') }}</p>
          <FormField v-slot="{ id, invalid }" :label="t('crews.form.name')" :error="staffNameError" :count="normalizeCrewName(staffForm.name).length" :max="CREW_NAME_MAX_LENGTH" required>
            <input :id="id" v-model="staffForm.name" class="ui-input" :aria-invalid="invalid" />
          </FormField>
          <div class="crews__row">
            <FormField v-slot="{ id }" :label="t('common.car')" :icon="Car">
              <select :id="id" v-model="staffForm.car" class="ui-select">
                <option v-if="!cars.length" value="">TBD</option>
                <option v-for="item in cars" :key="item">{{ item }}</option>
              </select>
            </FormField>
            <FormField v-slot="{ id, invalid }" :label="t('crews.form.number')" :error="numberError(staffForm.number)" :icon="Hash" required>
              <input :id="id" v-model="staffForm.number" class="ui-input crews__number" inputmode="numeric" maxlength="3" :aria-invalid="invalid" />
            </FormField>
          </div>
          <div class="crews__invite">
            <p v-if="staffCreator" class="crews__lead">{{ t('crews.staff.creator') }}: <b>{{ crewPilotName(staffCreator) }}</b> <button class="ui-link" type="button" @click="staffCreator = null">{{ t('common.clear') }}</button></p>
            <PilotPicker v-else :label="t('crews.staff.creator')" :game="game" :exclude-ids="staffMembers.map((pilot) => pilot.id)" @pick="(pilot) => (staffCreator = pilot)" />
            <PilotPicker v-if="1 + staffMembers.length < maxPilots" :label="t('crews.staff.members')" :game="game" :exclude-ids="[...staffMembers.map((pilot) => pilot.id), staffCreator?.id].filter(Boolean)" @pick="addStaffMember" />
            <TransitionGroup tag="ul" name="ui-list" class="crews__chips">
              <li v-for="pilot in staffMembers" :key="pilot.id" class="ui-chip">
                {{ crewPilotName(pilot) }}
                <button class="crews__chip-x" type="button" :aria-label="t('crews.form.removeInvitee', { name: crewPilotName(pilot) })" @click="staffMembers = staffMembers.filter((item) => item.id !== pilot.id)"><X :size="13" /></button>
              </li>
            </TransitionGroup>
          </div>
          <div class="crews__submit">
            <button class="ui-btn ui-btn--primary" type="submit" :disabled="busy"><ShieldCheck :size="16" />{{ t('crews.staff.manualSubmit') }}</button>
          </div>
        </form>
        </Transition>
      </div>
    </template>
  </section>
</template>

<style scoped>
.crews {
  display: grid;
  gap: 16px;
  scroll-margin-top: calc(var(--header-h) + 16px);
}

.crews__block,
.crews__form,
.crews__inline,
.crews__invite {
  display: grid;
  gap: 12px;
}

.crews__list {
  position: relative;
  display: grid;
  gap: 8px;
}

/* A leaving card is taken out of the flow: keep it at full width while it fades. */
.crews__list > .ui-list-leave-active {
  inset-inline: 0;
}

.crews__subtitle {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 15px;
}

.crews__lead {
  margin: 0;
  color: var(--c-text-2);
  font-size: 14px;
  line-height: 1.5;
}

.crews__note {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
}

.crews__row {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
  gap: 16px;
}

.crews__number {
  font-family: var(--font-mono);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.24em;
}

.crews__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.crews__submit {
  display: flex;
  justify-content: flex-end;
}

.crews__chips:empty {
  display: none;
}

.crews__chips {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.crews__chips .ui-chip {
  gap: 4px;
}

.crews__chip-x {
  display: inline-grid;
  place-items: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.crews__chip-x:hover {
  background: var(--c-line);
}

.crews__staff {
  padding-top: 16px;
  border-top: 1px solid var(--c-line);
}

.crews__staff > .ui-btn {
  justify-self: start;
}

.ui-link {
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
  font: inherit;
}

@media (max-width: 760px) {
  .crews__row {
    grid-template-columns: minmax(0, 1fr);
  }

  .crews__submit .ui-btn {
    flex: 1 1 100%;
  }
}
</style>
