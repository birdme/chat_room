import { describe, expect, it } from 'vitest'

import { merge_messages_by_id } from '@/utils/messageMerge'

const at = (minute) => `2026-01-01T10:${String(minute).padStart(2, '0')}:00`

describe('merge_messages_by_id', () => {
  it('appends unknown messages in chronological order', () => {
    const existing = [
      { id: 1, created_at: at(0) },
      { id: 3, created_at: at(2) },
    ]
    const incoming = [
      { id: 4, created_at: at(3) },
      { id: 2, created_at: at(1) },
    ]

    const result = merge_messages_by_id(existing, incoming)

    expect(result.added).toBe(2)
    expect(result.messages.map((m) => m.id)).toEqual([1, 2, 3, 4])
    expect(existing.map((m) => m.id)).toEqual([1, 3])
  })

  it('ignores duplicates from websocket and history requests', () => {
    const existing = [{ id: 1, created_at: at(0) }]

    const result = merge_messages_by_id(existing, [
      { id: 1, created_at: at(0) },
      { id: 1, created_at: at(0) },
    ])

    expect(result.added).toBe(0)
    expect(result.messages).toBe(existing)
  })

  it('handles empty and malformed input', () => {
    expect(merge_messages_by_id(undefined, null)).toEqual({
      messages: [],
      added: 0,
    })
    expect(
      merge_messages_by_id([{ id: 1, created_at: at(0) }], [
        null,
        {},
        { id: 2, created_at: 'invalid-date' },
      ]).messages.map((m) => m.id)
    ).toEqual([1, 2])
  })
})
