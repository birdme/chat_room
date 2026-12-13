import { describe, expect, it } from 'vitest'

import { describe_connection } from '@/utils/realtimeStatus'

describe('describe_connection', () => {
  it('always returns text in addition to a color state', () => {
    expect(describe_connection(true, 'connected')).toEqual({
      state: 'online',
      label: '已连接',
    })
    expect(describe_connection(true, 'connecting')).toEqual({
      state: 'connecting',
      label: '连接中',
    })
    expect(describe_connection(true, 'disconnected')).toEqual({
      state: 'disconnected',
      label: '已断开',
    })
  })

  it('lets offline win over a stale websocket phase', () => {
    expect(describe_connection(false, 'connected')).toEqual({
      state: 'offline',
      label: '离线',
    })
  })
})
