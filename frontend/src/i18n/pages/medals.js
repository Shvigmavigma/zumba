// Copy for medals: the profile's display case and the admin section
// (see src/medals).
export default {
  ru: {
    medals: {
      names: {
        f4_s2_champion: 'Чемпион F4 · Сезон 2',
        nascar_champion: 'Чемпион NASCAR',
        acc_s1_champion: 'Чемпион ACC · Сезон 1',
        acc_s2_champion: 'Чемпион ACC · Сезон 2',
        spa_4h_2026_winner: 'Победитель SPA 4H · 2026',
        le_mans_2_4h_winner: 'Победитель «2,4 часа Ле-Мана»'
      },
      shelf: {
        title: 'Медали',
        awarded: 'Выдана {date}',
        emptyTitle: 'Медалей пока нет',
        emptyHint: 'Их выдают за титулы в чемпионатах и победы в особых гонках лиги.',
        emptyOwn: 'Их выдают за титулы в чемпионатах и победы в особых гонках лиги: выиграйте, и медаль появится здесь.'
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
        acc_s2_champion: 'ACC Champion · Season 2',
        spa_4h_2026_winner: 'SPA 4H Winner · 2026',
        le_mans_2_4h_winner: '2.4 Hours of Le Mans Winner'
      },
      shelf: {
        title: 'Medals',
        awarded: 'Awarded {date}',
        emptyTitle: 'No medals yet',
        emptyHint: 'They are awarded for championship titles and for winning the league’s special races.',
        emptyOwn: 'They are awarded for championship titles and for winning the league’s special races: win one and a medal will show here.'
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
