const toPositiveInt = (value, fallback) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback
}

// 与后端 Settings 中 WEBSOCKET_* 配置保持同一时序约束：
// reconnect < heartbeat timeout < offline grace + sync interval
export const realtimeConfig = {
  heartbeatIntervalMs: toPositiveInt(
    import.meta.env.VITE_WS_HEARTBEAT_INTERVAL_MS,
    25000
  ),
  reconnectIntervalMs: toPositiveInt(
    import.meta.env.VITE_WS_RECONNECT_INTERVAL_MS,
    3000
  ),
}

if (realtimeConfig.reconnectIntervalMs >= realtimeConfig.heartbeatIntervalMs) {
  throw new Error('VITE_WS_RECONNECT_INTERVAL_MS must be less than VITE_WS_HEARTBEAT_INTERVAL_MS')
}
