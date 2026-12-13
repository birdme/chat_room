import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useUnreadStore } from '@/stores/unread'

describe('unread store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('restores counters from localStorage and computes the total', () => {
    localStorage.setItem('unread', JSON.stringify({ room_1: 2, private_9: 3 }))

    const store = useUnreadStore()

    expect(store.get_unread('room_1')).toBe(2)
    expect(store.get_unread('private_9')).toBe(3)
    expect(store.total_unread).toBe(5)
  })

  it('increments independent keys and persists the result', () => {
    const store = useUnreadStore()

    store.increment('room_1')
    store.increment('room_1', 2)
    store.increment('private_9', 4)

    expect(store.get_unread('room_1')).toBe(3)
    expect(store.get_unread('private_9')).toBe(4)
    expect(store.total_unread).toBe(7)
    expect(JSON.parse(localStorage.getItem('unread'))).toEqual({
      room_1: 3,
      private_9: 4,
    })
  })

  it('clears one counter without touching the others', () => {
    const store = useUnreadStore()
    store.increment('room_1', 5)
    store.increment('private_9', 2)

    store.clear('room_1')

    expect(store.get_unread('room_1')).toBe(0)
    expect(store.get_unread('private_9')).toBe(2)
    expect(JSON.parse(localStorage.getItem('unread'))).toEqual({
      room_1: 0,
      private_9: 2,
    })
  })

  it('does not write when clearing an already empty counter', () => {
    const store = useUnreadStore()
    localStorage.removeItem('unread')

    store.clear('room_404')

    expect(store.get_unread('room_404')).toBe(0)
    expect(localStorage.getItem('unread')).toBeNull()
  })

  it('reset clears memory counters and localStorage on logout', () => {
    const store = useUnreadStore()
    store.increment('room_1', 3)
    store.increment('private_2', 1)

    store.reset()

    expect(store.unread).toEqual({})
    expect(store.total_unread).toBe(0)
    expect(localStorage.getItem('unread')).toBeNull()
  })
})
