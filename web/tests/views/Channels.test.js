import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const router = vi.hoisted(() => ({ push: vi.fn() }))
const channelApi = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  delete: vi.fn(),
}))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))
const ElMessageBox = vi.hoisted(() => ({ confirm: vi.fn() }))

vi.mock('vue-router', () => ({ useRouter: () => router }))
vi.mock('@/api/channel', () => ({ channelApi }))
vi.mock('element-plus', async () => {
  const {
    ElButtonStub,
    ElDialogStub,
    ElFormItemStub,
    ElFormStub,
    ElInputStub,
    ElTableColumnStub,
    ElTableStub,
  } = await import('../helpers/elementStubs')
  return {
    ElMessage,
    ElMessageBox,
    ElLoadingDirective: {
      mounted() {},
      updated() {},
      unmounted() {},
    },
    ElButton: ElButtonStub,
    ElDialog: ElDialogStub,
    ElForm: ElFormStub,
    ElFormItem: ElFormItemStub,
    ElInput: ElInputStub,
    ElTable: ElTableStub,
    ElTableColumn: ElTableColumnStub,
  }
})

import Channels from '@/views/Channels.vue'

const rows = [
  {
    id: 7,
    name: 'general',
    description: '默认频道',
    member_count: 3,
  },
]

function mountChannels() {
  return mount(Channels)
}

function findButton(wrapper, text) {
  return wrapper.findAll('button').find((button) => button.text() === text)
}

describe('Channels', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    window.innerWidth = 1024
    channelApi.list.mockResolvedValue(rows)
    channelApi.create.mockResolvedValue({ id: 8 })
    channelApi.delete.mockResolvedValue({})
    ElMessageBox.confirm.mockResolvedValue()
  })

  it('loads and renders the channel table', async () => {
    const wrapper = mountChannels()
    await flushPromises()

    expect(channelApi.list).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('general')
    expect(wrapper.text()).toContain('默认频道')
    expect(wrapper.text()).toContain('3')
    wrapper.unmount()
  })

  it('renders mobile cards instead of the table under 768px', async () => {
    window.innerWidth = 375
    const wrapper = mountChannels()
    await flushPromises()

    expect(wrapper.find('.channel-cards').exists()).toBe(true)
    expect(wrapper.find('.el-table-stub').exists()).toBe(false)
    expect(wrapper.find('.channel-card').text()).toContain('general')
    wrapper.unmount()
  })

  it('shows an error and an empty table when loading fails', async () => {
    channelApi.list.mockRejectedValue(new Error('数据库不可用'))
    const wrapper = mountChannels()
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('数据库不可用')
    wrapper.unmount()
  })

  it('enters the selected channel', async () => {
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '进入').trigger('click')

    expect(router.push).toHaveBeenCalledWith('/chat/7')
    wrapper.unmount()
  })

  it('creates a channel, resets the form and reloads the list', async () => {
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '创建频道').trigger('click')
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('random')
    await inputs[1].setValue('闲聊')
    await findButton(wrapper, '确定').trigger('click')
    await flushPromises()

    expect(channelApi.create).toHaveBeenCalledWith({
      name: 'random',
      description: '闲聊',
    })
    expect(ElMessage.success).toHaveBeenCalledWith('创建成功')
    expect(channelApi.list).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('refuses to create a channel without a name', async () => {
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '创建频道').trigger('click')
    await findButton(wrapper, '确定').trigger('click')

    expect(ElMessage.warning).toHaveBeenCalledWith('请输入频道名称')
    expect(channelApi.create).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('reports creation failures', async () => {
    channelApi.create.mockRejectedValue(new Error('名称已存在'))
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '创建频道').trigger('click')
    await wrapper.findAll('textarea')[0].setValue('general')
    await findButton(wrapper, '确定').trigger('click')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('名称已存在')
    wrapper.unmount()
  })

  it('deletes a channel after confirmation and reloads', async () => {
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '删除').trigger('click')
    await flushPromises()

    expect(ElMessageBox.confirm).toHaveBeenCalled()
    expect(channelApi.delete).toHaveBeenCalledWith(7)
    expect(ElMessage.success).toHaveBeenCalledWith('删除成功')
    expect(channelApi.list).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('keeps quiet when the delete confirmation is cancelled', async () => {
    ElMessageBox.confirm.mockRejectedValue('cancel')
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '删除').trigger('click')
    await flushPromises()

    expect(channelApi.delete).not.toHaveBeenCalled()
    expect(ElMessage.error).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('reports delete failures', async () => {
    channelApi.delete.mockRejectedValue(new Error('没有权限'))
    const wrapper = mountChannels()
    await flushPromises()

    await findButton(wrapper, '删除').trigger('click')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('没有权限')
    wrapper.unmount()
  })
})
