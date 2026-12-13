<template>
  <div class="settings-page">
    <h2>系统设置</h2>

    <el-card class="settings-card">
      <template #header>
        <span>账号信息</span>
      </template>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="用户名">{{ userStore.current_user?.username }}</el-descriptions-item>
        <el-descriptions-item label="昵称">{{ userStore.current_user?.nickname || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card class="settings-card">
      <template #header>
        <span>修改密码</span>
      </template>
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        class="settings-form"
        @submit.prevent="handleChangePassword"
      >
        <el-form-item label="当前密码" prop="oldPassword">
          <el-input v-model="form.oldPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="form.newPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input v-model="form.confirmPassword" type="password" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" native-type="submit">
            修改密码
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="settings-card">
      <template #header>
        <span>安装应用</span>
      </template>
      <InstallPrompt variant="card" />
      <div class="app-version">
        当前版本 v{{ pwaState.version }}
        <el-button
          v-if="pwaState.need_refresh"
          link
          type="primary"
          @click="revealPwaUpdate"
        >
          发现新版本，去更新
        </el-button>
      </div>
      <div v-if="is_standalone" class="install-state">
        当前已从桌面图标以独立窗口运行。
      </div>
    </el-card>

    <div class="logout-section">
      <el-button type="danger" :icon="SwitchButton" @click="handleLogout">退出登录</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { SwitchButton } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { userApi } from '@/api/user'
import InstallPrompt from '@/components/InstallPrompt.vue'
import { useInstallPrompt } from '@/composables/useInstallPrompt'
import { pwaState, revealPwaUpdate } from '@/pwa/pwaState'

const router = useRouter()
const userStore = useUserStore()
const { is_standalone } = useInstallPrompt()

const formRef = ref(null)
const loading = ref(false)

const form = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: ''
})

const validateConfirm = (rule, value, callback) => {
  if (value !== form.newPassword) {
    callback(new Error('两次密码输入不一致'))
  } else {
    callback()
  }
}

const rules = {
  oldPassword: [
    { required: true, message: '请输入当前密码', trigger: 'blur' },
    { min: 6, max: 32, message: '长度在 6 到 32 个字符', trigger: 'blur' }
  ],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 32, message: '长度在 6 到 32 个字符', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' }
  ]
}

const handleChangePassword = async () => {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userApi.changePassword({
      oldPassword: form.oldPassword,
      newPassword: form.newPassword
    })
    ElMessage.success('密码修改成功')
    form.oldPassword = ''
    form.newPassword = ''
    form.confirmPassword = ''
  } catch (err) {
    ElMessage.error(err.message || '修改失败')
  } finally {
    loading.value = false
  }
}

const handleLogout = async () => {
  try {
    await ElMessageBox.confirm('确定退出登录？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    userStore.logout()
    ElMessage.success('已退出')
    router.push('/login')
  } catch {
    // cancelled
  }
}
</script>

<style scoped>
.settings-page {
  padding: 24px;
}
.settings-page h2 {
  margin-bottom: 20px;
  font-size: 22px;
  color: #303133;
}
.settings-card {
  margin-bottom: 20px;
}
.settings-form {
  max-width: 400px;
}
.install-state {
  font-size: 13px;
  color: #67c23a;
}
.app-version {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 13px;
  color: #909399;
}
.logout-section {
  margin-top: 32px;
}

@media (max-width: 768px) {
  .settings-page {
    padding: 16px 12px;
    padding-bottom: calc(24px + env(safe-area-inset-bottom, 0px));
    overflow-y: auto;
  }
  .settings-form {
    max-width: none;
  }
  .settings-card :deep(.el-card__body) {
    padding: 14px 12px;
  }
  /* Element Plus 行内 label-width 会压缩输入框，窄屏改为上下排列 */
  .settings-card :deep(.el-form-item) {
    display: block;
  }
  .settings-card :deep(.el-form-item__label) {
    display: block;
    width: auto !important;
    padding: 0 0 6px;
    text-align: left;
  }
  .settings-card :deep(.el-form-item__content) {
    margin-left: 0 !important;
  }
  .settings-card :deep(.el-form-item .el-button) {
    width: 100%;
  }
}
</style>
