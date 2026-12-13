import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const registerSW = vi.hoisted(() => vi.fn())
const purge_outdated_runtime_caches = vi.hoisted(() => vi.fn())

vi.mock('virtual:pwa-register', () => ({ registerSW }))
vi.mock('@/composables/useRuntimeCache', () => ({ purge_outdated_runtime_caches }))

import { pwaState } from '@/pwa/pwaState'
import { registerServiceWorker } from '@/pwa/registerServiceWorker'

describe('registerServiceWorker', () => {
  afterEach(() => {
    vi.clearAllTimers()
  })

  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers()
    vi.stubEnv('PROD', true)
    purge_outdated_runtime_caches.mockResolvedValue()
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: { controller: {}, addEventListener: vi.fn() }
    })
    pwaState.need_refresh = false
    pwaState.update_postponed = false
  })

  it('restores the pending update when the page reopens with a waiting SW', () => {
    const registration = { waiting: {}, update: vi.fn().mockResolvedValue() }
    registerSW.mockImplementation((options) => {
      options.onRegisteredSW?.('/sw.js', registration)
      return vi.fn()
    })

    registerServiceWorker()

    expect(pwaState.need_refresh).toBe(true)
    expect(purge_outdated_runtime_caches).not.toHaveBeenCalled()
  })

  it('shows the prompt again when a new version arrives after "later"', () => {
    let options
    registerSW.mockImplementation((value) => {
      options = value
      return vi.fn()
    })
    pwaState.update_postponed = true

    registerServiceWorker()
    options.onNeedRefresh()

    expect(pwaState.need_refresh).toBe(true)
    expect(pwaState.update_postponed).toBe(false)
  })

  it('does not report an update when there is no waiting SW', () => {
    const registration = { waiting: null, update: vi.fn().mockResolvedValue() }
    registerSW.mockImplementation((options) => {
      options.onRegisteredSW?.('/sw.js', registration)
      return vi.fn()
    })

    registerServiceWorker()

    expect(pwaState.need_refresh).toBe(false)
    expect(purge_outdated_runtime_caches).toHaveBeenCalledTimes(1)
  })
})
