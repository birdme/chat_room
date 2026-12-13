import { beforeEach, describe, expect, it, vi } from 'vitest'

const handlers = vi.hoisted(() => ({
  request: null,
  response_success: null,
  response_error: null,
}))

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => ({
      interceptors: {
        request: {
          use: vi.fn((handler) => {
            handlers.request = handler
          }),
        },
        response: {
          use: vi.fn((success, error) => {
            handlers.response_success = success
            handlers.response_error = error
          }),
        },
      },
    })),
  },
}))

import request from '@/api/request'

describe('api request client', () => {
  beforeEach(() => {
    localStorage.clear()
    window.history.replaceState({}, '', '/')
  })

  it('injects the bearer token into outgoing requests', () => {
    localStorage.setItem('token', 'jwt-token')

    const config = handlers.request({ headers: {} })

    expect(config.headers.Authorization).toBe('Bearer jwt-token')
    expect(request).toBeDefined()
  })

  it('does not add an Authorization header without a token', () => {
    const config = handlers.request({ headers: {} })

    expect(config.headers.Authorization).toBeUndefined()
  })

  it('unwraps response data', () => {
    const payload = { id: 1, name: 'general' }

    expect(handlers.response_success({ data: payload })).toBe(payload)
  })

  it('uses the backend error message and rejects with an Error', async () => {
    const error = {
      response: { status: 400, data: { message: '聊天室已满' } },
      message: 'Request failed',
    }

    await expect(handlers.response_error(error)).rejects.toThrow('聊天室已满')
  })

  it('falls back to a friendly message for network errors', async () => {
    await expect(
      handlers.response_error(new Error('Network Error'))
    ).rejects.toThrow('无法连接服务器，请稍后重试')
  })

  it('rejects immediately without a request when the browser is offline', async () => {
    const on_line = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false)

    await expect(handlers.request({ headers: {} })).rejects.toThrow('网络已断开')
    await expect(
      handlers.response_error(new Error('Network Error'))
    ).rejects.toThrow('网络已断开')

    on_line.mockRestore()
  })

  it('clears the session and redirects to login on 401', async () => {
    localStorage.setItem('token', 'expired')
    localStorage.setItem('currentUser', '{"id":1}')
    const error = {
      response: { status: 401, data: { message: '登录已过期' } },
      message: 'Unauthorized',
    }

    await expect(handlers.response_error(error)).rejects.toThrow('登录已过期')

    expect(localStorage.getItem('token')).toBeNull()
    expect(localStorage.getItem('currentUser')).toBeNull()
    expect(window.location.hash).toBe('#/login')
  })
})
