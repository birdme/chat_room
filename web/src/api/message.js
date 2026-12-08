import request from './request'

export const messageApi = {
  list(room_id, params = {}) {
    return request.get('/messages/room/' + room_id, { params })
  },
  listPrivate(private_chat_id, params = {}) {
    return request.get('/messages/private/' + private_chat_id, { params })
  },
  send(room_id, content) {
    return request.post('/messages', { room_id, content })
  },
  delete(message_id) {
    return request.delete('/messages/' + message_id)
  }
}
