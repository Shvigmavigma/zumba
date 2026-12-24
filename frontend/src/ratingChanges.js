// The rating fields an administrator really edited. The user list can be older
// than the last recalculation, and the server keeps every changed value as a
// manual adjustment, so untouched ones are not sent.
export function changedRatings(form, opened) {
  const changes = {}
  if (Number(form.sr) !== Number(opened.sr)) changes.sr = Number(form.sr)
  const gameRatings = Object.entries(form.game_ratings || {})
    .filter(([game, rating]) => Number(rating) !== Number(opened.game_ratings?.[game]))
    .map(([game, rating]) => [game, Number(rating)])
  if (gameRatings.length) changes.game_ratings = Object.fromEntries(gameRatings)
  return changes
}
