import { afterEach, describe, expect, it, vi } from 'vitest'

import { bindPageLifecycle } from '@/utils/pageLifecycle'

function set_visibility(state) {
  Object.defineProperty(document, 'visibilityState', {
    configurable: true,
    value: state,
  })
  document.dispatchEvent(new Event('visibilitychange'))
}

describe('bindPageLifecycle', () => {
  afterEach(() => {
    set_visibility('visible')
    vi.useRealTimers()
  })

  it('reports how long the page was hidden after resuming', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    const on_resume = vi.fn()
    const on_hide = vi.fn()
    const cleanup = bindPageLifecycle({ on_resume, on_hide })

    set_visibility('hidden')
    expect(on_hide).toHaveBeenCalledTimes(1)

    vi.advanceTimersByTime(60000)
    set_visibility('visible')

    expect(on_resume).toHaveBeenCalledWith({
      hidden_for_ms: 60000,
      source: 'visibilitychange',
    })
    cleanup()
  })

  it('also resumes when restored from bfcache', () => {
    const on_resume = vi.fn()
    const cleanup = bindPageLifecycle({ on_resume })

    const event = new Event('pageshow')
    event.persisted = true
    window.dispatchEvent(event)

    expect(on_resume).toHaveBeenCalledWith({
      hidden_for_ms: 0,
      source: 'pageshow',
    })
    cleanup()
  })

  it('removes listeners on cleanup', () => {
    const on_resume = vi.fn()
    const cleanup = bindPageLifecycle({ on_resume })
    cleanup()

    set_visibility('hidden')
    set_visibility('visible')

    expect(on_resume).not.toHaveBeenCalled()
  })
})
