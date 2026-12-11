import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const push = vi.hoisted(() => vi.fn())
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

vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/auth', () => ({ authApi }))
vi.mock('element-plus', async () => {
  const { h } = await import('vue')
  const ElForm = {
    name: 'ElForm',
    setup(_, { expose, slots }) {
      expose({ validate: () => Promise.resolve(validation.valid) })
      return () =>
        h(
          'form',
          { onSubmit: (event) => event.preventDefault() },
          slots.default?.()
        )
    },
  }
  const ElFormItem = {
    name: 'ElFormItem',
    setup(_, { slots }) {
      return () => h('div', { class: 'el-form-item' }, slots.default?.())
    },
  }
  const ElInput = {
    name: 'ElInput',
    props: { modelValue: { type: [String, Number], default: '' } },
    emits: ['update:modelValue'],
    setup(props, { emit }) {
      return () =>
        h('input', {
          value: props.modelValue,
          onInput: (event) => emit('update:modelValue', event.target.value),
        })
    },
  }
  const ElButton = {
    name: 'ElButton',
    setup(_, { slots }) {
      return () => h('button', { type: 'submit' }, slots.default?.())
    },
  }
  return { ElMessage, ElForm, ElFormItem, ElInput, ElButton }
})

import Login from '@/views/Login.vue'
import { useUserStore } from '@/stores/user'

function mountLogin(validateResult = true) {
  validation.valid = validateResult
  const pinia = createPinia()
  const wrapper = mount(Login, {
    global: {
      plugins: [pinia],
      stubs: {
        'router-link': { template: '<a><slot /></a>' },
      },
    },
  })
  return { wrapper, pinia }
}

describe('Login', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    authApi.login.mockResolvedValue({
      access_token: 'jwt-token',
      user: { id: 1, username: 'alice@example.com', nickname: 'Alice' },
    })
  })

  it('logs in and navigates to the app root on success', async () => {
    const { wrapper, pinia } = mountLogin()
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('alice@example.com')
    await inputs[1].setValue('password123')

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith('/'))

    expect(authApi.login).toHaveBeenCalledWith({
      email: 'alice@example.com',
      password: 'password123',
    })
    expect(useUserStore(pinia).is_logged_in).toBe(true)
    expect(ElMessage.success).toHaveBeenCalledWith('登录成功')
    wrapper.unmount()
  })

  it('shows the server error and keeps the user logged out', async () => {
    authApi.login.mockRejectedValue(new Error('账号或密码错误'))
    const { wrapper, pinia } = mountLogin()
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('alice@example.com')
    await inputs[1].setValue('wrong-pass')

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() =>
      expect(ElMessage.error).toHaveBeenCalledWith('账号或密码错误')
    )

    expect(push).not.toHaveBeenCalled()
    expect(useUserStore(pinia).is_logged_in).toBe(false)
    wrapper.unmount()
  })

  it('does not call the API when form validation fails', async () => {
    const { wrapper } = mountLogin(false)
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('alice@example.com')
    await inputs[1].setValue('password123')

    await wrapper.find('form').trigger('submit')

    expect(authApi.login).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
