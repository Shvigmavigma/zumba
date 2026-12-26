// Result rows for the race page: race classification, qualification (stored
// manual laps or the raw ACC leaderboard), and display-ready rows for the
// podium and the timing table. Pilots outside the rating are not classified
// (raceClassification.js).
import { computed, watch } from 'vue'
import { formatPilotNumber, formatRating, pilotFirstName, pilotSurname, ratingForGame, teamShortName } from '../../pilotDisplay'
import { inRaceOrder } from '../../carClasses'
import { state } from '../../store'
import { lapsText } from '../../iracing'
import { NO_CLASS, accLineHasActivity, classOutcome, classifiedByClass, classifiedRows, hasClasses, isClassified, isIracingFile, isOutsideClasses, isStewardDq, lapsAnnulled, qualificationOrder } from './raceClassification'
import {
  accDriverName,
  accLineDriver,
  accPlayerId,
  formatDuration,
  isAccMaxTime,
  normalizeAccPlayerId,
  numberLabel,
  personName,
  resultBestLapMs,
  resultFinishMs,
  resultQualificationBestLapMs,
  longTimeLabel,
  timeLabel,
  validTimeMs
} from './raceFormat'

/**
 * @param {object} options
 * @param {import('vue').Ref<object|null>} options.race
 * @param {import('vue').ComputedRef<object[]>} options.participants
 * @param {import('vue').Ref<object[]>} options.penalties
 * @param {import('vue').Ref<object>} options.raceAssets
 * @param {import('vue').Ref<string>} options.resultsTab
 * @param {import('vue').Ref<number|null>} options.resultsClass  the open class of a multiclass race
 * @param {Function} options.t
 */
export function useRaceResults({ race, participants, penalties, raceAssets, resultsTab, resultsClass, t }) {
  const raceRatingGame = computed(() => race.value?.game || 'ACC')

  function participantName(item) {
    return personName(item, `${t('roles.pilot')} ${item.user_id}`)
  }

  function participantSubtitle(item) {
    const number = numberLabel(item)
    return item.nickname ? `${number} - ${item.nickname}` : number
  }

  /** Every stored row, including pilots outside the rating: used to match ACC lines to pilots. */
  const storedRows = computed(() => {
    if (Array.isArray(race.value?.results)) return race.value.results
    return race.value?.results?.rows || []
  })

  const isIracing = computed(() => isIracingFile(race.value?.results))
  /** Places are counted within classes: an iRacing file or a multiclass Assetto Corsa race. */
  const byClass = computed(() => hasClasses(race.value?.results))
  const resultRows = computed(() => (byClass.value ? classifiedByClass : classifiedRows)(storedRows.value, participants.value))

  /** The classes of a multiclass race, each with its cars and strength of field; empty when there is one. */
  const resultClasses = computed(() => {
    if (!byClass.value) return []
    const classes = [
      ...inRaceOrder(race.value, race.value.results.classes).map((item) => ({ id: item.class_id, name: item.class_name, rows: resultRows.value.filter((row) => row.class_id === item.class_id) })),
      { id: NO_CLASS, name: t('carField.noClass'), rows: resultRows.value.filter(isOutsideClasses) }
    ]
      .filter((item) => item.rows.length)
    return classes.length > 1 ? classes : []
  })
  const classTabs = computed(() => resultClasses.value.map((item) => ({ value: item.id, label: item.name, count: item.rows.length })))
  const classSof = computed(() => race.value?.results?.rating?.classes?.find((item) => item.class_id === resultsClass.value)?.sof ?? null)
  watch(resultClasses, (classes) => {
    if (!classes.some((item) => item.id === resultsClass.value)) resultsClass.value = classes[0]?.id ?? null
  }, { immediate: true })

  /** The rows of the open class. Pilots who did not take part have none and stand after the last one. */
  function rowsOfClass(rows) {
    if (!resultClasses.value.length) return rows
    const isLast = resultClasses.value.filter((item) => item.id !== NO_CLASS).at(-1)?.id === resultsClass.value
    if (resultsClass.value === NO_CLASS) return rows.filter(isOutsideClasses)
    return rows.filter((row) => row.class_id === resultsClass.value || (isLast && row.status === 'missing'))
  }

  /** A crew's row stands for its drivers wherever pilots are listed (penalties, fan vote). */
  const pilotRows = computed(() => resultRows.value.flatMap((row) => (isCrewRow(row)
    ? (row.drivers || []).filter((driver) => driver.user_id).map((driver) => ({ ...driver, race_number: row.race_number, car_model: row.car_model }))
    : [row])))

  const resultParticipants = computed(() => {
    const seen = new Set()
    return pilotRows.value
      .filter((row) => row.user_id && !seen.has(row.user_id) && seen.add(row.user_id))
      .map((row) => {
        const participant = participants.value.find((item) => item.user_id === row.user_id)
        return {
          user_id: row.user_id,
          login: row.login || participant?.login,
          nickname: row.nickname || participant?.nickname,
          first_name: row.first_name || participant?.first_name || '',
          last_name: row.last_name || participant?.last_name || '',
          pilot_number: row.pilot_number ?? row.race_number ?? participant?.pilot_number,
          avatar_color: row.avatar_color || participant?.avatar_color || '#2563eb',
          avatar_url: row.avatar_url || participant?.avatar_url || '',
          rating: row.rating ?? participant?.rating,
          game_ratings: row.game_ratings || participant?.game_ratings,
          exclude_from_rer: participant?.exclude_from_rer ?? row.exclude_from_rer ?? false,
          sr: row.sr ?? participant?.sr,
          car_model: row.car_model ?? participant?.car_model,
          team_id: row.team_id || participant?.team_id,
          team_name: row.team_name || participant?.team_name,
          team_abbreviation: row.team_abbreviation || participant?.team_abbreviation,
          country: row.country || participant?.country,
          pilot_roles: row.pilot_roles || participant?.pilot_roles || []
        }
      })
  })

  const penaltyParticipants = computed(() => (resultParticipants.value.length ? resultParticipants.value : participants.value))

  const raceRowsByPlayer = computed(() => {
    const rows = new Map()
    storedRows.value.forEach((row) => {
      const key = normalizeAccPlayerId(row.player_id)
      if (key) rows.set(key, row)
    })
    return rows
  })

  const raceRowsByNumber = computed(() => {
    const rows = new Map()
    storedRows.value.forEach((row) => {
      const key = Number(row.race_number)
      if (Number.isFinite(key)) rows.set(key, row)
    })
    return rows
  })

  function manualQualificationRows(results = resultRows.value) {
    const rows = qualificationOrder(results)
      // Renumbered: a pilot outside the rating may have left a hole in the stored order.
      .map((row, index) => ({ ...row, position: index + 1, best_lap_ms: row.qualification_best_lap_ms, source: 'qualification' }))
    const leaderLap = rows[0]?.best_lap_ms
    return rows.map((row) => ({ ...row, gap_ms: Number(row.best_lap_ms) - Number(leaderLap) }))
  }

  function accQualificationRow(line, index) {
    const driver = accLineDriver(line)
    const normalized = normalizeAccPlayerId(accPlayerId(driver.playerId || driver.playerID))
    // Steam/player IDs are intentionally redacted from the browser response.
    // ACC race numbers provide the safe fallback link to the stored result.
    const raceNumber = Number(line.car?.raceNumber)
    const raceRow = raceRowsByPlayer.value.get(normalized) || raceRowsByNumber.value.get(raceNumber)
    const participant = raceRow?.user_id
      ? participants.value.find((item) => item.user_id === raceRow.user_id)
      : participants.value.find((item) => Number(item.pilot_number) === raceNumber)
    const timing = line.timing || {}
    return {
      position: index + 1,
      user_id: participant?.user_id || raceRow?.user_id || null,
      login: participant?.login || raceRow?.login || null,
      nickname: participant?.nickname || raceRow?.nickname || null,
      avatar_color: participant?.avatar_color || raceRow?.avatar_color || '#2563eb',
      avatar_url: participant?.avatar_url || raceRow?.avatar_url || '',
      rating: participant?.rating ?? raceRow?.rating,
      exclude_from_rer: participant?.exclude_from_rer ?? raceRow?.exclude_from_rer ?? false,
      sr: participant?.sr ?? raceRow?.sr,
      team_id: participant?.team_id || raceRow?.team_id,
      team_name: participant?.team_name || raceRow?.team_name,
      team_abbreviation: participant?.team_abbreviation || raceRow?.team_abbreviation,
      driver_name: accDriverName(driver),
      player_id: null,
      race_number: line.car?.raceNumber ?? raceRow?.race_number ?? null,
      car_model: line.car?.carModel ?? line.carModel ?? line.forcedCarModel ?? raceRow?.car_model ?? null,
      lap_count: timing.lapCount ?? null,
      best_lap_ms: timing.bestLap,
      source: 'qualification'
    }
  }

  const qualificationRows = computed(() => {
    const lines = race.value?.results?.qualification?.raw?.sessionResult?.leaderBoardLines
    if (resultClasses.value.length) return resultClasses.value.flatMap((item) => manualQualificationRows(item.rows))
    if (!Array.isArray(lines)) return manualQualificationRows()
    const mapped = classifiedRows(lines.filter(accLineHasActivity).map(accQualificationRow), participants.value)
    const leaderLap = mapped.find((row) => Number.isFinite(Number(row.best_lap_ms)))?.best_lap_ms
    return mapped.map((row) => ({
      ...row,
      gap_ms: Number.isFinite(Number(row.best_lap_ms)) && Number.isFinite(Number(leaderLap)) ? Number(row.best_lap_ms) - Number(leaderLap) : null
    }))
  })

  const activeResultRows = computed(() => rowsOfClass(resultsTab.value === 'qualification' ? qualificationRows.value : resultRows.value))

  const resultTabOptions = computed(() => [
    { value: 'race', label: t('raceDetails.raceResultsTab'), count: resultRows.value.length },
    // LMU sends one combined result: there is no separate qualification to show.
    ...(qualificationRows.value.length && race.value?.game !== 'LMU' ? [{ value: 'qualification', label: t('raceDetails.qualificationResultsTab'), count: qualificationRows.value.length }] : [])
  ])

  // Keep the open tab one that exists; when only qualification is in so far,
  // open it instead of an empty race tab.
  watch([resultTabOptions, resultRows], ([options, rows]) => {
    const hasQualification = options.some((option) => option.value === 'qualification')
    if (!rows.length && hasQualification) resultsTab.value = 'qualification'
    else if (!options.some((option) => option.value === resultsTab.value)) resultsTab.value = 'race'
  }, { immediate: true })

  /** Everyone who registered or appears in the results (fan vote candidates, name lookups). */
  const knownPilots = computed(() => {
    const candidates = new Map()
    for (const item of participants.value) {
      const id = Number(item.user_id)
      if (Number.isInteger(id) && id > 0) candidates.set(id, item)
    }
    for (const item of resultParticipants.value) {
      const id = Number(item.user_id)
      if (Number.isInteger(id) && id > 0 && !candidates.has(id)) candidates.set(id, item)
    }
    return [...candidates.values()]
  })

  /** Drivers whom their class gives no rating are no fan vote candidates either. */
  const voteCandidates = computed(() => {
    if (!byClass.value) return knownPilots.value
    const unrated = new Set(storedRows.value.flatMap((row) => [row, ...(row.drivers || [])]
      .filter((item) => row.unrated_reason || item.unrated_reason)
      .map((item) => Number(item.user_id))))
    return knownPilots.value.filter((pilot) => !unrated.has(Number(pilot.user_id)))
  })

  function participantById(userId) {
    return knownPilots.value.find((item) => item.user_id === userId)
  }

  function resultIsDidNotFinish(row, value) {
    return Boolean(race.value?.game === 'ACC' && (isAccMaxTime(value) || row?.status === 'missing' || row?.status === 'dnf'))
  }

  function resultTimeLabel(row, value) {
    if (resultIsDidNotFinish(row, value)) return t('raceDetails.didNotFinish')
    return timeLabel(value)
  }

  function isCrewRow(row) {
    // A car of an iRacing crew race stays a crew even when the site does not know it.
    if (race.value?.results?.format === 'iracing_crew') return true
    return row?.crew_id !== null && row?.crew_id !== undefined && Array.isArray(row?.drivers)
  }

  /** The drivers of a crew row with their face and the rating each got for the crew's place. */
  function crewDrivers(row) {
    return (row.drivers || []).map((driver, index) => {
      const participant = participantById(driver.user_id)
      const delta = driver.rating_delta === undefined || driver.rating_delta === null ? NaN : Number(driver.rating_delta)
      const rounded = Math.round(delta)
      return {
        key: driver.user_id || driver.player_id || index,
        pilotId: resultPilotId(driver),
        name: personName(driver, driver.driver_name || `${t('roles.pilot')} ${driver.user_id || ''}`.trim()),
        avatar: participant?.avatar_url || driver.avatar_url || '',
        color: participant?.avatar_color || driver.avatar_color || '#2563eb',
        delta: Number.isFinite(delta) ? `${rounded > 0 ? '+' : ''}${rounded}` : '',
        deltaTone: delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat',
        ...(isIracing.value ? {
          laps: lapsText(t, state.locale, Number(driver.laps) || 0),
          bestLap: timeLabel(driver.best_lap_ms),
          // A whole car outside the rating says so once, by its name.
          unrated: row.unrated_reason ? '' : unratedLabel(driver)
        } : {})
      }
    })
  }

  function resultPilotName(row) {
    if (isCrewRow(row)) return row.crew_name || row.driver_name || `#${formatPilotNumber(row.race_number)}`
    const participant = participantById(row.user_id)
    if (participant) return participantName(participant)
    return row.driver_name || row.nickname || row.login || `${t('roles.pilot')} ${row.user_id || ''}`.trim()
  }

  function unratedLabel(item) {
    return item.unrated_reason ? t('iracing.results.unrated', { reason: t(`iracing.results.reasons.${item.unrated_reason}`) }) : ''
  }

  function resultPilotSubtitle(row) {
    // iRacing files carry no numbers of the site: they come from the entry, if there is one.
    if (isIracing.value) {
      const entry = isCrewRow(row) ? race.value.crew_entries?.find((crew) => crew.id === row.crew_id) : participantById(row.user_id)
      const number = row.race_number ?? entry?.race_number ?? entry?.pilot_number
      return number === null || number === undefined ? '' : `#${formatPilotNumber(number)}`
    }
    if (isCrewRow(row)) return `#${formatPilotNumber(row.race_number)}`
    const participant = participantById(row.user_id)
    if (participant) return participantSubtitle(participant)
    const number = row.race_number ?? row.pilot_number
    if (number !== null && number !== undefined) return `#${formatPilotNumber(number)}`
    return row.player_id || '-'
  }

  function resultPilotRatingValue(row) {
    if (isCrewRow(row)) return null
    const participant = participantById(row.user_id)
    return row.rating_new ?? ratingForGame(participant, raceRatingGame.value) ?? ratingForGame(row, raceRatingGame.value)
  }

  function resultPilotId(row) {
    const userId = Number(row?.user_id)
    return Number.isInteger(userId) && userId > 0 ? userId : null
  }

  function carModelLabel(value) {
    if (value === null || value === undefined || value === '') return t('common.none')
    if (race.value?.game !== 'ACC') return String(value)
    const numericId = Number(value)
    if (!Number.isInteger(numericId)) return String(value)
    const mapping = raceAssets.value.car_model_ids || {}
    return Object.entries(mapping).find(([, id]) => Number(id) === numericId)?.[0] || String(value)
  }

  function ratingDelta(row) {
    // A crew's drivers each get their own change: it is shown by their names.
    if (isCrewRow(row)) return { label: '-', tone: 'flat' }
    if (byClass.value && (row.unrated_reason || !isClassified(row)) && !Number(row.rating_delta)) return { label: '-', tone: 'flat' }
    const delta = Number(row.rating_delta ?? 0)
    if (!Number.isFinite(delta)) return { label: '-', tone: 'flat' }
    const rounded = Math.round(delta)
    return { label: `${rounded > 0 ? '+' : ''}${rounded}`, tone: delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat' }
  }

  function resultGap(row) {
    if (resultIsDidNotFinish(row, resultFinishMs(row))) return t('raceDetails.didNotFinish')
    if (row.gap_ms === 0) return t('raceDetails.leaderGap')
    const gap = validTimeMs(row.gap_ms)
    return gap === null ? '-' : `+${formatDuration(gap)}`
  }

  /** Fastest valid lap among the given rows (purple sector, broadcast style). */
  function fastestLapOf(rows) {
    return rows.reduce((best, row) => {
      const lap = lapsAnnulled(row) ? null : validTimeMs(resultBestLapMs(row))
      return lap !== null && (best === null || lap < best) ? lap : best
    }, null)
  }

  /** iRacing gives only gaps: most race times are worked out from the average lap, and say so. */
  function iracingTime(row, value) {
    return row.time_estimated && validTimeMs(value) ? `≈ ${longTimeLabel(value)}` : longTimeLabel(value)
  }

  const dqView = { finish: '-', adjusted: 'DQ', mainTime: 'DQ', gap: '-', isDnf: true, offPodium: true }

  /**
   * What differs in a row of results with classes: gaps in laps, DQ and cars of no class.
   * iRacing times are estimates, so there a lapped car shows laps instead of a time;
   * the car stands by the name.
   */
  function classView(row) {
    if (!byClass.value) return isStewardDq(row) && resultsTab.value !== 'qualification' ? dqView : {}
    const outcome = classOutcome(row)
    const view = { unrated: unratedLabel(row), offPodium: isOutsideClasses(row) }
    if (isIracing.value) Object.assign(view, { carNote: row.car_model || '', isGuest: !isCrewRow(row) && !resultPilotId(row), hasStints: isCrewRow(row) && outcome !== 'missing' })
    if (resultsTab.value === 'qualification') return view
    if (outcome !== 'classified') {
      if (outcome === 'dq') return { ...view, ...dqView }
      const label = t(`iracing.results.${outcome}`)
      return { ...view, finish: '-', adjusted: label, mainTime: label, gap: '-', isDnf: true, offPodium: true }
    }
    const lapsGap = row.laps_down > 0 ? { gap: `+${lapsText(t, state.locale, row.laps_down)}` } : {}
    if (!isIracing.value) return { ...view, ...lapsGap }
    if (row.laps_down > 0) {
      const laps = lapsText(t, state.locale, row.lap_count)
      return { ...view, ...lapsGap, finish: '-', adjusted: laps, mainTime: laps }
    }
    return { ...view, finish: iracingTime(row, row.finish_ms), adjusted: iracingTime(row, resultFinishMs(row)), mainTime: iracingTime(row, resultFinishMs(row)) }
  }

  function viewRow(row, index, fastestMs) {
    const participant = participantById(row.user_id)
    const delta = ratingDelta(row)
    const timePenaltyMs = Number(row.time_penalty_ms || 0)
    const srPenalty = Number(row.sr_penalty || 0)
    const bestLapMs = lapsAnnulled(row) ? null : validTimeMs(resultBestLapMs(row))
    const bestLap = resultTimeLabel(row, resultBestLapMs(row))
    const finish = resultTimeLabel(row, resultFinishMs(row))
    return {
      key: `${resultsTab.value}-${row.user_id || row.player_id || row.raw_position}-${row.position}-${index}`,
      raw: row,
      position: row.position || '-',
      place: Number(row.position),
      pilotId: resultPilotId(row),
      name: resultPilotName(row),
      subtitle: resultPilotSubtitle(row),
      avatar: participant?.avatar_url || row.avatar_url || '',
      color: participant?.avatar_color || row.avatar_color || '#2563eb',
      roles: participant?.pilot_roles || row.pilot_roles || participants.value.find((item) => item.user_id === row.user_id)?.pilot_roles || [],
      ratingValue: resultPilotRatingValue(row),
      rating: isCrewRow(row) ? '-' : formatRating(resultPilotRatingValue(row)),
      team: teamShortName(participant?.team_name || row.team_name, participant?.team_abbreviation || row.team_abbreviation),
      teamId: participant?.team_id || row.team_id || null,
      laps: row.lap_count ?? '-',
      car: carModelLabel(row.car_model),
      bestLap,
      isFastest: bestLapMs !== null && bestLapMs === fastestMs,
      lapsAnnulled: lapsAnnulled(row),
      qualiLap: resultTimeLabel(row, resultQualificationBestLapMs(row)),
      hasQualiLap: validTimeMs(resultQualificationBestLapMs(row)) !== null,
      finish,
      mainTime: resultsTab.value === 'qualification' ? bestLap : finish,
      hasTimePenalty: timePenaltyMs > 0,
      timePenalty: timePenaltyMs > 0 ? `+${formatDuration(timePenaltyMs)}` : '-',
      hasSrPenalty: srPenalty > 0,
      srPenalty: srPenalty > 0 ? `-${srPenalty.toFixed(1)} SR` : '-',
      adjusted: resultTimeLabel(row, row.adjusted_finish_ms ?? row.finish_ms),
      delta: delta.label,
      deltaTone: delta.tone,
      gap: resultGap(row),
      isDnf: resultIsDidNotFinish(row, resultFinishMs(row)),
      isMe: Boolean(state.user) && (Number(row.user_id) === Number(state.user.id) || (isCrewRow(row) && row.drivers?.some((driver) => Number(driver.user_id) === Number(state.user.id)))),
      isCrew: isCrewRow(row),
      drivers: isCrewRow(row) ? crewDrivers(row) : [],
      ...classView(row)
    }
  }

  const resultView = computed(() => {
    const fastestMs = fastestLapOf(activeResultRows.value)
    return activeResultRows.value.map((row, index) => viewRow(row, index, fastestMs))
  })

  function winnerOf(row) {
    return {
      name: resultPilotName(row),
      firstName: pilotFirstName(resultPilotName(row), participantById(row.user_id), row),
      surname: pilotSurname(resultPilotName(row), participantById(row.user_id), row),
      time: isIracing.value ? iracingTime(row, resultFinishMs(row)) : resultTimeLabel(row, resultFinishMs(row)),
      pilotId: resultPilotId(row)
    }
  }

  /** Winner and fastest lap of the race classification, for the hero. */
  const raceSummary = computed(() => {
    const rows = resultRows.value
    if (!rows.length) return { winner: null, winners: [], fastest: null, finishers: 0 }
    const first = rows.find((row) => Number(row.position) === 1) || rows[0]
    const classes = resultClasses.value.filter((item) => item.id !== NO_CLASS)
    const fastestMs = fastestLapOf(rows)
    const fastestRow = fastestMs === null ? null : rows.find((row) => !lapsAnnulled(row) && validTimeMs(resultBestLapMs(row)) === fastestMs)
    return {
      // Results with classes where nobody was classified have no winner.
      winner: isStewardDq(first) || (byClass.value && !isClassified(first)) ? null : winnerOf(first),
      /** The winner of every class of a multiclass race. */
      winners: (classes.length > 1 ? classes : [])
        .filter((item) => isClassified(item.rows[0]))
        .map((item) => ({ className: item.name, ...winnerOf(item.rows[0]) })),
      fastest: fastestRow ? { name: resultPilotName(fastestRow), time: formatDuration(fastestMs), pilotId: resultPilotId(fastestRow) } : null,
      finishers: rows.filter((row) => (byClass.value ? classOutcome(row) === 'classified' : !isStewardDq(row) && !resultIsDidNotFinish(row, resultFinishMs(row)))).length
    }
  })

  function resultPenaltyId(row) {
    const targetId = Number(row.user_id)
    if (!Number.isFinite(targetId)) return null
    return penalties.value.find((penalty) => Number(penalty.target_id) === targetId && penalty.status !== 'canceled')?.id || null
  }

  return {
    raceRatingGame,
    participantName,
    participantSubtitle,
    resultRows,
    resultParticipants,
    penaltyParticipants,
    qualificationRows,
    activeResultRows,
    resultTabOptions,
    voteCandidates,
    classTabs,
    classSof,
    resultView,
    raceSummary,
    resultPenaltyId
  }
}
