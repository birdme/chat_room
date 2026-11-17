import request from './request'

export const friendApi = {
  list() {
    return request.get('/friends')
  },
  listRequests() {
    return request.get('/friends/requests')
  },
  search(username) {
    return request.get('/friends/search', { params: { username } })
  },
  sendRequest(username) {
    return request.post('/friends/requests', { username })
  },
  accept(requestId) {
    return request.put(`/friends/requests/${requestId}/accept`)
  },
  reject(requestId) {
    return request.put(`/friends/requests/${requestId}/reject`)
  },
  remove(friendId) {
    return request.delete(`/friends/${friendId}`)
  }
}
