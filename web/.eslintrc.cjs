module.exports = {
  root: true,
  env: {
    browser: true,
    es2022: true,
    node: true,
  },
  extends: [
    'eslint:recommended',
    'plugin:vue/vue3-essential',
  ],
  parserOptions: {
    ecmaVersion: 'latest',
    sourceType: 'module',
  },
  globals: {
    // Vite define 注入的构建版本号。
    __APP_VERSION__: 'readonly',
  },
  rules: {
    'no-unused-vars': ['warn', { argsIgnorePattern: '^_' }],
    // 项目页面文件名即路由组件名（Login/ChatRoom 等），强制双词命名
    // 会要求给所有路由页面改名，收益很低。
    'vue/multi-word-component-names': 'off',
  },
}
