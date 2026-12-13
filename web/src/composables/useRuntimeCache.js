/**
 * 运行时缓存命名与清理。
 *
 * Workbox 的 runtimeCaching 在构建期生成，cacheName 里无法读取环境变量，
 * 所以这里用同一套版本号命名，供页面在登录态切换时主动清理。
 */
export const RUNTIME_CACHE_PREFIX = 'chat-runtime'
export const RUNTIME_CACHES = {
  // 上传图片/附件：其中可能含私聊隐私文件，因此退出登录时一并清除。
  assets: `${RUNTIME_CACHE_PREFIX}-assets-v1`,
  // 同源字体：单独分组，避免和上传资源混在一起。
  fonts: `${RUNTIME_CACHE_PREFIX}-fonts-v1`
}

/**
 * 删除前缀不匹配的旧版本缓存，并返回被删除的缓存名。
 */
export async function purge_outdated_runtime_caches() {
  if (typeof caches === 'undefined') return []
  const names = await caches.keys()
  const expected = new Set(Object.values(RUNTIME_CACHES))
  const stale = names.filter(
    (name) => name.startsWith(`${RUNTIME_CACHE_PREFIX}-`) && !expected.has(name)
  )
  await Promise.all(stale.map((name) => caches.delete(name)))
  return stale
}

/**
 * 退出登录/切换账号时清理运行时缓存。
 * 上传目录含私聊附件，命名空间按账号隔离不可行，因此整体清空；预缓存不触碰。
 */
export async function clear_user_runtime_caches() {
  if (typeof caches === 'undefined') return
  await Promise.all(
    Object.values(RUNTIME_CACHES).map((name) => caches.delete(name))
  )
}
