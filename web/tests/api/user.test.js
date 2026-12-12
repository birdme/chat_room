import { beforeEach, describe, expect, it, vi } from 'vitest'

const request = vi.hoisted(() => ({
  get: vi.fn(),
  put: vi.fn(),
}))

vi.mock('@/api/request', () => ({ default: request }))

import { userApi } from '@/api/user'

describe('user api', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    request.get.mockResolvedValue({})
    request.put.mockResolvedValue({})
  })

  it('maps camelCase password fields onto the backend snake_case contract', () => {
    userApi.changePassword({
      oldPassword: 'old-secret',
      newPassword: 'new-secret',
    })

    expect(request.put).toHaveBeenCalledWith('/auth/me', {
      password: 'new-secret',
      old_password: 'old-secret',
    })
  })

  it('loads the current profile', () => {
    userApi.getProfile()

    expect(request.get).toHaveBeenCalledWith('/auth/me')
  })
})
