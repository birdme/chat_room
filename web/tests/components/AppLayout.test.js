import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { reactive } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const route = vi.hoisted(() => ({ current: null }))
const router = vi.hoisted(() => ({ push: vi.fn() }))
const channelApi = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  delete: vi.fn(),
  listInvites: vi.fn(),
  acceptInvite: vi.fn(),
  rejectInvite: vi.fn(),
}))
const request = vi.hoisted(() => ({ get: vi.fn() }))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))
const ElMessageBox = vi.hoisted(() => ({ confirm: vi.fn() }))
const authApi = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRoute: () => route.current,
  useRouter: () => router,
}))
vi.mock('@/api/channel', () => ({ channelApi }))
vi.mock('@/api/request', () => ({ default: request }))
vi.mock('@/api/auth', () => ({ authApi }))
vi.mock('@/composables/useGlobalNotifications', () => ({
  useGlobalNotifications: () => ({ connected: { value: true } }),
}))
vi.mock('element-plus', async () => {
  const stubs = await import('../helpers/elementStubs')
  return {
    ElMessage,
    ElMessageBox,
    ElButton: stubs.ElButtonStub,
    ElInput: stubs.ElInputStub,
    ElDialog: stubs.ElDialogStub,
    ElSelect: stubs.ElSelectStub,
    ElOption: stubs.ElOptionStub,
    ElBadge: stubs.ElBadgeStub,
    ElForm: stubs.ElFormStub,
    ElFormItem: stubs.ElFormItemStub,
    ElRadioGroup: stubs.ElRadioGroupStub,
    ElRadio: stubs.ElRadioStub,
    ElContainer: stubs.ElContainerStub,
    ElAside: stubs.ElAsideStub,
    ElMain: stubs.ElMainStub,
  }
})

import AppLayout from '@/components/AppLayout.vue'
import { useUserStore } from '@/stores/user'
import { useUnreadStore } from '@/stores/unread'

const rooms = [
  { id: 7, name: 'general', member_count: 5, online_count: 2, owner_id: 1 },
  { id: 8, name: 'ops', member_count: 3, online_count: 1, owner_id: 2 },
]
const active_sessions = [
  {
    user_id: 2,
    username: 'bob@example.com',
    nickname: 'Bob',
    is_online: true,
    terminal_count: 2,
  },
  {
    user_id: 3,
    username: 'carol@example.com',
    nickname: null,
    is_online: false,
    terminal_count: 0,
  },
]
const invites = [
  { id: 11, inviter_name: 'Bob', room_name: 'ops' },
]

function mountLayout() {
  const pinia = createPinia()
  const wrapper = mount(AppLayout, {
    global: {
      plugins: [pinia],
      stubs: {
        'router-view': { template: '<div class="routed-view">view</div>' },
      },
    },
  })
  const userStore = useUserStore(pinia)
  userStore.current_user = {
    id: 1,
    username: 'alice@example.com',
    nickname: 'Alice',
  }
  return { wrapper, pinia, userStore }
}

async function setupLayout() {
  const result = mountLayout()
  await flushPromises()
  return result
}

function findButton(wrapper, predicate) {
  return wrapper.findAll('button').find(predicate)
}

describe('AppLayout', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.current = reactive({ path: '/', params: {} })
    localStorage.clear()
    document.title = ''
    window.innerWidth = 1200
    localStorage.setItem('token', 'jwt-token')
    channelApi.list.mockResolvedValue(rooms)
    channelApi.listInvites.mockResolvedValue(invites)
    channelApi.create.mockResolvedValue({ id: 9 })
    channelApi.delete.mockResolvedValue({})
    channelApi.acceptInvite.mockResolvedValue({})
    channelApi.rejectInvite.mockResolvedValue({})
    request.get.mockImplementation((url) => {
      if (url === '/sessions/active') return Promise.resolve(active_sessions)
      if (url === '/sessions/active/2/terminals') {
        return Promise.resolve([
          { session_id: 's1', terminal_type: 'web', ip: '10.0.0.2' },
        ])
      }
      return Promise.resolve([])
    })
    ElMessageBox.confirm.mockResolvedValue()
    authApi.logout.mockResolvedValue({})
  })

  it('loads channels, active users and invites on mount', async () => {
    const { wrapper } = await setupLayout()

    expect(channelApi.list).toHaveBeenCalledTimes(1)
    expect(channelApi.listInvites).toHaveBeenCalledTimes(1)
    expect(request.get).toHaveBeenCalledWith('/sessions/active')
    expect(wrapper.text()).toContain('Alice')
    expect(wrapper.text()).toContain('Bob')
    expect(wrapper.text()).toContain('carol@example.com')
    expect(wrapper.text()).toContain('2 个终端')
    expect(wrapper.text()).toContain('邀请')
    expect(wrapper.find('.routed-view').exists()).toBe(true)
    wrapper.unmount()
  })

  it('sets the document title from the unread total', async () => {
    const { wrapper, pinia } = await setupLayout()
    const unread = useUnreadStore(pinia)

    unread.increment('room_7')
    await flushPromises()
    expect(document.title).toBe('(1) Chat Room')

    unread.clear('room_7')
    await flushPromises()
    expect(document.title).toBe('Chat Room')
    wrapper.unmount()
  })

  it('switches email display mode and persists it', async () => {
    const { wrapper } = await setupLayout()
    const select = wrapper.findComponent({ name: 'ElSelect' })

    select.vm.$emit('update:modelValue', 'username')
    await flushPromises()

    expect(localStorage.getItem('user_display_mode')).toBe('username')
    expect(wrapper.text()).toContain('bob@example.com')
    wrapper.unmount()
  })

  it('shows an empty state when there are no active users', async () => {
    request.get.mockImplementation((url) =>
      url === '/sessions/active' ? Promise.resolve([]) : Promise.resolve([])
    )
    const { wrapper } = await setupLayout()

    expect(wrapper.text()).toContain('暂无在线用户')
    wrapper.unmount()
  })

  it('opens a user private chat', async () => {
    const { wrapper } = await setupLayout()
    const bob = wrapper.findAll('.user-item')[0]

    await bob.trigger('click')

    expect(router.push).toHaveBeenCalledWith('/private/2')
    wrapper.unmount()
  })

  it('expands and collapses terminal details', async () => {
    const { wrapper } = await setupLayout()
    const terminalButton = findButton(wrapper, (b) => b.text().includes('2 个终端'))

    await terminalButton.trigger('click')
    await flushPromises()
    expect(request.get).toHaveBeenCalledWith('/sessions/active/2/terminals')
    expect(wrapper.text()).toContain('[web 10.0.0.2]')

    await terminalButton.trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('[web 10.0.0.2]')
    wrapper.unmount()
  })

  it('shows an empty terminal state when loading fails', async () => {
    request.get.mockImplementation((url) => {
      if (url === '/sessions/active') return Promise.resolve(active_sessions)
      return Promise.reject(new Error('offline'))
    })
    const { wrapper } = await setupLayout()
    const terminalButton = findButton(wrapper, (b) => b.text().includes('2 个终端'))

    await terminalButton.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('暂无活跃终端')
    wrapper.unmount()
  })

  it('opens, creates and enters a room', async () => {
    const { wrapper } = await setupLayout()
    const roomsTab = findButton(wrapper, (b) => b.text() === '聊天室')
    await roomsTab.trigger('click')

    expect(wrapper.text()).toContain('general')
    expect(wrapper.text()).toContain('5成员 / 2在线')
    const createButton = wrapper.find('.sidebar-panel .panel-header button')
    await createButton.trigger('click')
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('random')
    await inputs[1].setValue('闲聊')
    const confirm = findButton(wrapper, (b) => b.text() === '确定')
    await confirm.trigger('click')
    await flushPromises()

    expect(channelApi.create).toHaveBeenCalledWith({
      name: 'random',
      description: '闲聊',
      type: 'group',
    })
    expect(ElMessage.success).toHaveBeenCalledWith('创建成功')
    expect(router.push).toHaveBeenCalledWith('/chat/9')
    wrapper.unmount()
  })

  it('rejects room creation without a name', async () => {
    const { wrapper } = await setupLayout()
    await findButton(wrapper, (b) => b.text() === '聊天室').trigger('click')
    await wrapper.find('.sidebar-panel .panel-header button').trigger('click')
    await findButton(wrapper, (b) => b.text() === '确定').trigger('click')

    expect(ElMessage.warning).toHaveBeenCalledWith('请输入聊天室名称')
    expect(channelApi.create).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('reports room creation failures', async () => {
    channelApi.create.mockRejectedValue(new Error('创建受限'))
    const { wrapper } = await setupLayout()
    await findButton(wrapper, (b) => b.text() === '聊天室').trigger('click')
    await wrapper.find('.sidebar-panel .panel-header button').trigger('click')
    await wrapper.findAll('textarea')[0].setValue('random')
    await findButton(wrapper, (b) => b.text() === '确定').trigger('click')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('创建受限')
    wrapper.unmount()
  })

  it('navigates to a room when its row is clicked', async () => {
    const { wrapper } = await setupLayout()
    await findButton(wrapper, (b) => b.text() === '聊天室').trigger('click')

    await wrapper.findAll('.room-item')[1].trigger('click')

    expect(router.push).toHaveBeenCalledWith('/chat/8')
    wrapper.unmount()
  })

  it('deletes an owned room and leaves it when viewing it', async () => {
    route.current = reactive({ path: '/chat/7', params: { id: '7' } })
    const { wrapper } = await setupLayout()
    await wrapper.find('.room-delete-btn').trigger('click')
    await flushPromises()

    expect(ElMessageBox.confirm).toHaveBeenCalled()
    expect(channelApi.delete).toHaveBeenCalledWith(7)
    expect(router.push).toHaveBeenCalledWith('/')
    expect(ElMessage.success).toHaveBeenCalledWith('删除成功')
    wrapper.unmount()
  })

  it('ignores delete cancellation and reports delete failures', async () => {
    route.current = reactive({ path: '/chat/7', params: { id: '7' } })
    ElMessageBox.confirm.mockRejectedValueOnce('cancel')
    const { wrapper } = await setupLayout()
    await wrapper.find('.room-delete-btn').trigger('click')
    await flushPromises()
    expect(channelApi.delete).not.toHaveBeenCalled()
    expect(ElMessage.error).not.toHaveBeenCalled()

    channelApi.delete.mockRejectedValue(new Error('没有权限'))
    ElMessageBox.confirm.mockResolvedValueOnce()
    await wrapper.find('.room-delete-btn').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('没有权限')
    wrapper.unmount()
  })

  it('accepts and rejects room invites', async () => {
    const { wrapper } = await setupLayout()
    await findButton(wrapper, (b) => b.text() === '邀请').trigger('click')

    await findButton(wrapper, (b) => b.text() === '同意').trigger('click')
    await flushPromises()
    expect(channelApi.acceptInvite).toHaveBeenCalledWith(11)
    expect(ElMessage.success).toHaveBeenCalledWith('已加入聊天室')

    await findButton(wrapper, (b) => b.text() === '拒绝').trigger('click')
    await flushPromises()
    expect(channelApi.rejectInvite).toHaveBeenCalledWith(11)
    expect(ElMessage.success).toHaveBeenCalledWith('已拒绝邀请')
    wrapper.unmount()
  })

  it('reports invite handling failures', async () => {
    channelApi.acceptInvite.mockRejectedValue(new Error('邀请已过期'))
    channelApi.rejectInvite.mockRejectedValue(new Error('已经处理过了'))
    const { wrapper } = await setupLayout()
    await findButton(wrapper, (b) => b.text() === '邀请').trigger('click')

    await findButton(wrapper, (b) => b.text() === '同意').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('邀请已过期')

    await findButton(wrapper, (b) => b.text() === '拒绝').trigger('click')
    await flushPromises()
    expect(ElMessage.error).toHaveBeenCalledWith('已经处理过了')
    wrapper.unmount()
  })

  it('tolerates failed channel and invite refreshes', async () => {
    channelApi.list.mockRejectedValue(new Error('list failed'))
    channelApi.listInvites.mockRejectedValue(new Error('invite failed'))
    request.get.mockRejectedValue(new Error('sessions failed'))
    const { wrapper } = await setupLayout()

    expect(wrapper.text()).toContain('暂无在线用户')
    wrapper.unmount()
  })

  it('logs out after confirmation and navigates to login', async () => {
    const { wrapper, pinia } = await setupLayout()
    const logoutButton = findButton(
      wrapper,
      (b) => b.attributes('title') === '退出登录'
    )

    await logoutButton.trigger('click')
    await flushPromises()

    expect(authApi.logout).toHaveBeenCalledTimes(1)
    expect(ElMessage.success).toHaveBeenCalledWith('已退出')
    expect(router.push).toHaveBeenCalledWith('/login')
    expect(useUserStore(pinia).is_logged_in).toBe(false)
    wrapper.unmount()
  })

  it('opens settings from the header', async () => {
    const { wrapper } = await setupLayout()
    const settingsButton = findButton(
      wrapper,
      (b) => b.attributes('title') === '系统设置'
    )

    await settingsButton.trigger('click')

    expect(router.push).toHaveBeenCalledWith('/settings')
    wrapper.unmount()
  })

  it('selects the rooms tab when mounted inside a chat route', async () => {
    route.current = reactive({ path: '/chat/7', params: { id: '7' } })
    const { wrapper } = await setupLayout()

    expect(wrapper.find('.room-list').exists()).toBe(true)
    wrapper.unmount()
  })

  it('switches tabs when the route changes', async () => {
    const { wrapper } = await setupLayout()

    route.current.path = '/chat/7'
    await flushPromises()
    expect(wrapper.find('.room-list').exists()).toBe(true)

    route.current.path = '/private/2'
    await flushPromises()
    expect(wrapper.find('.user-list').exists()).toBe(true)
    wrapper.unmount()
  })

  it('toggles the sidebar and exposes the mobile open button', async () => {
    const { wrapper } = await setupLayout()
    expect(wrapper.find('.app-sidebar').classes()).not.toContain('hidden')

    await wrapper.find('.sidebar-toggle').trigger('click')
    expect(wrapper.find('.app-sidebar').classes()).toContain('hidden')
    expect(wrapper.find('.sidebar-open-btn').exists()).toBe(true)

    await wrapper.find('.sidebar-open-btn').trigger('click')
    expect(wrapper.find('.app-sidebar').classes()).not.toContain('hidden')
    wrapper.unmount()
  })

  it('shows hidden-panel unread badges and graceful empty data', async () => {
    channelApi.list.mockResolvedValue(null)
    channelApi.listInvites.mockResolvedValue(null)
    request.get.mockImplementation((url) =>
      url === '/sessions/active' ? Promise.resolve(null) : Promise.resolve(null)
    )
    const { wrapper, pinia } = await setupLayout()
    const unread = useUnreadStore(pinia)

    unread.increment('private_9')
    await findButton(wrapper, (b) => b.text() === '聊天室').trigger('click')
    await flushPromises()
    expect(wrapper.find('.tab-corner-badge').text()).toBe('1')
    expect(wrapper.text()).toContain('暂无聊天室')
    wrapper.unmount()
  })

  it('renders fallbacks for unknown users and missing invites', async () => {
    request.get.mockImplementation((url) =>
      url === '/sessions/active'
        ? Promise.resolve([
            { user_id: 2, username: 'bob@example.com', is_online: true, terminal_count: 2 },
          ])
        : Promise.resolve([{ terminal_type: 'cli', ip: '10.0.0.9' }])
    )
    const { wrapper } = await setupLayout()

    expect(wrapper.text()).toContain('bob@example.com')
    const terminalButton = findButton(wrapper, (b) => b.text().includes('2 个终端'))
    await terminalButton.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('[cli 10.0.0.9]')
    wrapper.unmount()
  })

  it('handles empty room creation and missing invite data', async () => {
    channelApi.listInvites.mockResolvedValue([])
    const { wrapper } = await setupLayout()

    channelApi.create.mockResolvedValue(null)
    await findButton(wrapper, (b) => b.text() === '聊天室').trigger('click')
    await wrapper.find('.sidebar-panel .panel-header button').trigger('click')
    await wrapper.findAll('textarea')[0].setValue('no-id')
    await findButton(wrapper, (b) => b.text() === '确定').trigger('click')
    await flushPromises()
    expect(router.push).not.toHaveBeenCalledWith('/chat/undefined')
    expect(wrapper.text()).not.toContain('暂无聊天室邀请')
    wrapper.unmount()
  })
})
