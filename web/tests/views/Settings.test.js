import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const router = vi.hoisted(() => ({ push: vi.fn() }))
const userApi = vi.hoisted(() => ({
  changePassword: vi.fn(),
  getProfile: vi.fn(),
}))
const authApi = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
}))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))
const ElMessageBox = vi.hoisted(() => ({ confirm: vi.fn() }))

vi.mock('vue-router', () => ({ useRouter: () => router }))
vi.mock('@/api/user', () => ({ userApi }))
vi.mock('@/api/auth', () => ({ authApi }))
vi.mock('element-plus', async () => {
  const {
    ElButtonStub,
    ElCardStub,
    ElDescriptionsItemStub,
    ElDescriptionsStub,
    ElFormItemStub,
    ElFormStub,
    ElInputStub,
  } = await import('../helpers/elementStubs')
  return {
    ElMessage,
    ElMessageBox,
    ElButton: ElButtonStub,
    ElCard: ElCardStub,
    ElDescriptions: ElDescriptionsStub,
    ElDescriptionsItem: ElDescriptionsItemStub,
    ElForm: ElFormStub,
    ElFormItem: ElFormItemStub,
    ElInput: ElInputStub,
  }
})

import Settings from '@/views/Settings.vue'
import { useUserStore } from '@/stores/user'
import { pwaState } from '@/pwa/pwaState'

function mountSettings(current_user = null) {
  const pinia = createPinia()
  const wrapper = mount(Settings, {
    global: { plugins: [pinia] },
  })
  useUserStore(pinia).current_user = current_user
  return { wrapper, pinia }
}

function findButton(wrapper, text) {
  return wrapper.findAll('button').find((button) => button.text() === text)
}

describe('Settings', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    pwaState.need_refresh = false
    pwaState.update_postponed = false
    userApi.changePassword.mockResolvedValue({})
    authApi.logout.mockResolvedValue({})
    ElMessageBox.confirm.mockResolvedValue()
  })

  it('renders the current account details', async () => {
    const { wrapper } = mountSettings({
      id: 1,
      username: 'alice@example.com',
      nickname: 'Alice',
    })
    await flushPromises()

    expect(wrapper.text()).toContain('alice@example.com')
    expect(wrapper.text()).toContain('Alice')
    wrapper.unmount()
  })

  it('falls back to a dash when the nickname is missing', async () => {
    const { wrapper } = mountSettings({
      id: 1,
      username: 'alice@example.com',
    })
    await flushPromises()

    expect(wrapper.text()).toContain('-')
    wrapper.unmount()
  })

  it('changes the password and clears the form', async () => {
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('old-secret')
    await inputs[1].setValue('new-secret')
    await inputs[2].setValue('new-secret')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(userApi.changePassword).toHaveBeenCalledWith({
      oldPassword: 'old-secret',
      newPassword: 'new-secret',
    })
    expect(ElMessage.success).toHaveBeenCalledWith('密码修改成功')
    expect(wrapper.findAll('textarea').map((el) => el.element.value)).toEqual([
      '',
      '',
      '',
    ])
    wrapper.unmount()
  })

  it('reports password change failures', async () => {
    userApi.changePassword.mockRejectedValue(new Error('当前密码错误'))
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('wrong-secret')
    await inputs[1].setValue('new-secret')
    await inputs[2].setValue('new-secret')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(ElMessage.error).toHaveBeenCalledWith('当前密码错误')
    wrapper.unmount()
  })

  it('logs out after confirmation and navigates to login', async () => {
    const { wrapper, pinia } = mountSettings({
      id: 1,
      username: 'alice@example.com',
    })
    localStorage.setItem('token', 'jwt-token')
    await flushPromises()

    await findButton(wrapper, '退出登录').trigger('click')
    await flushPromises()

    expect(ElMessageBox.confirm).toHaveBeenCalled()
    expect(authApi.logout).toHaveBeenCalledTimes(1)
    expect(ElMessage.success).toHaveBeenCalledWith('已退出')
    expect(router.push).toHaveBeenCalledWith('/login')
    expect(useUserStore(pinia).is_logged_in).toBe(false)
    wrapper.unmount()
  })

  it('does not log out when the confirmation is cancelled', async () => {
    ElMessageBox.confirm.mockRejectedValue('cancel')
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()

    await findButton(wrapper, '退出登录').trigger('click')
    await flushPromises()

    expect(authApi.logout).not.toHaveBeenCalled()
    expect(router.push).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('exposes the confirm-password validator', async () => {
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()
    const form = wrapper.findComponent({ name: 'ElForm' })
    const rule = form.props('rules').confirmPassword.find((r) => r.validator).validator
    const inputs = wrapper.findAll('textarea')
    await inputs[1].setValue('new-secret')

    expect(() => rule({}, 'new-secret', (err) => {
      if (err) throw err
    })).not.toThrow()
    expect(() => rule({}, 'mismatch', (err) => {
      if (!err) throw new Error('expected mismatch error')
    })).not.toThrow()
    wrapper.unmount()
  })

  it('shows the build version on the install card', async () => {
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()

    expect(wrapper.text()).toMatch(/当前版本 v\d+\.\d+\.\d+/)
    wrapper.unmount()
  })

  it('reopens the update badge from settings when a refresh is pending', async () => {
    pwaState.need_refresh = true
    pwaState.update_postponed = true
    const { wrapper } = mountSettings({ id: 1, username: 'alice@example.com' })
    await flushPromises()

    const link = findButton(wrapper, '发现新版本，去更新')
    expect(link).toBeTruthy()
    await link.trigger('click')

    expect(pwaState.update_postponed).toBe(false)
    expect(pwaState.need_refresh).toBe(true)
    wrapper.unmount()
    pwaState.need_refresh = false
  })
})
