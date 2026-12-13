/**
 * 实时连接状态文案。
 * 不只依赖颜色：每个状态都带明确文字，便于弱视/色弱用户与移动端窄屏识别。
 */
export function describe_connection(online, phase) {
  if (!online) return { state: 'offline', label: '离线' }
  if (phase === 'connected') return { state: 'online', label: '已连接' }
  if (phase === 'disconnected') return { state: 'disconnected', label: '已断开' }
  return { state: 'connecting', label: '连接中' }
}
