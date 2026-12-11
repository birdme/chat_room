import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const authApi = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('@/api/auth', () => ({ authApi }))

import { useUserStore } from '@/stores/user'

const user = { id: 1, username: 'alice@example.com', nickname: 'Alice' }

describe('user store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('restores login state from localStorage', () => {
    localStorage.setItem('token', 'saved-token')
    localStorage.setItem('currentUser', JSON.stringify(user))

    const store = useUserStore()

    expect(store.token).toBe('saved-token')
    expect(store.current_user).toEqual(user)
    expect(store.is_logged_in).toBe(true)
  })

  it('login persists token and user and returns true', async () => {
    authApi.login.mockResolvedValue({ access_token: 'jwt-token', user })
    const store = useUserStore()

    await expect(store.login('alice@example.com', 'password123')).resolves.toBe(true)

    expect(authApi.login).toHaveBeenCalledWith({
      email: 'alice@example.com',
      password: 'password123',
    })
    expect(store.token).toBe('jwt-token')
    expect(store.current_user).toEqual(user)
    expect(localStorage.getItem('token')).toBe('jwt-token')
    expect(JSON.parse(localStorage.getItem('currentUser'))).toEqual(user)
  })

  it('register persists the new session', async () => {
    authApi.register.mockResolvedValue({ access_token: 'register-token', user })
    const store = useUserStore()

    await expect(
      store.register({
        username: 'alice@example.com',
        email: 'alice@example.com',
        password: 'password123',
        nickname: 'Alice',
      })
    ).resolves.toBe(true)

    expect(store.is_logged_in).toBe(true)
    expect(localStorage.getItem('token')).toBe('register-token')
    expect(JSON.parse(localStorage.getItem('currentUser'))).toEqual(user)
  })

  it('logout invalidates the server session and clears local state', async () => {
    authApi.logout.mockResolvedValue({})
    localStorage.setItem('token', 'jwt-token')
    localStorage.setItem('currentUser', JSON.stringify(user))
    const store = useUserStore()

    await store.logout()

    expect(authApi.logout).toHaveBeenCalledTimes(1)
    expect(store.token).toBe('')
    expect(store.current_user).toBeNull()
    expect(store.is_logged_in).toBe(false)
    expect(localStorage.getItem('token')).toBeNull()
    expect(localStorage.getItem('currentUser')).toBeNull()
  })

  it('still clears local state when the logout request fails', async () => {
    authApi.logout.mockRejectedValue(new Error('network down'))
    localStorage.setItem('token', 'jwt-token')
    const store = useUserStore()

    await expect(store.logout()).resolves.toBeUndefined()

    expect(store.is_logged_in).toBe(false)
    expect(localStorage.getItem('token')).toBeNull()
  })
})
