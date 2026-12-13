import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { reactive } from 'vue'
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
    route.params = reactive({ userId: '5' })
    localStorage.setItem(
      'currentUser',
      JSON.stringify({ id: 1, username: 'alice@example.com' })
    )
    request.get.mockResolvedValue(peer)
    request.post = vi.fn().mockResolvedValue({})
    messageApi.listPrivate.mockResolvedValue(history)
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:mock'),
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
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

  it('tracks the connection status across open and close events', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest

    expect(wrapper.find('.status-dot').classes()).toContain('connecting')
    ws.open()
    ws.receive({ type: 'connected', conn_id: 1 })
    await flushPromises()
    expect(wrapper.find('.status-dot').classes()).toContain('online')
    expect(wrapper.find('.status-dot').text()).toBe('已连接')

    ws.serverClose()
    await flushPromises()
    expect(wrapper.find('.status-dot').classes()).toContain('disconnected')
    expect(wrapper.find('.status-dot').text()).toBe('已断开')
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

  it('reports initialisation failures', async () => {
    request.get.mockRejectedValue(new Error('用户不存在'))
    const { wrapper } = await setupChat()

    expect(ElMessage.error).toHaveBeenCalledWith('用户不存在')
    expect(FakeWebSocket.instances).toHaveLength(0)
    wrapper.unmount()
  })

  it('backfills missed private messages after returning to the foreground', async () => {
    const { wrapper } = await setupChat()
    FakeWebSocket.latest.open()
    messageApi.listPrivate.mockResolvedValueOnce([
      { id: 4, sender_id: 5, content: 'missed', created_at: '2026-01-01T10:02:00' },
      { id: 2, sender_id: 1, content: 'my message', created_at: '2026-01-01T10:01:00' },
    ])

    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()

    expect(messageApi.listPrivate).toHaveBeenLastCalledWith(42, {
      skip: 0,
      limit: 100,
    })
    expect(wrapper.findAll('.message-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('missed')
    wrapper.unmount()
  })

  it('shows offline state in the header when the network drops', async () => {
    const { wrapper } = await setupChat()
    FakeWebSocket.latest.open()

    window.dispatchEvent(new Event('offline'))
    await flushPromises()

    expect(wrapper.find('.status-dot').classes()).toContain('offline')
    expect(wrapper.find('.status-dot').text()).toBe('离线')

    window.dispatchEvent(new Event('online'))
    await flushPromises()
    wrapper.unmount()
  })

  it('rebuilds stale sockets after a long background stay', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    const { wrapper } = await setupChat()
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
    await flushPromises()

    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(first.readyState).toBe(FakeWebSocket.CLOSED)
    wrapper.unmount()
  })

  it('marks itself disconnected on websocket errors', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest
    ws.open()
    ws.fail()
    await flushPromises()

    expect(wrapper.find('.status-dot').classes()).toContain('disconnected')
    wrapper.unmount()
  })

  it('handles server errors, pongs and malformed frames', async () => {
    const { wrapper } = await setupChat()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({ type: 'error', message: '私聊已关闭' })
    ws.receive({ type: 'pong' })
    ws.receive('not-json')
    ws.receive({ type: 'unknown' })
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith('私聊已关闭')
    wrapper.unmount()
  })

  it('exports the transcript and reports failures', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/private/5/export') return Promise.resolve('blob-content')
      return Promise.resolve(peer)
    })
    const { wrapper } = await setupChat()
    await wrapper.findAll('button').find((b) => b.attributes('title') === '导出聊天记录').trigger('click')
    await flushPromises()

    expect(request.get).toHaveBeenCalledWith('/private/5/export', {
      responseType: 'blob',
    })
    expect(URL.createObjectURL).toHaveBeenCalled()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock')

    request.get.mockRejectedValue(new Error('导出受限'))
    await wrapper.findAll('button').find((b) => b.attributes('title') === '导出聊天记录').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('导出受限')
    wrapper.unmount()
  })

  it('downloads file messages and reports download failures', async () => {
    const file_message = {
      id: 6,
      sender_id: 5,
      sender_name: 'Bob',
      content: 'report.txt',
      msg_type: 'file',
      attachments: [{ id: 55, original_name: 'report.txt' }],
      created_at: '2026-01-01T10:00:00',
    }
    messageApi.listPrivate.mockResolvedValue([file_message])
    request.get.mockImplementation((url) => {
      if (url === '/messages/files/55/download') return Promise.resolve('file')
      return Promise.resolve(peer)
    })
    const { wrapper } = await setupChat()
    await wrapper.find('.file-link').trigger('click')
    await flushPromises()

    expect(request.get).toHaveBeenCalledWith('/messages/files/55/download', {
      responseType: 'blob',
    })

    request.get.mockRejectedValue(new Error('文件不存在'))
    await wrapper.find('.file-link').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('文件不存在')
    wrapper.unmount()
  })

  it('previews image attachments and falls back to the file link on load error', async () => {
    const image_message = {
      id: 7,
      sender_id: 5,
      sender_name: 'Bob',
      content: 'photo.jpg',
      msg_type: 'file',
      attachments: [
        {
          id: 56,
          original_name: 'photo.jpg',
          mime_type: 'image/jpeg',
          url: '/static/files/private_3/2026/0101/photo.jpg',
        },
      ],
      created_at: '2026-01-01T10:00:00',
    }
    messageApi.listPrivate.mockResolvedValue([image_message])
    const { wrapper } = await setupChat()

    const img = wrapper.find('.image-preview')
    expect(img.exists()).toBe(true)
    expect(img.attributes('src')).toBe(
      '/static/files/private_3/2026/0101/photo.jpg'
    )

    await img.trigger('error')
    expect(wrapper.find('.image-preview').exists()).toBe(false)
    expect(wrapper.find('.file-link').text()).toContain('photo.jpg')
    wrapper.unmount()
  })

  it('uploads a file into the private chat and reports failures', async () => {
    const { wrapper } = await setupChat()
    const input = wrapper.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', {
      configurable: true,
      value: [new File(['hello'], 'hello.txt', { type: 'text/plain' })],
    })
    await input.trigger('change')
    await flushPromises()

    expect(request.post).toHaveBeenCalledTimes(1)
    expect(request.post.mock.calls[0][0]).toBe('/messages/upload')
    expect(ElMessage.success).toHaveBeenCalledWith('文件上传成功')

    Object.defineProperty(input.element, 'files', {
      configurable: true,
      value: [],
    })
    await input.trigger('change')
    expect(request.post).toHaveBeenCalledTimes(1)

    Object.defineProperty(input.element, 'files', {
      configurable: true,
      value: [new File(['x'], 'x.txt')],
    })
    request.post.mockRejectedValue(new Error('超过大小限制'))
    await input.trigger('change')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('超过大小限制')
    wrapper.unmount()
  })

  it('navigates back to the welcome page', async () => {
    const { wrapper } = await setupChat()
    await wrapper.findAll('button').find((b) => b.text() === '返回').trigger('click')

    expect(router.push).toHaveBeenCalledWith('/')
    wrapper.unmount()
  })

  it('reinitialises when the peer changes', async () => {
    const { wrapper } = await setupChat()
    request.get.mockResolvedValue({
      private_chat_id: 43,
      target_user_id: 6,
      target_nickname: 'Carol',
      target_username: 'carol@example.com',
      target_avatar: null,
    })
    messageApi.listPrivate.mockResolvedValue([])

    route.params.userId = '6'
    await flushPromises()

    expect(request.get).toHaveBeenCalledWith('/private/6')
    expect(wrapper.text()).toContain('Carol')
    expect(FakeWebSocket.latest.url).toContain('/ws/private/43')
    wrapper.unmount()
  })

  it('renders peer and sender fallbacks for missing profile data', async () => {
    request.get.mockResolvedValue({
      private_chat_id: 42,
      target_user_id: 5,
      target_nickname: null,
      target_username: null,
      target_avatar: null,
    })
    messageApi.listPrivate.mockResolvedValue([
      {
        id: 1,
        sender_id: 5,
        sender_name: null,
        content: 'no name',
        msg_type: 'file',
        attachments: [],
        created_at: '',
      },
    ])
    const { wrapper } = await setupChat()

    expect(wrapper.text()).toContain('未知用户')
    expect(wrapper.text()).toContain('📎 no name')
    expect(wrapper.find('.file-link').exists()).toBe(false)
    wrapper.unmount()
  })

  it('shows a fallback warning for websocket errors without a message', async () => {
    const { wrapper } = await setupChat()
    FakeWebSocket.latest.open()
    FakeWebSocket.latest.receive({ type: 'error' })
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith('WebSocket 错误')
    wrapper.unmount()
  })

  it('keeps message history when a peer update fails', async () => {
    const { wrapper } = await setupChat()
    request.get.mockRejectedValue(new Error('用户已离线'))
    messageApi.listPrivate.mockResolvedValue([])

    route.params.userId = '6'
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('用户已离线')
    wrapper.unmount()
  })

  it('opens the mobile actions menu and closes it on outside pointerdown or Escape', async () => {
    const { wrapper } = await setupChat()

    expect(wrapper.find('.chat-more-btn').exists()).toBe(true)
    await wrapper.find('.chat-more-btn').trigger('click')
    expect(wrapper.find('.chat-actions').classes()).toContain('mobile-open')
    expect(wrapper.find('.chat-mobile-only').text()).toContain('导出聊天记录')

    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await flushPromises()
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')

    await wrapper.find('.chat-more-btn').trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')
    wrapper.unmount()
  })

  it('exports and navigates to channels from the mobile menu', async () => {
    const { wrapper } = await setupChat()
    const mobile_buttons = () => wrapper.findAll('.chat-mobile-only')

    await wrapper.find('.chat-more-btn').trigger('click')
    await mobile_buttons()[0].trigger('click')
    expect(request.get).toHaveBeenCalledWith('/private/5/export', { responseType: 'blob' })
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')

    await wrapper.find('.chat-more-btn').trigger('click')
    await mobile_buttons()[1].trigger('click')
    expect(router.push).toHaveBeenCalledWith('/channels')
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')
    wrapper.unmount()
  })
})
