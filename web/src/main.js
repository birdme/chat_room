import { createApp } from 'vue'
import { createPinia } from 'pinia'
// ElMessage / ElMessageBox 是函数式调用，不在模板标签中，需显式引入样式。
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import App from './App.vue'
import router from './router'
import './styles/app.css'
import { installMobileViewport } from './utils/mobileViewport'
import { registerServiceWorker } from './pwa/registerServiceWorker'

const app = createApp(App)

app.use(createPinia())
app.use(router)

installMobileViewport()

app.mount('#app')

// 首屏挂载完成后再注册 SW：失败只记录状态，不影响应用使用。
registerServiceWorker()
