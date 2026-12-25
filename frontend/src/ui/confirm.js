import { shallowRef } from 'vue'

// A question of the site's own. The one of the browser has a "don't
// ask again" box, and once it is ticked every later question answers "no".
export const pendingConfirm = shallowRef(null)

/** @returns {Promise<boolean>} true only when the person agreed */
export function askConfirm(message) {
  answerConfirm(false)
  return new Promise((resolve) => {
    pendingConfirm.value = { message, resolve }
  })
}

export function answerConfirm(agreed) {
  const question = pendingConfirm.value
  pendingConfirm.value = null
  question?.resolve(agreed)
}
