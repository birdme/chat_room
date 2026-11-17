import request from './request'

export const userApi = {
  changePassword(params) {
    return request.put('/user/password', params)
  },
  getProfile() {
    return request.get('/user/profile')
  }
}
