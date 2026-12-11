import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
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
    localStorage.setItem('token', 'jwt-token')
    channelApi.join.mockResolvedValue({})
    channelApi.getDetail.mockResolvedValue({ id: 7, name: 'general', owner_id: 1 })
    request.get.mockResolvedValue([])
    request.put.mockResolvedValue({})
    messageApi.list.mockResolvedValue(history)
    messageApi.send.mockResolvedValue({})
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
})
