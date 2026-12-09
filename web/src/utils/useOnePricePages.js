import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

const settleDelay = 145
const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

export function useOnePricePages() {
  const router = useRouter()
  const pages = ref(null)
  const index = ref(0)
  const total = computed(() => pages.value?.childElementCount ?? 0)
  const currentPage = computed(() => pages.value?.children[index.value]?.id)
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
  let frame
  let gesture
  let destination

  function syncPage() {
    const viewport = pages.value
    if (!viewport) return
    const height = viewport.getBoundingClientRect().height
    if (!height) return
    const position = viewport.scrollTop / height
    const nearest = Math.round(position)
    if (nearest < 0 || nearest >= total.value) return
    // All layers follow the actual scroll position, including touch and history navigation.
    for (const [i, slide] of Array.from(viewport.children).entries()) {
      const progress = clamp(position - i, -1, 1)
      slide.style.setProperty('--drift', Math.round(progress * height) + 'px')
      slide.style.setProperty('--distance', Math.abs(progress).toFixed(3))
    }
    if (nearest !== index.value) {
      const previous = viewport.children[index.value]
      if (previous.contains(document.activeElement)) document.activeElement.blur()
      index.value = nearest
    }
    // Only save a settled page. A long chapter jump can cross several screens.
    if (Math.abs(position - nearest) * height > 1 || frame) return
    const route = router.currentRoute.value
    const hash = '#' + currentPage.value
    if (route.hash !== hash && (nearest || route.hash)) {
      router.replace({ path: route.path, query: route.query, hash })
    }
  }

  function stopMotion() {
    cancelAnimationFrame(frame)
    frame = null
    gesture = null
    destination = null
    pages.value?.style.removeProperty('scroll-snap-type')
  }

  function glide(next) {
    const viewport = pages.value
    cancelAnimationFrame(frame)
    gesture = null
    destination = next
    const height = viewport.getBoundingClientRect().height
    const start = viewport.scrollTop
    const distance = height * next - start
    const duration = reducedMotion.matches ? 0 : 760 * Math.sqrt(Math.abs(distance) / height)
    const startTime = performance.now()
    viewport.style.scrollSnapType = 'none'
    function step(now) {
      const t = duration ? clamp((now - startTime) / duration, 0, 1) : 1
      const eased = t * t * (3 - 2 * t)
      viewport.scrollTo({ top: start + distance * eased, behavior: 'instant' })
      if (t < 1) frame = requestAnimationFrame(step)
      else {
        stopMotion()
        syncPage()
      }
    }
    frame = requestAnimationFrame(step)
  }

  function turn(direction) {
    const next = (destination ?? index.value) + direction
    if (next < 0 || next >= total.value) return
    glide(next)
  }

  function handleKey(event) {
    if (!pages.value || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
    if (event.target.closest?.('input, textarea, select, [contenteditable], dialog')) return
    const direction = { ArrowLeft: -1, ArrowRight: 1, PageUp: -1, PageDown: 1 }[event.key]
    if (!direction) return
    event.preventDefault()
    if (!event.repeat) turn(direction)
  }

  // Move with each wheel delta first. Only settle to a page once the gesture ends.
  function followWheel(now) {
    const { target, updated, previous, height, start, direction } = gesture
    if (now - updated >= settleDelay) {
      // A small nudge leaves the current page. On a long scroll, absorb the
      // last bit of trackpad momentum close to any boundary already crossed.
      const position = target / height
      const nearest = Math.round(position)
      const nearEdge = Math.abs(position - nearest) < .1 && nearest !== start
      const next = direction > 0 ? Math.ceil(position) : Math.floor(position)
      glide(nearEdge ? nearest : next)
      return
    }
    if (!reducedMotion.matches) {
      const response = 1 - Math.exp(-Math.max(0, now - previous) / 85)
      const top = pages.value.scrollTop + (target - pages.value.scrollTop) * response
      pages.value.scrollTo({ top, behavior: 'instant' })
    }
    gesture.previous = now
    frame = requestAnimationFrame(followWheel)
  }

  function handleWheel(event) {
    if (!pages.value || event.ctrlKey || event.defaultPrevented || event.target.closest('dialog')) return
    const delta = Math.abs(event.deltaY) >= Math.abs(event.deltaX) ? event.deltaY : event.deltaX
    if (!delta) return
    event.preventDefault()
    const now = performance.now()
    const direction = Math.sign(delta)
    if (!gesture || gesture.direction !== direction || now - gesture.updated > settleDelay) {
      const viewport = pages.value
      const height = viewport.getBoundingClientRect().height
      cancelAnimationFrame(frame)
      destination = null
      viewport.style.scrollSnapType = 'none'
      gesture = { direction, start: index.value, target: viewport.scrollTop, height, previous: now }
      frame = requestAnimationFrame(followWheel)
    }
    const { height, target } = gesture
    const unit = [1, 22, height][event.deltaMode] ?? 1
    gesture.updated = now
    // Limit a single impulse, never the distance of a sustained gesture.
    const step = Math.min(height * .46, Math.abs(delta) * unit * .86)
    gesture.target = clamp(target + direction * step, 0, (total.value - 1) * height)
  }

  onMounted(() => window.addEventListener('keydown', handleKey))
  onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleKey)
    stopMotion()
  })
  return { pages, index, total, currentPage, syncPage, turn, handleWheel, stopMotion }
}
