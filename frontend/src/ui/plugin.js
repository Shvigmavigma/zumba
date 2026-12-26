import { vReveal, vSplit } from './motion/reveal'
import { vMagnet, vSpark, vSpotlight, vTilt } from './motion/pointer'
import { vTrackArt } from './motion/trackArt'
import { vFlow } from './motion/flow'
import { vGlideHeight } from './motion/height'
import { vDialog } from './dialog'

/**
 * Registers the BMRL motion directives globally:
 * v-reveal, v-split, v-spotlight, v-tilt, v-magnet, v-spark, v-track-art,
 * v-glide-height, v-flow, and v-dialog (focus and Escape of a dialog).
 * @param {import('vue').App} app
 */
export function installUi(app) {
  app.directive('reveal', vReveal)
  app.directive('split', vSplit)
  app.directive('spotlight', vSpotlight)
  app.directive('tilt', vTilt)
  app.directive('magnet', vMagnet)
  app.directive('spark', vSpark)
  app.directive('track-art', vTrackArt)
  app.directive('glide-height', vGlideHeight)
  app.directive('flow', vFlow)
  app.directive('dialog', vDialog)
}
