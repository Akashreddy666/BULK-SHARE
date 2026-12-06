import { useEffect, type RefObject } from 'react'

/**
 * Progressive enhancement: content stays visible unless IntersectionObserver
 * and motion preferences permit scroll reveal. Each element animates once.
 */
export function useScrollReveal(containerRef: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const container = containerRef.current
    if (!container || typeof IntersectionObserver === 'undefined') return

    const preference = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    if (preference?.matches) return

    const elements = Array.from(container.querySelectorAll<HTMLElement>('[data-reveal]'))
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue
        entry.target.classList.add('is-revealed')
        observer.unobserve(entry.target)
      }
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' })

    for (const element of elements) {
      element.classList.add('reveal-pending')
      observer.observe(element)
    }

    const onPreferenceChange = () => {
      if (!preference?.matches) return
      observer.disconnect()
      for (const element of elements) {
        element.classList.remove('reveal-pending')
        element.classList.add('is-revealed')
      }
    }

    preference?.addEventListener?.('change', onPreferenceChange)

    return () => {
      observer.disconnect()
      preference?.removeEventListener?.('change', onPreferenceChange)
      for (const element of elements) {
        element.classList.remove('reveal-pending', 'is-revealed')
      }
    }
  }, [containerRef])
}
