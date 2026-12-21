import medalCopy from '../../i18n/pages/medals'

/** Medal names for a slide: «Чемпион F4 · Сезон 2» becomes a headline and a line under it. */
export const honours = (codes, locale) => codes.map(code => {
  const [name, detail] = medalCopy[locale].medals.names[code].split(' · ')
  return { code, name, detail }
})
