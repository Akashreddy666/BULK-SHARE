import { useEffect, type RefObject } from 'react'

/**
 * Progressive scroll reveals, including cards added after an API response.
 * Content is always visible if motion is reduced or observers are unavailable.
 */
export function useScrollReveal(containerRef: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const container = containerRef.current
    if (!container || typeof IntersectionObserver === 'undefined') return

    const preference = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    if (preference?.matches) return

    const seen = new WeakSet<HTMLElement>()
    const tracked = new Set<HTMLElement>()
    let disabled = false

    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue
        entry.target.classList.add('is-revealed')
        observer.unobserve(entry.target)
      }
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' })

    const addElement = (element: HTMLElement) => {
      if (seen.has(element) || disabled) return
      seen.add(element)
      tracked.add(element)
      element.classList.add('reveal-pending')
      observer.observe(element)
    }

    const scan = (root: HTMLElement) => {
      if (root.matches('[data-reveal]')) addElement(root)
      root.querySelectorAll<HTMLElement>('[data-reveal]').forEach(addElement)
    }

    scan(container)
    const mutationObserver = typeof MutationObserver !== 'undefined'
      ? new MutationObserver((mutations) => {
          if (disabled) return
          for (const mutation of mutations) {
            for (const node of mutation.addedNodes) {
              if (node instanceof HTMLElement) scan(node)
            }
          }
        })
      : null
    mutationObserver?.observe(container, { childList: true, subtree: true })

    const onPreferenceChange = () => {
      if (!preference?.matches) return
      disabled = true
      observer.disconnect()
      mutationObserver?.disconnect()
      for (const element of tracked) {
        element.classList.remove('reveal-pending')
        element.classList.add('is-revealed')
      }
    }
    preference?.addEventListener?.('change', onPreferenceChange)

    return () => {
      observer.disconnect()
      mutationObserver?.disconnect()
      preference?.removeEventListener?.('change', onPreferenceChange)
      for (const element of tracked) {
        element.classList.remove('reveal-pending', 'is-revealed')
      }
      tracked.clear()
    }
  }, [containerRef])
}
