// Copy for date inputs read in the pilot's chosen time zone (ui/ZonedTimeNote.vue).
export default {
  ru: {
    formTime: {
      zone: 'Время указывается в поясе {zone}',
      gap: 'Такого времени нет: в этот день часы переводятся вперёд. Выберите другое время.',
      ambiguous: 'Это время наступает дважды из-за перевода часов. Выберите, какое имеется в виду.',
      first: 'Первое, {offset}',
      second: 'Второе, {offset}'
    },
    raceEdit: {
      sessionTimesZone: 'Время сессий указывается по Москве (МСК); пилоты видят его в своём поясе.'
    }
  },
  en: {
    formTime: {
      zone: 'Times are in {zone}',
      gap: 'This time does not exist: clocks move forward that day. Pick another time.',
      ambiguous: 'This time happens twice because clocks move back. Pick which one you mean.',
      first: 'First, {offset}',
      second: 'Second, {offset}'
    },
    raceEdit: {
      sessionTimesZone: 'Session times are entered in Moscow time (MSK); pilots see them in their own zone.'
    }
  }
}
