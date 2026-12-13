import { afterEach, describe, expect, it, vi } from 'vitest'

describe('realtimeConfig', () => {
  afterEach(() => {
    vi.resetModules()
  })

  it('uses safe defaults when env values are absent', async () => {
    vi.stubEnv('VITE_WS_HEARTBEAT_INTERVAL_MS', '')
    vi.stubEnv('VITE_WS_RECONNECT_INTERVAL_MS', '')

    const { realtimeConfig } = await import('@/utils/realtimeConfig')

    expect(realtimeConfig.heartbeatIntervalMs).toBe(25000)
    expect(realtimeConfig.reconnectIntervalMs).toBe(3000)
    expect(realtimeConfig.staleAfterHiddenMs).toBe(30000)
  })

  it('parses positive integer env values', async () => {
    vi.stubEnv('VITE_WS_HEARTBEAT_INTERVAL_MS', '45000')
    vi.stubEnv('VITE_WS_RECONNECT_INTERVAL_MS', '5000')

    const { realtimeConfig } = await import('@/utils/realtimeConfig')

    expect(realtimeConfig.heartbeatIntervalMs).toBe(45000)
    expect(realtimeConfig.reconnectIntervalMs).toBe(5000)
  })

  it.each(['0', '-100', 'abc', 'NaN'])(
    'falls back for invalid value %s',
    async (value) => {
      vi.stubEnv('VITE_WS_HEARTBEAT_INTERVAL_MS', value)
      vi.stubEnv('VITE_WS_RECONNECT_INTERVAL_MS', '3000')

      const { realtimeConfig } = await import('@/utils/realtimeConfig')

      expect(realtimeConfig.heartbeatIntervalMs).toBe(25000)
    }
  )

  it('rejects a reconnect interval that is not shorter than the heartbeat', async () => {
    vi.stubEnv('VITE_WS_HEARTBEAT_INTERVAL_MS', '3000')
    vi.stubEnv('VITE_WS_RECONNECT_INTERVAL_MS', '3000')

    await expect(import('@/utils/realtimeConfig')).rejects.toThrow(
      'must be less than'
    )
  })
})
