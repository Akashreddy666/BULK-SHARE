import { act, render, screen } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useScrollReveal } from '@/hooks/useScrollReveal'

function RevealFixture() {
  const root = useRef<HTMLDivElement>(null)
  useScrollReveal(root)
  return <div ref={root}><p data-reveal="up">A visible grocery card</p></div>
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('scroll reveal enhancements', () => {
  it('keeps content visible when IntersectionObserver is unavailable', () => {
    vi.stubGlobal('IntersectionObserver', undefined)
    render(<RevealFixture />)
    expect(screen.getByText('A visible grocery card')).not.toHaveClass('reveal-pending')
  })

  it('shows content when it intersects the viewport', () => {
    let callback: IntersectionObserverCallback | undefined
    class ObserverMock {
      constructor(onChange: IntersectionObserverCallback) { callback = onChange }
      observe = vi.fn()
      unobserve = vi.fn()
      disconnect = vi.fn()
    }
    vi.stubGlobal('IntersectionObserver', ObserverMock)
    vi.stubGlobal('matchMedia', vi.fn(() => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })))

    render(<RevealFixture />)
    const item = screen.getByText('A visible grocery card')
    expect(item).toHaveClass('reveal-pending')

    act(() => {
      const bounds = item.getBoundingClientRect()
      const entry: IntersectionObserverEntry = {
        target: item,
        isIntersecting: true,
        intersectionRatio: 1,
        boundingClientRect: bounds,
        intersectionRect: bounds,
        rootBounds: null,
        time: 0,
      }
      callback?.([entry], {} as IntersectionObserver)
    })
    expect(item).toHaveClass('is-revealed')
  })

  it('does not hide content for reduced-motion users', () => {
    class ObserverMock {
      observe = vi.fn()
      unobserve = vi.fn()
      disconnect = vi.fn()
    }
    vi.stubGlobal('IntersectionObserver', ObserverMock)
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true })))
    render(<RevealFixture />)
    expect(screen.getByText('A visible grocery card')).not.toHaveClass('reveal-pending')
  })
})
