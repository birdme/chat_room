import request from './request'

export const channelApi = {
  list() {
    return request.get('/channels')
  },
  getDetail(id) {
    return request.get(`/channels/${id}`)
  },
  create(data) {
    return request.post('/channels', data)
  },
  update(id, data) {
    return request.put(`/channels/${id}`, data)
  },
  delete(id) {
    return request.delete(`/channels/${id}`)
  }
}
