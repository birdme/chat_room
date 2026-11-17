import request from './request'

export const messageApi = {
  list(channelId) {
    return request.get(`/channels/${channelId}/messages`)
  },
  send(channelId, content) {
    return request.post(`/channels/${channelId}/messages`, { content })
  },
  delete(channelId, messageId) {
    return request.delete(`/channels/${channelId}/messages/${messageId}`)
  }
}
