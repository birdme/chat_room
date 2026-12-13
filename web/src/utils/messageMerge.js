const message_time = (message) => {
  const parsed = Date.parse(message?.created_at || '')
  return Number.isFinite(parsed) ? parsed : 0
}

const compare_messages = (a, b) => {
  const left = message_time(a)
  const right = message_time(b)
  // 时间缺失时保持到达顺序，避免把新补拉的消息排到旧消息前面。
  if (!left || !right) return 0
  return left - right || Number(a.id) - Number(b.id)
}

/**
 * 按 id 合并补拉消息，保持时间正序。
 * 只追加服务端返回且本地未出现过的消息，避免与 WebSocket 推送/历史分页重复。
 */
export function merge_messages_by_id(existing, incoming) {
  const current = Array.isArray(existing) ? existing : []
  const known_ids = new Set(current.map((message) => message?.id))
  const fresh = []

  for (const message of incoming || []) {
    if (!message || message.id == null || known_ids.has(message.id)) continue
    known_ids.add(message.id)
    fresh.push(message)
  }

  if (!fresh.length) return { messages: current, added: 0 }

  return {
    messages: current.concat(fresh).sort(compare_messages),
    added: fresh.length
  }
}
