export default {
  ru: {
    titlesMethod: 'Титул даём по первому подходящему правилу. За один или два старта — «Искра скорости». Дальше по порядку идут два поула, две победы, отыгрыш десяти мест от квалификации до финиша, три подиума, десять стартов, больше половины стартов с 19:00 по Москве. Каждый порог включительный. Остальным участникам с тремя и более стартами присваиваем титул «Пилот лиги».',
    home: 'На главную', league: 'Итоги лиги', personal: 'Итоги пилота',
    search: 'Найти пилота по имени или номеру', empty: 'Пилот не найден. Попробуйте другое имя или номер.',
    leaders: 'Лидеры сезона', records: 'Рекорды лиги', largest: 'Самая массовая гонка', popular: 'Популярная трасса',
    close: 'Фотофиниши', seconds: 'с', pilots: 'Пилоты', races: 'Гонки', laps: 'Круги', km: 'Километры',
    wins: 'Победы', podiums: 'Подиумы', starts: 'Старты', pilot: 'Пилот', all: 'Все пилоты', fewer: 'Свернуть',
    rules: 'Как считаем итоги', method: 'Учитываем завершённые гонки за календарный год по Москве. Для старта нужен хотя бы один пройденный круг. В таблице выше тот, у кого больше побед, затем подиумов и стартов. При равенстве показателей сортируем по ID. В фотофинишах сравниваем соседей на одном круге с учётом штрафов.',
    prev: 'Назад', next: 'Дальше', restart: 'Сначала', slide: 'Слайд', download: 'Скачать карточку', saving: 'Сохраняем…',
    saveFail: 'Не удалось создать PNG. Попробуйте ещё раз.', retry: 'Повторить', loading: 'Загружаем итоги…',
    missing: 'Итоги пока недоступны', error: 'Не удалось загрузить итоги',
    distance: 'Сезон в цифрах', estimate: 'Пробег рассчитан по примерной длине круга.',
    favorites: 'Трасса и машина', track: 'Трасса', car: 'Машина', best: 'Лучший финиш',
    grid: 'В квалификации', rival: 'Главный соперник', meetings: 'Совместных финишей', score: 'Личный счёт',
    trend: 'Рейтинг RER', open: 'Смотреть сезон', raced: 'Гонки за сезон', kmAbout: 'Километры, примерно', favoriteTrack: 'Любимая трасса', favoriteCar: 'Любимая машина', peakRating: 'Пик рейтинга RER',
    peak: 'Пик сезона', start: 'В начале', end: 'В конце', title: 'Титул сезона',
    titles: { spark: 'Искра скорости', pole: 'Король поулов', winner: 'Охотник за победами', comeback: 'Мастер камбэков', podium: 'Завсегдатай подиума', endurance: 'Марафонец', night: 'Ночной волк', racer: 'Пилот лиги' },
    reasons: {
      spark: 'За один или два старта в лиге. Каждый круг в зачёте!',
      pole: 'Поулов за сезон — {n}.',
      winner: 'Побед за сезон — {n}.',
      comeback: 'Отыграно позиций относительно квалификации — {n}.',
      podium: 'Финишей в первой тройке — {n}.',
      endurance: 'Стартов за сезон — {n}.',
      night: 'Вечерних стартов с 19:00 по Москве — {n} из {total}.',
      racer: 'За три и более старта в лиге. В этом сезоне их было {n}.'
    },
    rule: 'Правило титула: {text}.',
    thresholds: {
      pole: 'от двух поулов за сезон', winner: 'от двух побед за сезон', comeback: 'от десяти отыгранных мест за гонку',
      podium: 'от трёх подиумов за сезон', endurance: 'от десяти стартов за сезон', night: 'больше половины стартов вечером'
    }
  },
  en: {
    titlesMethod: 'The first matching rule wins. One or two starts earn Spark of speed. Then we check, in order, at least two poles, two wins, ten places gained from qualifying in one race, three podiums, ten starts, or more than half of all starts at 19:00 or later Moscow time. Other drivers with three or more starts earn League racer.',
    home: 'Home', league: 'League recap', personal: 'Driver recap',
    search: 'Find a driver by name or number', empty: 'No driver found. Try another name or number.',
    leaders: 'Season leaders', records: 'League records', largest: 'Biggest grid', popular: 'Most popular track',
    close: 'Photo finishes', seconds: 's', pilots: 'Drivers', races: 'Races', laps: 'Laps', km: 'Kilometres',
    wins: 'Wins', podiums: 'Podiums', starts: 'Starts', pilot: 'Driver', all: 'All drivers', fewer: 'Show less',
    rules: 'How we count', method: 'We count finished races in the calendar year in Moscow time. A start requires at least one completed lap. Drivers are sorted by wins, podiums, starts and then ID. Photo finishes compare consecutive positions on the same lap after penalties.',
    prev: 'Previous', next: 'Next', restart: 'Restart', slide: 'Slide', download: 'Download card', saving: 'Saving…',
    saveFail: 'Could not create PNG. Try again.', retry: 'Try again', loading: 'Loading recap…',
    missing: 'Recap unavailable', error: 'Could not load recap',
    distance: 'Season in numbers', estimate: 'Distance uses approximate circuit lengths.',
    favorites: 'Track and car', track: 'Track', car: 'Car', best: 'Best finish',
    grid: 'Qualifying', rival: 'Top rival', meetings: 'Shared finishes', score: 'Head to head',
    trend: 'RER rating', open: 'See the season', raced: 'Races this season', kmAbout: 'Kilometres, approx.', favoriteTrack: 'Favourite track', favoriteCar: 'Favourite car', peakRating: 'Peak RER rating',
    peak: 'Season peak', start: 'Start', end: 'End', title: 'Season title',
    titles: { spark: 'Spark of speed', pole: 'Pole king', winner: 'Victory hunter', comeback: 'Comeback master', podium: 'Podium regular', endurance: 'Endurance ace', night: 'Night owl', racer: 'League racer' },
    reasons: {
      spark: 'For one or two league starts. Every lap counts!',
      pole: '{n} pole positions.',
      winner: '{n} wins.',
      comeback: '{n} places gained from qualifying.',
      podium: '{n} podiums.',
      endurance: '{n} starts.',
      night: '{n} out of {total} starts at 19:00 or later Moscow time.',
      racer: 'For at least three league starts. This season you had {n}.'
    },
    rule: 'Title rule: {text}.',
    thresholds: {
      pole: 'two or more poles', winner: 'two or more wins', comeback: 'ten or more places gained in one race',
      podium: 'three or more podiums', endurance: 'ten or more starts', night: 'more than half of starts in the evening'
    }
  }
}
