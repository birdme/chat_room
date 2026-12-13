import { defineComponent, h, nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { FakeWebSocket, installFakeWebSocket } from '../helpers/fakeWebSocket'

const route = vi.hoisted(() => ({
  name: 'Welcome',
  params: {},
  path: '/',
}))

vi.mock('vue-router', () => ({ useRoute: () => route }))

import { useGlobalNotifications } from '@/composables/useGlobalNotifications'
import { useUnreadStore } from '@/stores/unread'

const Host = defineComponent({
  setup() {
    const { connected } = useGlobalNotifications()
    return { connected }
  },
  render() {
    return h('div', this.connected ? 'connected' : 'disconnected')
  },
})

function mountHost() {
  return mount(Host, {
    global: {
      plugins: [createPinia()],
    },
  })
}

describe('useGlobalNotifications', () => {
  beforeEach(() => {
    installFakeWebSocket()
    setActivePinia(createPinia())
    localStorage.setItem('token', 'jwt-token')
    route.name = 'Welcome'
    route.params = {}
    route.path = '/'
  })

  it('connects to the notification socket when logged in', async () => {
    const wrapper = mountHost()

    expect(FakeWebSocket.instances).toHaveLength(1)
    expect(FakeWebSocket.latest.url).toContain('/ws/notifications?token=jwt-token')
    expect(wrapper.text()).toBe('disconnected')

    FakeWebSocket.latest.open()
    await nextTick()

    expect(wrapper.text()).toBe('connected')
    wrapper.unmount()
  })

  it('does not connect when there is no token', () => {
    localStorage.removeItem('token')
    const wrapper = mountHost()

    expect(FakeWebSocket.instances).toHaveLength(0)
    wrapper.unmount()
  })

  it('sends heartbeats with the server-provided connection id', () => {
    vi.useFakeTimers()
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()
    ws.receive({ type: 'connected', conn_id: 987654 })

    vi.advanceTimersByTime(25000)

    expect(ws.sent).toHaveLength(1)
    expect(JSON.parse(ws.sent[0])).toEqual({
      type: 'ping',
      conn_id: 987654,
    })
    wrapper.unmount()
  })

  it('increments room and private unread counters for other conversations', () => {
    const wrapper = mountHost()
    const unread = useUnreadStore()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({
      type: 'new_message_notification',
      message: { room_id: 7, sender_id: 3 },
    })
    ws.receive({
      type: 'new_message_notification',
      message: { private_chat_id: 9, sender_id: 5 },
    })

    expect(unread.get_unread('room_7')).toBe(1)
    expect(unread.get_unread('private_5')).toBe(1)
    wrapper.unmount()
  })

  it('does not increment unread for the room currently being viewed', () => {
    route.name = 'ChatRoom'
    route.params = { id: '7' }
    route.path = '/chat/7'
    const wrapper = mountHost()
    const unread = useUnreadStore()

    FakeWebSocket.latest.open()
    FakeWebSocket.latest.receive({
      type: 'new_message_notification',
      message: { room_id: 7, sender_id: 3 },
    })

    expect(unread.get_unread('room_7')).toBe(0)
    wrapper.unmount()
  })

  it('does not increment unread for the private chat currently being viewed', () => {
    route.name = 'PrivateChat'
    route.params = { userId: '5' }
    route.path = '/private/5'
    const wrapper = mountHost()
    const unread = useUnreadStore()

    FakeWebSocket.latest.open()
    FakeWebSocket.latest.receive({
      type: 'new_message_notification',
      message: { private_chat_id: 9, sender_id: 5 },
    })

    expect(unread.get_unread('private_5')).toBe(0)
    wrapper.unmount()
  })

  it('reconnects after the socket closes', async () => {
    vi.useFakeTimers()
    const wrapper = mountHost()
    const first = FakeWebSocket.latest
    first.open()

    first.serverClose()
    await vi.advanceTimersByTimeAsync(3000)

    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(FakeWebSocket.latest).not.toBe(first)
    wrapper.unmount()
  })

  it('stops reconnecting and clears timers after unmount', () => {
    vi.useFakeTimers()
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()

    wrapper.unmount()
    const count = FakeWebSocket.instances.length
    vi.advanceTimersByTime(60000)

    expect(FakeWebSocket.instances).toHaveLength(count)
    expect(ws.readyState).toBe(FakeWebSocket.CLOSED)
  })

  it('handles pongs, server errors, malformed frames and notifications without a message', () => {
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({ type: 'pong' })
    ws.receive({ type: 'new_message_notification' })
    ws.receive({ type: 'new_message_notification', message: { sender_id: 3 } })
    ws.receive({ type: 'unknown' })
    ws.receive('not-json')

    const unread = useUnreadStore()
    expect(unread.total_unread).toBe(0)
    wrapper.unmount()
  })

  it('does not heartbeat after the socket has closed', () => {
    vi.useFakeTimers()
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()
    ws.serverClose()

    vi.advanceTimersByTime(25000)

    expect(ws.sent).toHaveLength(0)
    wrapper.unmount()
  })

  it('rebuilds a stale notification socket when the page resumes', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    const wrapper = mountHost()
    const first = FakeWebSocket.latest
    first.open()

    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    })
    document.dispatchEvent(new Event('visibilitychange'))
    vi.advanceTimersByTime(60000)
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    document.dispatchEvent(new Event('visibilitychange'))

    expect(FakeWebSocket.instances).toHaveLength(2)
    wrapper.unmount()
  })

  it('only probes the notification socket after a short background stay', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()

    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    })
    document.dispatchEvent(new Event('visibilitychange'))
    vi.advanceTimersByTime(5000)
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    document.dispatchEvent(new Event('visibilitychange'))

    expect(FakeWebSocket.instances).toHaveLength(1)
    expect(ws.sent.map((raw) => JSON.parse(raw).type)).toContain('ping')
    wrapper.unmount()
  })

  it('keeps counting unread after resuming from a long background stay', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    const wrapper = mountHost()
    const first = FakeWebSocket.latest
    first.open()

    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    })
    document.dispatchEvent(new Event('visibilitychange'))
    vi.advanceTimersByTime(61000)
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    document.dispatchEvent(new Event('visibilitychange'))

    const resumed = FakeWebSocket.latest
    resumed.open()
    resumed.receive({
      type: 'new_message_notification',
      message: { room_id: 8, sender_id: 4 },
    })

    expect(useUnreadStore().get_unread('room_8')).toBe(1)
    wrapper.unmount()
  })

  it('disconnects while offline and reconnects on the online event', async () => {
    const wrapper = mountHost()
    const ws = FakeWebSocket.latest
    ws.open()

    window.dispatchEvent(new Event('offline'))
    await nextTick()
    expect(ws.readyState).toBe(FakeWebSocket.CLOSED)

    window.dispatchEvent(new Event('online'))
    await nextTick()
    expect(FakeWebSocket.latest).not.toBe(ws)
    wrapper.unmount()
  })
})
