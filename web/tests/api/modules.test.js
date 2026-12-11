import { beforeEach, describe, expect, it, vi } from 'vitest'

const request = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  delete: vi.fn(),
}))

vi.mock('@/api/request', () => ({ default: request }))

import { authApi } from '@/api/auth'
import { channelApi } from '@/api/channel'
import { messageApi } from '@/api/message'

describe('api modules', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    request.get.mockResolvedValue({})
    request.post.mockResolvedValue({})
    request.put.mockResolvedValue({})
    request.delete.mockResolvedValue({})
  })

  it('maps auth endpoints', () => {
    authApi.login({ email: 'a@b.com', password: 'password123' })
    authApi.register({ username: 'a@b.com', password: 'password123' })
    authApi.logout()

    expect(request.post).toHaveBeenNthCalledWith(1, '/auth/login', {
      email: 'a@b.com',
      password: 'password123',
    })
    expect(request.post).toHaveBeenNthCalledWith(2, '/auth/register', {
      username: 'a@b.com',
      password: 'password123',
    })
    expect(request.post).toHaveBeenNthCalledWith(3, '/sessions/logout')
  })

  it('maps room and invite endpoints', () => {
    channelApi.list()
    channelApi.getDetail(7)
    channelApi.join(7)
    channelApi.leave(7)
    channelApi.create({ name: 'general' })
    channelApi.update(7, { name: 'renamed' })
    channelApi.delete(7)
    channelApi.listInvites()
    channelApi.inviteMember(7, 3)
    channelApi.acceptInvite(11)
    channelApi.rejectInvite(12)

    expect(request.get).toHaveBeenNthCalledWith(1, '/rooms')
    expect(request.get).toHaveBeenNthCalledWith(2, '/rooms/7')
    expect(request.post).toHaveBeenNthCalledWith(1, '/rooms/7/join')
    expect(request.post).toHaveBeenNthCalledWith(2, '/rooms/7/leave')
    expect(request.post).toHaveBeenNthCalledWith(3, '/rooms', { name: 'general' })
    expect(request.put).toHaveBeenCalledWith('/rooms/7', { name: 'renamed' })
    expect(request.delete).toHaveBeenCalledWith('/rooms/7')
    expect(request.get).toHaveBeenNthCalledWith(3, '/rooms/invites')
    expect(request.post).toHaveBeenNthCalledWith(4, '/rooms/7/invites', {
      invitee_id: 3,
    })
    expect(request.post).toHaveBeenNthCalledWith(5, '/rooms/invites/11/accept')
    expect(request.post).toHaveBeenNthCalledWith(6, '/rooms/invites/12/reject')
  })

  it('maps message endpoints', () => {
    messageApi.list(7, { skip: 50, limit: 50 })
    messageApi.listPrivate(42, { skip: 0, limit: 100 })
    messageApi.send(7, 'hello')
    messageApi.delete(99)

    expect(request.get).toHaveBeenNthCalledWith(1, '/messages/room/7', {
      params: { skip: 50, limit: 50 },
    })
    expect(request.get).toHaveBeenNthCalledWith(2, '/messages/private/42', {
      params: { skip: 0, limit: 100 },
    })
    expect(request.post).toHaveBeenCalledWith('/messages', {
      room_id: 7,
      content: 'hello',
    })
    expect(request.delete).toHaveBeenCalledWith('/messages/99')
  })
})
