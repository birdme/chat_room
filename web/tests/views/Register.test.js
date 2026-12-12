import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const router = vi.hoisted(() => ({ push: vi.fn() }))
const authApi = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
}))
const ElMessage = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
}))
const validation = vi.hoisted(() => ({ valid: true }))

vi.mock('vue-router', () => ({ useRouter: () => router }))
vi.mock('@/api/auth', () => ({ authApi }))
vi.mock('element-plus', async () => {
  const { h } = await import('vue')
  const { ElButtonStub, ElInputStub } = await import('../helpers/elementStubs')
  const ElForm = {
    name: 'ElForm',
    props: {
      model: { type: Object, default: () => ({}) },
      rules: { type: Object, default: () => ({}) },
    },
    setup(_, { expose, slots, attrs }) {
      expose({ validate: () => Promise.resolve(validation.valid) })
      return () =>
        h(
          'form',
          {
            ...attrs,
            onSubmit: (event) => {
              event.preventDefault()
              attrs.onSubmit?.(event)
            },
          },
          slots.default?.()
        )
    },
  }
  const ElFormItem = {
    name: 'ElFormItem',
    props: { label: { type: String, default: '' } },
    setup(_, { slots }) {
      return () => h('div', { class: 'el-form-item' }, slots.default?.())
    },
  }
  return {
    ElMessage,
    ElForm,
    ElFormItem,
    ElButton: ElButtonStub,
    ElInput: ElInputStub,
  }
})

import Register from '@/views/Register.vue'
import { useUserStore } from '@/stores/user'

function mountRegister(validateResult = true) {
  validation.valid = validateResult
  const pinia = createPinia()
  const wrapper = mount(Register, {
    global: {
      plugins: [pinia],
      stubs: {
        'router-link': { template: '<a><slot /></a>' },
      },
    },
  })
  return { wrapper, pinia }
}

describe('Register', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    authApi.register.mockResolvedValue({
      access_token: 'register-token',
      user: { id: 2, username: 'bob@example.com', nickname: 'Bob' },
    })
  })

  it('registers, persists the session and navigates home', async () => {
    const { wrapper, pinia } = mountRegister()
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('bob@example.com')
    await inputs[1].setValue('password123')
    await inputs[2].setValue('password123')
    await inputs[3].setValue('Bob')

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(router.push).toHaveBeenCalledWith('/'))

    expect(authApi.register).toHaveBeenCalledWith({
      username: 'bob@example.com',
      password: 'password123',
      email: 'bob@example.com',
      nickname: 'Bob',
    })
    expect(useUserStore(pinia).is_logged_in).toBe(true)
    expect(ElMessage.success).toHaveBeenCalledWith('注册成功')
    wrapper.unmount()
  })

  it('omits an empty nickname', async () => {
    const { wrapper } = mountRegister()
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('bob@example.com')
    await inputs[1].setValue('password123')
    await inputs[2].setValue('password123')

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(authApi.register).toHaveBeenCalled())

    expect(authApi.register.mock.calls[0][0].nickname).toBeUndefined()
    wrapper.unmount()
  })

  it('shows the server error and stays logged out', async () => {
    authApi.register.mockRejectedValue(new Error('邮箱已被注册'))
    const { wrapper, pinia } = mountRegister()
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('bob@example.com')
    await inputs[1].setValue('password123')
    await inputs[2].setValue('password123')

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() =>
      expect(ElMessage.error).toHaveBeenCalledWith('邮箱已被注册')
    )

    expect(router.push).not.toHaveBeenCalled()
    expect(useUserStore(pinia).is_logged_in).toBe(false)
    wrapper.unmount()
  })

  it('does not call the API when form validation fails', async () => {
    const { wrapper } = mountRegister(false)
    const inputs = wrapper.findAll('textarea')
    await inputs[0].setValue('bob@example.com')
    await inputs[1].setValue('password123')
    await inputs[2].setValue('password123')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(authApi.register).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('exposes working email and confirmation validators', async () => {
    const { wrapper } = mountRegister()
    const form = wrapper.findComponent({ name: 'ElForm' })
    const rules = form.props('rules')
    const email_rule = rules.username.find((r) => r.validator).validator
    const confirm_rule = rules.confirmPassword.find((r) => r.validator).validator

    expect(() => email_rule({}, '', (err) => {
      if (!err) throw new Error('expected email required error')
    })).not.toThrow()
    expect(() => email_rule({}, 'bad-email', (err) => {
      if (!err) throw new Error('expected email format error')
    })).not.toThrow()
    expect(() => email_rule({}, 'ok@example.com', (err) => {
      if (err) throw err
    })).not.toThrow()

    const inputs = wrapper.findAll('textarea')
    await inputs[1].setValue('password123')
    expect(() => confirm_rule({}, 'password123', (err) => {
      if (err) throw err
    })).not.toThrow()
    expect(() => confirm_rule({}, 'different', (err) => {
      if (!err) throw new Error('expected mismatch error')
    })).not.toThrow()
    wrapper.unmount()
  })
})
