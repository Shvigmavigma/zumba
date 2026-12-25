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
// The browser's bar wears the page's background from the start (--c-bg in
// src/design/tokens.css; src/shell/themeColor.js keeps it in step afterwards).
try {
  var root = document.documentElement
  var warm = root.dataset.season === 'winter' && !!root.dataset.palette
  var barColor = root.dataset.theme === 'light' ? (warm ? '#f7f1f2' : '#eef1f7') : (warm ? '#060406' : '#04060b')
  var themeColorMeta = document.querySelector('meta[name="theme-color"]')
  if (themeColorMeta) themeColorMeta.setAttribute('content', barColor)
} catch (error) {
  // The static colour in index.html stays.
}
// The web fonts. A stylesheet added by a script does not block the first paint:
// until it comes, the matched fallbacks from src/design/base.css show the text.
var fonts = document.createElement('link')
fonts.rel = 'stylesheet'
fonts.href = 'https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Onest:wght@400;500;600;700;800&family=Unbounded:wght@300;500;600;700;800;900&display=swap'
document.head.appendChild(fonts)
