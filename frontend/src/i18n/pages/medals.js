// Copy for medals: the profile's display case and the admin section
// (see src/medals).
export default {
  ru: {
    medals: {
      names: {
        f4_s2_champion: 'Чемпион F4 · Сезон 2',
        nascar_champion: 'Чемпион NASCAR',
        acc_s1_champion: 'Чемпион ACC · Сезон 1',
        acc_s2_champion: 'Чемпион ACC · Сезон 2'
      },
      shelf: {
        title: 'Медали',
        awarded: 'Выдана {date}',
        emptyTitle: 'Медалей пока нет',
        emptyHint: 'Их выдают за титулы в чемпионатах лиги.',
        emptyOwn: 'Их выдают за титулы в чемпионатах лиги: выиграйте сезон, и медаль появится здесь.'
      },
      admin: {
        title: 'Медали',
        hint: 'Медаль появляется в профиле пилота. Каждую медаль пилот может получить один раз.',
        medal: 'Медаль',
        pilot: 'Пилот',
        pilotPlaceholder: 'Ник, имя или номер',
        searching: 'Ищем…',
        noMatches: 'Никого не нашли',
        change: 'Другой пилот',
        award: 'Выдать медаль',
        awarded: 'Медаль выдана',
        already: 'Уже есть',
        listTitle: 'Выданные медали',
        listEmpty: 'Пока никому не выдано.',
        revoke: 'Забрать',
        revokeConfirm: 'Забрать медаль «{medal}» у {pilot}?'
      }
    }
  },
  en: {
    medals: {
      names: {
        f4_s2_champion: 'F4 Champion · Season 2',
        nascar_champion: 'NASCAR Champion',
        acc_s1_champion: 'ACC Champion · Season 1',
        acc_s2_champion: 'ACC Champion · Season 2'
      },
      shelf: {
        title: 'Medals',
        awarded: 'Awarded {date}',
        emptyTitle: 'No medals yet',
        emptyHint: 'They are awarded for titles in the league’s championships.',
        emptyOwn: 'They are awarded for titles in the league’s championships: win a season and a medal will show here.'
      },
      admin: {
        title: 'Medals',
        hint: 'The medal shows on the pilot’s profile. A pilot can hold each medal once.',
        medal: 'Medal',
        pilot: 'Pilot',
        pilotPlaceholder: 'Nickname, name or number',
        searching: 'Searching…',
        noMatches: 'Nobody found',
        change: 'Another pilot',
        award: 'Award medal',
        awarded: 'Medal awarded',
        already: 'Already holds it',
        listTitle: 'Awarded medals',
        listEmpty: 'None awarded yet.',
        revoke: 'Revoke',
        revokeConfirm: 'Revoke the “{medal}” medal from {pilot}?'
      }
    }
  }
}
