import { describe, expect, it } from 'vitest'
import {
  chatDraftState,
  clearChatDraft,
  setChatDraft,
} from '@/utils/chatDraft'

describe('chatDraft', () => {
  it('only counts non-blank text as a draft', () => {
    setChatDraft('   ', 'room:1')
    expect(chatDraftState.has_draft).toBe(false)

    setChatDraft('hello', 'room:1')
    expect(chatDraftState.has_draft).toBe(true)
    expect(chatDraftState.source).toBe('room:1')
  })

  it('does not clear another page draft when sources differ', () => {
    setChatDraft('hello', 'room:1')
    clearChatDraft('private:2')
    expect(chatDraftState.has_draft).toBe(true)

    clearChatDraft('room:1')
    expect(chatDraftState.has_draft).toBe(false)
  })
})
