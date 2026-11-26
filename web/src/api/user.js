import request from './request'

export const userApi = {
  changePassword(params) {
    // 后端 PUT /api/auth/me 通过 UserUpdate 接受 password + old_password 字段
    return request.put('/auth/me', {
      password: params.newPassword,
      old_password: params.oldPassword
    })
  },
  getProfile() {
    return request.get('/auth/me')
  }
}
