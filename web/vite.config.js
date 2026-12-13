import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { VitePWA } from 'vite-plugin-pwa'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'

const package_json = JSON.parse(
  readFileSync(new URL('./package.json', import.meta.url), 'utf8')
)

export default defineConfig({
  define: {
    __APP_VERSION__: JSON.stringify(package_json.version),
  },
  plugins: [
    vue(),
    // Element Plus 按需引入：只有模板里实际用到的组件才会进入产物。
    Components({
      resolvers: [ElementPlusResolver()],
      dts: false
    }),
    // manifest / 图标由 web/public 静态提供，这里只负责生成 SW，避免两份 manifest 来源。
    VitePWA({
      registerType: 'prompt',
      injectRegister: false,
      strategies: 'generateSW',
      manifest: false,
      devOptions: {
        enabled: false
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,svg,png,ico,woff2}'],
        cleanupOutdatedCaches: true,
        // 首次安装后立即接管页面，保证“第一次访问 + 离线刷新”也有应用壳；
        // 更新仍由 prompt 模式控制，未点击“立即更新”前 waiting SW 不会激活。
        clientsClaim: true,
        skipWaiting: false,
        navigateFallback: 'index.html',
        navigateFallbackDenylist: [/^\/api\//, /^\/ws\//, /^\/static\//, /^\/docs\//],
        runtimeCaching: [
          // 聊天 API 一律走网络：缓存会串号，且离线时前端已明确禁用相关操作。
          {
            urlPattern: ({ url }) => url.pathname.startsWith('/api/'),
            handler: 'NetworkOnly',
            method: 'GET'
          },
          // 上传图片/附件缩略图：URL 为 /static/files/...，没有固定扩展名，只能按路径前缀匹配。
          {
            urlPattern: ({ url }) =>
              url.origin === self.location.origin && url.pathname.startsWith('/static/'),
            handler: 'CacheFirst',
            options: {
              cacheName: 'chat-runtime-assets-v1',
              expiration: {
                maxEntries: 80,
                maxAgeSeconds: 30 * 24 * 60 * 60,
                // ExpirationPlugin 的选项：配额不足时优先清理本缓存。
                purgeOnQuotaError: true
              },
              cacheableResponse: { statuses: [0, 200] }
            }
          },
          // 同源字体（Element Plus 图标字体等）：可重验证，最多缓存 30 天。
          {
            urlPattern: ({ request, url }) =>
              request.destination === 'font' &&
              url.origin === self.location.origin &&
              !url.pathname.startsWith('/static/'),
            handler: 'StaleWhileRevalidate',
            options: {
              cacheName: 'chat-runtime-fonts-v1',
              expiration: { maxEntries: 20, maxAgeSeconds: 30 * 24 * 60 * 60 },
              cacheableResponse: { statuses: [0, 200] }
            }
          }
        ]
      }
    })
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  test: {
    environment: 'jsdom',
    globals: true,
    css: false,
    server: {
      deps: {
        inline: ['element-plus']
      }
    },
    setupFiles: ['./tests/setup.js'],
    include: ['tests/**/*.test.js']
  },
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on('proxyReq', (proxyReq, req) => {
            proxyReq.setHeader('X-Forwarded-For', req.socket.remoteAddress || '127.0.0.1')
            proxyReq.setHeader('X-Forwarded-Proto', 'http')
          })
        }
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true
      }
    }
  }
})
