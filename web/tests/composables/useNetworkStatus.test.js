import { describe, expect, it, vi } from 'vitest'

vi.mock('vue', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, reactive: (state) => state }
})

// 每次测试重置模块，避免模块级单例在用例之间互相污染。
async function load(online) {
  vi.resetModules()
  vi.stubGlobal('navigator', { onLine: online })
  const listeners = {}
  vi.spyOn(window, 'addEventListener').mockImplementation((name, fn) => {
    listeners[name] = fn
  })
  const mod = await import('@/composables/useNetworkStatus')
  return { state: mod.networkState, listeners }
}

describe('useNetworkStatus', () => {
  it('starts online without showing the notice', async () => {
    const { state } = await load(true)
    expect(state.online).toBe(true)
    expect(state.notice_visible).toBe(false)
  })

  it('shows the notice immediately when the app starts offline', async () => {
    const { state } = await load(false)
    expect(state.online).toBe(false)
    expect(state.notice_visible).toBe(true)
  })

  it('shows a 2-second recovery notice after the network comes back', async () => {
    vi.useFakeTimers()
    const { state, listeners } = await load(false)

    listeners.online()
    expect(state.online).toBe(true)
    expect(state.just_restored).toBe(true)
    expect(state.notice_visible).toBe(true)

    vi.advanceTimersByTime(1999)
    expect(state.notice_visible).toBe(true)

    vi.advanceTimersByTime(1)
    expect(state.notice_visible).toBe(false)
    expect(state.just_restored).toBe(false)
  })

  it('cancels a pending recovery timer when the network drops again', async () => {
    vi.useFakeTimers()
    const { state, listeners } = await load(false)

    listeners.online()
    vi.advanceTimersByTime(1000)
    listeners.offline()

    vi.advanceTimersByTime(5000)
    expect(state.online).toBe(false)
    expect(state.notice_visible).toBe(true)
    expect(state.just_restored).toBe(false)
  })
})
