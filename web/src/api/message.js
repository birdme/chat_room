import request from './request'

export const messageApi = {
  list(channelId) {
    return request.get('/messages/room/' + channelId)
  },
  send(channelId, content) {
    return request.post('/messages', { room_id: channelId, content })
  },
  delete(channelId, messageId) {
    return request.delete('/messages/' + messageId)
  }
}
