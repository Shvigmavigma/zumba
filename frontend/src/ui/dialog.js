// v-dialog on the root of a full-screen dialog: focus goes into the panel, Tab
// stays inside, Escape calls the bound function, and on close the focus
// returns to where it was.
const FOCUSABLE = 'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), video[controls], [tabindex="0"]'
const open = new WeakMap()

export const vDialog = {
  mounted(el, binding) {
    const panel = el.querySelector('[role="dialog"]') || el
    const opener = document.activeElement
    const entry = { close: binding.value, opener, onKeydown }
    function onKeydown(event) {
      const inside = el.contains(event.target)
      if (!inside && event.target !== document.body) return
      if (event.key === 'Escape' && !event.defaultPrevented) {
        entry.close?.()
        return
      }
      if (event.key !== 'Tab') return
      const items = [...panel.querySelectorAll(FOCUSABLE)].filter((item) => item.offsetParent !== null)
      if (!items.length) return
      const edge = event.shiftKey ? items[0] : items.at(-1)
      if (!inside || event.target === edge || event.target === panel) {
        event.preventDefault()
        ;(event.shiftKey ? items.at(-1) : items[0]).focus()
      }
    }
    open.set(el, entry)
    window.addEventListener('keydown', onKeydown)
    if (!panel.hasAttribute('tabindex')) panel.tabIndex = -1
    ;(panel.querySelector('[autofocus]') || panel).focus({ preventScroll: true })
  },
  updated(el, binding) {
    const entry = open.get(el)
    if (entry) entry.close = binding.value
  },
  beforeUnmount(el) {
    const entry = open.get(el)
    if (!entry) return
    window.removeEventListener('keydown', entry.onKeydown)
    if (entry.opener?.isConnected) entry.opener.focus({ preventScroll: true })
    open.delete(el)
  }
}
