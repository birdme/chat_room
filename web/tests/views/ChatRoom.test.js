import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { reactive } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { FakeWebSocket, installFakeWebSocket } from '../helpers/fakeWebSocket'

const route = vi.hoisted(() => ({
  params: { id: '7' },
}))
const router = vi.hoisted(() => ({ push: vi.fn() }))
const channelApi = vi.hoisted(() => ({
  join: vi.fn(),
  getDetail: vi.fn(),
  leave: vi.fn(),
  delete: vi.fn(),
  inviteMember: vi.fn(),
}))
const messageApi = vi.hoisted(() => ({
  list: vi.fn(),
  send: vi.fn(),
}))
const request = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
}))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))
const ElMessageBox = vi.hoisted(() => ({ confirm: vi.fn() }))

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => router,
}))
vi.mock('@/api/channel', () => ({ channelApi }))
vi.mock('@/api/message', () => ({ messageApi }))
vi.mock('@/api/request', () => ({ default: request }))
vi.mock('element-plus', async () => {
  const {
    ElButtonStub,
    ElDialogStub,
    ElInputStub,
    ElOptionStub,
    ElSelectStub,
    ElTagStub,
  } = await import('../helpers/elementStubs')
  return {
    ElMessage,
    ElMessageBox,
    ElButton: ElButtonStub,
    ElInput: ElInputStub,
    ElTag: ElTagStub,
    ElDialog: ElDialogStub,
    ElSelect: ElSelectStub,
    ElOption: ElOptionStub,
  }
})

import ChatRoom from '@/views/ChatRoom.vue'
import { useUserStore } from '@/stores/user'
import { useUnreadStore } from '@/stores/unread'

const history = [
  {
    id: 2,
    sender_id: 1,
    sender_name: 'Alice',
    content: 'second',
    msg_type: 'text',
    created_at: '2026-01-01T10:01:00',
  },
  {
    id: 1,
    sender_id: 2,
    sender_name: 'Bob',
    content: 'first',
    msg_type: 'text',
    created_at: '2026-01-01T10:00:00',
  },
]

function mountRoom() {
  const pinia = createPinia()
  const wrapper = mount(ChatRoom, {
    global: {
      plugins: [pinia],
    },
  })
  const store = useUserStore(pinia)
  store.current_user = { id: 1, username: 'alice@example.com' }
  return { wrapper, store, pinia }
}

async function setupRoom() {
  const result = mountRoom()
  await flushPromises()
  return result
}

describe('ChatRoom', () => {
  beforeEach(() => {
    installFakeWebSocket()
    vi.clearAllMocks()
    route.params = reactive({ id: '7' })
    localStorage.setItem('token', 'jwt-token')
    channelApi.join.mockResolvedValue({})
    channelApi.leave.mockResolvedValue({})
    channelApi.getDetail.mockResolvedValue({ id: 7, name: 'general', owner_id: 1 })
    request.get.mockResolvedValue([])
    request.put.mockResolvedValue({})
    messageApi.list.mockResolvedValue(history)
    messageApi.send.mockResolvedValue({})
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:mock'),
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    document.body.innerHTML = ''
  })

  it('joins the room, loads history and connects the room socket', async () => {
    const { wrapper } = await setupRoom()

    expect(channelApi.join).toHaveBeenCalledWith(7)
    expect(channelApi.getDetail).toHaveBeenCalledWith(7)
    expect(messageApi.list).toHaveBeenCalledWith(7, { skip: 0, limit: 50 })
    expect(FakeWebSocket.latest.url).toContain('/ws/room/7?token=jwt-token')
    expect(wrapper.text()).toContain('general')
    expect(wrapper.text()).toContain('first')
    expect(wrapper.text()).toContain('second')
    wrapper.unmount()
  })

  it('renders own messages with the self class after history is reversed', async () => {
    const { wrapper } = await setupRoom()
    const items = wrapper.findAll('.message-item')

    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('first')
    expect(items[0].classes()).not.toContain('self')
    expect(items[1].text()).toContain('second')
    expect(items[1].classes()).toContain('self')
    wrapper.unmount()
  })

  it('sends messages over WebSocket and clears the input', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    await wrapper.find('textarea').setValue('hello over ws')
    const send = wrapper.findAll('button').find((b) => b.text() === '发送')
    await send.trigger('click')

    expect(JSON.parse(ws.sent[0])).toEqual({
      type: 'new_message',
      room_id: 7,
      content: 'hello over ws',
    })
    expect(wrapper.find('textarea').element.value).toBe('')
    expect(messageApi.send).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('falls back to HTTP when the WebSocket is not open', async () => {
    const { wrapper } = await setupRoom()

    await wrapper.find('textarea').setValue('hello over http')
    const send = wrapper.findAll('button').find((b) => b.text() === '发送')
    await send.trigger('click')
    await flushPromises()

    expect(messageApi.send).toHaveBeenCalledWith(7, 'hello over http')
    expect(wrapper.find('textarea').element.value).toBe('')
    wrapper.unmount()
  })

  it('ignores blank input', async () => {
    const { wrapper } = await setupRoom()

    await wrapper.find('textarea').setValue('   ')
    const send = wrapper.findAll('button').find((b) => b.text() === '发送')
    await send.trigger('click')

    expect(FakeWebSocket.latest.sent).toHaveLength(0)
    expect(messageApi.send).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('deduplicates pushed messages and marks own messages', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({
      type: 'new_message',
      message: {
        id: 3,
        sender_id: 1,
        sender_name: 'Alice',
        content: 'live',
        room_id: 7,
      },
    })
    ws.receive({
      type: 'new_message',
      message: {
        id: 3,
        sender_id: 1,
        sender_name: 'Alice',
        content: 'live',
        room_id: 7,
      },
    })
    await flushPromises()

    const items = wrapper.findAll('.message-item')
    expect(items).toHaveLength(3)
    expect(items[2].text()).toContain('live')
    expect(items[2].classes()).toContain('self')
    wrapper.unmount()
  })

  it('increments unread for messages of a different room', async () => {
    const { wrapper, pinia } = await setupRoom()
    const unread = useUnreadStore(pinia)
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({
      type: 'new_message',
      message: {
        id: 99,
        sender_id: 3,
        sender_name: 'Carol',
        content: 'other room',
        room_id: 8,
      },
    })
    await flushPromises()

    expect(unread.get_unread('room_8')).toBe(1)
    wrapper.unmount()
  })

  it('applies message deletion and edits', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({ type: 'message_edited', message_id: 1, content: 'edited' })
    await flushPromises()
    expect(wrapper.text()).toContain('edited')
    expect(wrapper.text()).not.toContain('first')

    ws.receive({ type: 'message_deleted', message_id: 1 })
    await flushPromises()
    expect(wrapper.text()).not.toContain('edited')
    wrapper.unmount()
  })

  it('updates the online count from connected and online_count events', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({ type: 'connected', conn_id: 123 })
    await flushPromises()
    expect(wrapper.text()).toContain('0 在线')

    ws.receive({ type: 'online_count', count: 5 })
    await flushPromises()
    expect(wrapper.text()).toContain('5 在线')
    wrapper.unmount()
  })

  it('sends heartbeats with the server-provided connection id', async () => {
    vi.useFakeTimers()
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()
    ws.receive({ type: 'connected', conn_id: 555 })
    await vi.advanceTimersByTimeAsync(25000)

    expect(JSON.parse(ws.sent[0])).toEqual({ type: 'ping', conn_id: 555 })
    wrapper.unmount()
  })

  it('reconnects after the socket closes', async () => {
    vi.useFakeTimers()
    const { wrapper } = await setupRoom()
    const first = FakeWebSocket.latest
    first.open()

    first.serverClose()
    await vi.advanceTimersByTimeAsync(3000)

    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(FakeWebSocket.latest).not.toBe(first)
    wrapper.unmount()
  })

  it('stops reconnecting after unmount', async () => {
    vi.useFakeTimers()
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    wrapper.unmount()
    const count = FakeWebSocket.instances.length
    await vi.advanceTimersByTimeAsync(60000)

    expect(FakeWebSocket.instances).toHaveLength(count)
  })

  it('reconnects and backfills missed messages when the page becomes visible', async () => {
    const { wrapper } = await setupRoom()
    const first = FakeWebSocket.latest
    first.open()
    messageApi.list.mockResolvedValueOnce([
      { id: 3, sender_id: 2, content: 'missed', created_at: '2026-01-01T10:02:00' },
      { id: 2, sender_id: 1, content: 'second', created_at: '2026-01-01T10:01:00' },
    ])

    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()

    expect(messageApi.list).toHaveBeenLastCalledWith(7, { skip: 0, limit: 50 })
    expect(wrapper.findAll('.message-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('missed')

    first.serverClose()
    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()

    expect(FakeWebSocket.instances).toHaveLength(2)
    expect(wrapper.find('.connection-status').text()).toBe('连接中')
    wrapper.unmount()
  })

  it('shows offline state and disables sending while the network is down', async () => {
    const { wrapper } = await setupRoom()
    FakeWebSocket.latest.open()

    window.dispatchEvent(new Event('offline'))
    await flushPromises()

    expect(wrapper.find('.connection-status').text()).toBe('离线')
    expect(wrapper.findAll('button').some((b) => b.text() === '离线')).toBe(true)

    window.dispatchEvent(new Event('online'))
    await flushPromises()

    expect(wrapper.find('.connection-status').text()).toBe('连接中')
    expect(FakeWebSocket.instances.length).toBeGreaterThanOrEqual(2)
    wrapper.unmount()
  })

  it('rebuilds stale sockets after a long background stay', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    const { wrapper } = await setupRoom()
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

  it('probes the socket immediately after a short background stay', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-01T10:00:00Z'))
    const { wrapper } = await setupRoom()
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
    await flushPromises()

    expect(FakeWebSocket.instances).toHaveLength(1)
    expect(ws.sent.map((raw) => JSON.parse(raw).type)).toContain('ping')
    wrapper.unmount()
  })

  it('shows member roles and lets the owner promote an admin', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/rooms/7/members') {
        return Promise.resolve([
          { id: 1, username: 'alice@example.com', nickname: 'Alice', role: 'founder' },
          { id: 2, username: 'bob@example.com', nickname: 'Bob', role: 'member' },
        ])
      }
      return Promise.resolve([])
    })
    const { wrapper } = await setupRoom()

    const membersButton = wrapper
      .findAll('button')
      .find((b) => b.attributes('title') === '成员列表')
    await membersButton.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('群主')
    const promote = wrapper
      .findAll('button')
      .find((b) => b.text() === '设为管理员')
    await promote.trigger('click')
    await flushPromises()

    expect(request.put).toHaveBeenCalledWith(
      '/rooms/7/members/2/role',
      { role: 'admin' }
    )
    wrapper.unmount()
  })

  it('tolerates member loading failures and allows cancelling an admin', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/rooms/7/members') {
        return Promise.resolve([
          { id: 1, username: 'alice@example.com', role: 'founder' },
          { id: 2, username: 'bob@example.com', role: 'admin' },
        ])
      }
      return Promise.resolve([])
    })
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.attributes('title') === '成员列表').trigger('click')
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === '取消管理员').trigger('click')
    await flushPromises()

    expect(request.put).toHaveBeenCalledWith('/rooms/7/members/2/role', {
      role: 'member',
    })
    expect(ElMessage.success).toHaveBeenCalledWith('已取消管理员')

    request.get.mockRejectedValue(new Error('members down'))
    await wrapper.findAll('button').find((b) => b.attributes('title') === '成员列表').trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('bob@example.com')
    wrapper.unmount()
  })

  it('reports role update failures', async () => {
    request.get.mockImplementation((url) =>
      url === '/rooms/7/members'
        ? Promise.resolve([
            { id: 1, username: 'alice@example.com', role: 'founder' },
            { id: 2, username: 'bob@example.com', role: 'member' },
          ])
        : Promise.resolve([])
    )
    request.put.mockRejectedValue(new Error('无权操作'))
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.attributes('title') === '成员列表').trigger('click')
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === '设为管理员').trigger('click')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('无权操作')
    wrapper.unmount()
  })

  it('invites a non-member user', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/rooms/7/members') {
        return Promise.resolve([
          { id: 1, username: 'alice@example.com', role: 'founder' },
          { id: 2, username: 'bob@example.com', nickname: 'Bob', role: 'member' },
        ])
      }
      if (url === '/rooms/invitable-users') {
        return Promise.resolve([
          { id: 2, username: 'bob@example.com', nickname: 'Bob' },
          { id: 3, username: 'carol@example.com', nickname: 'Carol' },
        ])
      }
      return Promise.resolve([])
    })
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.text() === '邀请').trigger('click')
    await flushPromises()

    const invite_dialog = wrapper.findAll('.el-dialog-stub').at(-1)
    expect(invite_dialog.text()).toContain('Carol')
    expect(invite_dialog.text()).not.toContain('Bob')
    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', 3)
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === '发送邀请').trigger('click')
    await flushPromises()

    expect(channelApi.inviteMember).toHaveBeenCalledWith(7, 3)
    expect(ElMessage.success).toHaveBeenCalledWith('邀请已发送')
    wrapper.unmount()
  })

  it('handles invite lookup and invite submission failures', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/rooms/7/members') {
        return Promise.resolve([
          { id: 1, username: 'alice@example.com', role: 'founder' },
        ])
      }
      return Promise.reject(new Error('users down'))
    })
    channelApi.inviteMember.mockRejectedValue(new Error('邀请失败'))
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.text() === '邀请').trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('Carol')

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', 3)
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === '发送邀请').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('邀请失败')
    wrapper.unmount()
  })

  it('loads older pages when scrolling to the top and stops at the end', async () => {
    const first_page = Array.from({ length: 50 }, (_, i) => ({
      id: 100 - i,
      sender_id: 2,
      sender_name: 'Bob',
      content: `bulk ${i}`,
      created_at: '2026-01-01T10:00:00',
    }))
    const older_page = [
      { id: 1, sender_id: 2, sender_name: 'Bob', content: 'old', created_at: '' },
    ]
    messageApi.list
      .mockResolvedValueOnce(first_page)
      .mockResolvedValueOnce(older_page)
    const { wrapper } = await setupRoom()

    const messages = wrapper.find('.messages')
    messages.element.scrollTop = 0
    await messages.trigger('scroll')
    await flushPromises()

    expect(messageApi.list).toHaveBeenNthCalledWith(2, 7, { skip: 50, limit: 50 })
    expect(wrapper.text()).toContain('old')
    expect(wrapper.findAll('.message-item')).toHaveLength(51)
    wrapper.unmount()
  })

  it('does not request more pages once the first page is short', async () => {
    const { wrapper } = await setupRoom()

    await wrapper.find('.messages').trigger('scroll')
    await flushPromises()

    expect(messageApi.list).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('swallows failures while loading older pages', async () => {
    const first_page = Array.from({ length: 50 }, (_, i) => ({
      id: 100 - i,
      sender_id: 2,
      sender_name: 'Bob',
      content: `bulk ${i}`,
      created_at: '2026-01-01T10:00:00',
    }))
    messageApi.list
      .mockResolvedValueOnce(first_page)
      .mockRejectedValueOnce(new Error('network'))
    const { wrapper } = await setupRoom()

    await wrapper.find('.messages').trigger('scroll')
    await flushPromises()

    expect(wrapper.findAll('.message-item')).toHaveLength(50)
    wrapper.unmount()
  })

  it('exports the chat transcript and reports failures', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/rooms/7/export') return Promise.resolve('blob-content')
      return Promise.resolve([])
    })
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.attributes('title') === '导出聊天记录').trigger('click')
    await flushPromises()

    expect(request.get).toHaveBeenCalledWith('/rooms/7/export', {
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

  it('leaves the room after confirmation and can cancel or fail', async () => {
    ElMessageBox.confirm.mockResolvedValueOnce()
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.text() === '退出').trigger('click')
    await flushPromises()

    expect(channelApi.leave).toHaveBeenCalledWith(7)
    expect(ElMessage.success).toHaveBeenCalledWith('已退出聊天室')
    expect(router.push).toHaveBeenCalledWith('/')

    ElMessageBox.confirm.mockRejectedValueOnce('cancel')
    await wrapper.findAll('button').find((b) => b.text() === '退出').trigger('click')
    await flushPromises()
    expect(ElMessage.error).not.toHaveBeenCalledWith('退出失败')

    ElMessageBox.confirm.mockResolvedValueOnce()
    channelApi.leave.mockRejectedValueOnce(new Error('退出失败'))
    await wrapper.findAll('button').find((b) => b.text() === '退出').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('退出失败')
    wrapper.unmount()
  })

  it('downloads file messages and reports download failures', async () => {
    const file_message = {
      id: 5,
      sender_id: 2,
      sender_name: 'Bob',
      content: 'report.txt',
      msg_type: 'file',
      attachments: [{ id: 44, original_name: 'report.txt' }],
      created_at: '2026-01-01T10:00:00',
    }
    messageApi.list.mockResolvedValue([file_message])
    request.get.mockImplementation((url) => {
      if (url === '/messages/files/44/download') return Promise.resolve('file')
      return Promise.resolve([])
    })
    const { wrapper } = await setupRoom()
    await wrapper.find('.file-link').trigger('click')
    await flushPromises()

    expect(request.get).toHaveBeenCalledWith('/messages/files/44/download', {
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
      id: 6,
      sender_id: 2,
      sender_name: 'Bob',
      content: 'dot.png',
      msg_type: 'file',
      attachments: [
        {
          id: 45,
          original_name: 'dot.png',
          mime_type: 'image/png',
          url: '/static/files/1/2026/0101/dot.png',
        },
      ],
      created_at: '2026-01-01T10:00:00',
    }
    messageApi.list.mockResolvedValue([image_message])
    const { wrapper } = await setupRoom()

    const img = wrapper.find('.image-preview')
    expect(img.exists()).toBe(true)
    expect(img.attributes('src')).toBe('/static/files/1/2026/0101/dot.png')
    expect(img.attributes('alt')).toBe('dot.png')
    expect(img.attributes('loading')).toBe('lazy')

    // 断网且未缓存时浏览器会触发 error，此时退回文件名链接而不是留一张破图。
    await img.trigger('error')
    expect(wrapper.find('.image-preview').exists()).toBe(false)
    expect(wrapper.find('.file-link').text()).toContain('dot.png')
    wrapper.unmount()
  })

  it('uploads files and reports upload failures', async () => {
    const { wrapper } = await setupRoom()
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

  it('handles websocket errors, server errors and malformed payloads', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.fail()
    ws.receive({ type: 'error', message: '房间已关闭' })
    ws.receive({ type: 'pong' })
    ws.receive('not-json')
    ws.receive({ type: 'unknown' })
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith('房间已关闭')
    wrapper.unmount()
  })

  it('keeps the text and reports when HTTP fallback sending fails', async () => {
    messageApi.send.mockRejectedValue(new Error('发送受限'))
    const { wrapper } = await setupRoom()

    await wrapper.find('textarea').setValue('blocked')
    await wrapper.findAll('button').find((b) => b.text() === '发送').trigger('click')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('发送受限')
    expect(wrapper.find('textarea').element.value).toBe('blocked')
    wrapper.unmount()
  })

  it('navigates back to the welcome page', async () => {
    const { wrapper } = await setupRoom()
    await wrapper.findAll('button').find((b) => b.text() === '返回').trigger('click')

    expect(router.push).toHaveBeenCalledWith('/')
    wrapper.unmount()
  })

  it('falls back to defaults when joining or loading room details fails', async () => {
    channelApi.join.mockRejectedValue(new Error('房间已满'))
    channelApi.getDetail.mockRejectedValue(new Error('not found'))
    const { wrapper } = await setupRoom()

    expect(ElMessage.warning).toHaveBeenCalledWith('房间已满')
    expect(wrapper.text()).toContain('频道 #7')
    wrapper.unmount()
  })

  it('reinitialises when the route room changes', async () => {
    const { wrapper } = await setupRoom()
    channelApi.getDetail.mockResolvedValue({ id: 8, name: 'ops', owner_id: 2 })

    route.params.id = '8'
    await flushPromises()

    expect(channelApi.join).toHaveBeenCalledWith(8)
    expect(wrapper.text()).toContain('ops')
    expect(FakeWebSocket.latest.url).toContain('/ws/room/8')
    wrapper.unmount()
  })

  it('handles connected events without counts and messages without sender names', async () => {
    const { wrapper } = await setupRoom()
    const ws = FakeWebSocket.latest
    ws.open()

    ws.receive({ type: 'connected' })
    ws.receive({ type: 'online_count' })
    ws.receive({
      type: 'new_message',
      message: {
        id: 30,
        sender_id: 2,
        content: 'unknown sender',
        room_id: 7,
      },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('0 在线')
    expect(wrapper.text()).toContain('unknown sender')
    wrapper.unmount()
  })

  it('shows a fallback warning for websocket errors without a message', async () => {
    const { wrapper } = await setupRoom()
    FakeWebSocket.latest.open()
    FakeWebSocket.latest.receive({ type: 'error' })
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith('WebSocket 错误')
    wrapper.unmount()
  })

  it('ignores file messages without attachments', async () => {
    messageApi.list.mockResolvedValue([
      {
        id: 8,
        sender_id: 2,
        sender_name: 'Bob',
        content: 'plain.txt',
        msg_type: 'file',
        attachments: [],
        created_at: '',
      },
    ])
    const { wrapper } = await setupRoom()

    expect(wrapper.text()).toContain('📎 plain.txt')
    expect(wrapper.find('.file-link').exists()).toBe(false)
    wrapper.unmount()
  })

  it('opens the mobile actions menu and closes it on outside pointerdown', async () => {
    const { wrapper } = await setupRoom()

    expect(wrapper.find('.chat-more-btn').exists()).toBe(true)
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')

    await wrapper.find('.chat-more-btn').trigger('click')
    expect(wrapper.find('.chat-actions').classes()).toContain('mobile-open')
    expect(wrapper.find('.chat-mobile-only').text()).toContain('频道列表')

    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await flushPromises()
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')

    await wrapper.find('.chat-more-btn').trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')
    wrapper.unmount()
  })

  it('routes to the channel list from the mobile menu', async () => {
    const { wrapper } = await setupRoom()

    await wrapper.find('.chat-more-btn').trigger('click')
    await wrapper.find('.chat-mobile-only').trigger('click')

    expect(router.push).toHaveBeenCalledWith('/channels')
    expect(wrapper.find('.chat-actions').classes()).not.toContain('mobile-open')
    wrapper.unmount()
  })
})
