import { reactive } from 'vue'

/**
 * 全局未发送草稿登记（单例）。
 *
 * 更新 Service Worker 会整页重载，聊天输入若尚未发送会丢失。
 * 聊天页只负责登记当前文本，更新提示统一读取，避免跨组件事件总线。
 */
export const chatDraftState = reactive({
  /** 当前是否存在非空草稿 */
  has_draft: false,
  /** 草稿所在页面，仅用于提示文案 */
  source: '',
})

export function setChatDraft(text, source = '') {
  const has_draft = Boolean(String(text ?? '').trim())
  chatDraftState.has_draft = has_draft
  chatDraftState.source = has_draft ? source : ''
}

export function clearChatDraft(source = '') {
  if (source && chatDraftState.source && chatDraftState.source !== source) return
  chatDraftState.has_draft = false
  chatDraftState.source = ''
}
