import request from './request'

export const channelApi = {
  list() {
    return request.get('/rooms')
  },
  getDetail(id) {
    return request.get('/rooms/' + id)
  },
  join(id) {
    return request.post('/rooms/' + id + '/join')
  },
  leave(id) {
    return request.post('/rooms/' + id + '/leave')
  },
  create(data) {
    return request.post('/rooms', data)
  },
  update(id, data) {
    return request.put('/rooms/' + id, data)
  },
  delete(id) {
    return request.delete('/rooms/' + id)
  },
  listInvites() {
    return request.get('/rooms/invites')
  },
  inviteMember(roomId, inviteeId) {
    return request.post(`/rooms/${roomId}/invites`, { invitee_id: inviteeId })
  },
  acceptInvite(inviteId) {
    return request.post(`/rooms/invites/${inviteId}/accept`)
  },
  rejectInvite(inviteId) {
    return request.post(`/rooms/invites/${inviteId}/reject`)
  }
}
