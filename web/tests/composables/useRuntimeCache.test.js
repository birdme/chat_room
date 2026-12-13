import { describe, expect, it, vi } from 'vitest'
import {
  RUNTIME_CACHES,
  clear_user_runtime_caches,
  purge_outdated_runtime_caches,
} from '@/composables/useRuntimeCache'

function stub_caches(names) {
  const deleted = []
  vi.stubGlobal('caches', {
    keys: vi.fn(async () => [...names]),
    delete: vi.fn(async (name) => {
      deleted.push(name)
      return true
    }),
  })
  return deleted
}

describe('runtime cache helpers', () => {
  it('keeps only current-version runtime caches', async () => {
    const deleted = stub_caches([
      ...Object.values(RUNTIME_CACHES),
      'chat-runtime-assets-v0',
      'chat-runtime-cdn-v0',
      'workbox-precache-v2',
    ])

    await expect(purge_outdated_runtime_caches()).resolves.toEqual([
      'chat-runtime-assets-v0',
      'chat-runtime-cdn-v0',
    ])
    expect(deleted).toEqual(['chat-runtime-assets-v0', 'chat-runtime-cdn-v0'])
  })

  it('clears all runtime caches on logout but not precaches', async () => {
    const deleted = stub_caches([
      ...Object.values(RUNTIME_CACHES),
      'workbox-precache-v2',
    ])

    await clear_user_runtime_caches()

    expect(deleted).toEqual(Object.values(RUNTIME_CACHES))
  })

  it('is a no-op when Cache Storage is unavailable', async () => {
    vi.stubGlobal('caches', undefined)
    await expect(purge_outdated_runtime_caches()).resolves.toEqual([])
    await expect(clear_user_runtime_caches()).resolves.toBeUndefined()
  })
})
