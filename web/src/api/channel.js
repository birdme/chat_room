import request from './request'

export const channelApi = {
  list() {
    return request.get('/rooms')
  },
  getDetail(id) {
    return request.get('/rooms/' + id)
  },
  create(data) {
    return request.post('/rooms', data)
  },
  update(id, data) {
    return request.put('/rooms/' + id, data)
  },
  delete(id) {
    return request.delete('/rooms/' + id)
  }
}
