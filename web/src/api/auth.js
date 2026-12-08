import request from './request'

export const authApi = {
  login(params) {
    return request.post('/auth/login', params)
  },
  register(params) {
    return request.post('/auth/register', params)
  },
  logout() {
    return request.post('/sessions/logout')
  }
}
