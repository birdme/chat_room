import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { FakeWebSocket, installFakeWebSocket } from '../helpers/fakeWebSocket'

const route = vi.hoisted(() => ({
  params: { userId: '5' },
}))
const router = vi.hoisted(() => ({ push: vi.fn() }))
const request = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
}))
const messageApi = vi.hoisted(() => ({
  listPrivate: vi.fn(),
}))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => router,
}))
vi.mock('@/api/request', () => ({ default: request }))
vi.mock('@/api/message', () => ({ messageApi }))
vi.mock('element-plus', async () => {
  const { ElButtonStub, ElInputStub } = await import('../helpers/elementStubs')
  return { ElMessage, ElButton: ElButtonStub, ElInput: ElInputStub }
})

import PrivateChat from '@/views/PrivateChat.vue'
import { useUnreadStore } from '@/stores/unread'

const peer = {
  private_chat_id: 42,
  target_user_id: 5,
  target_nickname: 'Bob',
  target_username: 'bob@example.com',
  target_avatar: null,
}

const history = [
  {
    id: 2,
    sender_id: 1,
    sender_name: 'Alice',
    content: 'my message',
    created_at: '2026-01-01T10:01:00',
  },
  {
    id: 1,
    sender_id: 5,
    sender_name: 'Bob',
    content: 'peer message',
    created_at: '2026-01-01T10:00:00',
  },
]

function mountChat() {
  const pinia = createPinia()
  const wrapper = mount(PrivateChat, {
    global: { plugins: [pinia] },
  })
  return { wrapper, pinia }
}

async function setupChat() {
  const result = mountChat()
  await flushPromises()
  return result
}

describe('PrivateChat', () => {
  beforeEach(() => {
    installFakeWebSocket()
    vi.clearAllMocks()
    localStorage.setItem('token', 'jwt-token')
    localStorage.setItem(
      'currentUser',
      JSON.stringify({ id: 1, username: 'alice@example.com' })
    )
    route.params = { userId: '5' }
    request.get.mockResolvedValue(peer)
    messageApi.listPrivate.mockResolvedValue(history)
  })

  it('loads peer info, history and the private socket', async () => {
    const { wrapper } = await setupChat()

    expect(request.get).toHaveBeenCalledWith('/private/5')
    expect(messageApi.listPrivate).toHaveBeenCalledWith(42, {
      skip: 0,
      limit: 100,
    })
    expect(FakeWebSocket.latest.url).toContain('/ws/private/42?token=jwt-token')
    expect(wrapper.text()).toContain('Bob')
    expect(wrapper.text()).toContain('peer message')
    expect(wrapper.text()).toContain('my message')
    wrapper.unmount()
  })

  it('marks own messages and renders history oldest first', async () => {
    const { wrapper } = await setupChat()
    const items = wrapper.findAll('.message-item')

    expect(items[0].text()).toContain('peer message')
    expect(items[0].classes()).not.toContain('self')
    expect(items[1].text()).toContain('my message')
    expect(items[1].classes()).toContain('self')
    wrapper.unmount()
  })

  it('sends messages over the private socket', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest
    ws.open()

    await wrapper.find('textarea').setValue('hello bob')
    const send = wrapper.findAll('button').find((b) => b.text() === '发送')
    await send.trigger('click')

    expect(JSON.parse(ws.sent[0])).toEqual({
      type: 'new_message',
      private_chat_id: 42,
      content: 'hello bob',
    })
    expect(wrapper.find('textarea').element.value).toBe('')
    wrapper.unmount()
  })

  it('warns instead of sending when the socket is not open', async () => {
    const { wrapper } = await setupChat()

    await wrapper.find('textarea').setValue('queued message')
    const send = wrapper.findAll('button').find((b) => b.text() === '发送')
    await send.trigger('click')

    expect(ElMessage.warning).toHaveBeenCalledWith('连接未建立，请稍后重试')
    expect(wrapper.find('textarea').element.value).toBe('queued message')
    wrapper.unmount()
  })

  it('adds incoming peer messages and deduplicates repeats', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest
    ws.open()
    const message = {
      id: 3,
      sender_id: 5,
      sender_name: 'Bob',
      content: 'live reply',
    }

    ws.receive({ type: 'new_message', message: { ...message } })
    ws.receive({ type: 'new_message', message: { ...message } })
    await flushPromises()

    const items = wrapper.findAll('.message-item')
    expect(items).toHaveLength(3)
    expect(items[2].text()).toContain('live reply')
    expect(items[2].classes()).not.toContain('self')
    wrapper.unmount()
  })

  it('increments unread only for messages from a different sender', async () => {
    const { wrapper, pinia } = await setupChat()
    const unread = useUnreadStore(pinia)
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({
      type: 'new_message',
      message: {
        id: 3,
        sender_id: 5,
        sender_name: 'Bob',
        content: 'from the open chat',
      },
    })
    ws.receive({
      type: 'new_message',
      message: {
        id: 4,
        sender_id: 8,
        sender_name: 'Carol',
        content: 'from elsewhere',
      },
    })

    expect(unread.get_unread('private_5')).toBe(0)
    expect(unread.get_unread('private_8')).toBe(1)
    wrapper.unmount()
  })

  it('tracks the online status across open and close events', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest

    ws.open()
    ws.receive({ type: 'connected', conn_id: 1 })
    await flushPromises()
    expect(wrapper.find('.status-dot').classes()).not.toContain('offline')

    ws.serverClose()
    await flushPromises()
    expect(wrapper.find('.status-dot').classes()).toContain('offline')
    wrapper.unmount()
  })

  it('sends heartbeats after the socket opens', async () => {
    vi.useFakeTimers()
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest
    ws.open()
    ws.receive({ type: 'connected', conn_id: 321 })

    await vi.advanceTimersByTimeAsync(25000)

    expect(JSON.parse(ws.sent[0])).toEqual({ type: 'ping', conn_id: 321 })
    wrapper.unmount()
  })

  it('reconnects private sockets but stops after unmount', async () => {
    vi.useFakeTimers()
    const { wrapper } = await setupChat()
    const first = FakeWebSocket.latest
    first.open()

    first.serverClose()
    await vi.advanceTimersByTimeAsync(3000)
    expect(FakeWebSocket.instances).toHaveLength(2)

    wrapper.unmount()
    const count = FakeWebSocket.instances.length
    await vi.advanceTimersByTimeAsync(60000)
    expect(FakeWebSocket.instances).toHaveLength(count)
  })
})
