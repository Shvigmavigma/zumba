// Apply the saved theme before the first paint so the page never flashes.
// Loaded as a classic blocking script from index.html (inline scripts are blocked by the CSP).
try {
  var savedTheme = localStorage.getItem('theme')
  document.documentElement.dataset.theme = savedTheme === 'light' ? 'light' : 'dark'
} catch (error) {
  document.documentElement.dataset.theme = 'dark'
}
// The winter dress and its palette as last seen (src/winter/season.js), so a
// red winter page does not open blue and turn red a moment later.
try {
  if (localStorage.getItem('seasonWinter') === '1') {
    document.documentElement.dataset.season = 'winter'
    var savedPalette = localStorage.getItem('seasonPalette')
    if (savedPalette === 'red' || savedPalette === 'xmas') document.documentElement.dataset.palette = savedPalette
  }
} catch (error) {
  // No storage: the page dresses itself once the setting arrives.
}
