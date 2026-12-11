import { afterEach, beforeEach, vi } from 'vitest'

// Node 22+ ships a built-in `localStorage` getter that shadows jsdom's
// implementation and returns undefined unless --localstorage-file is passed.
// Use a small spec-compatible in-memory implementation instead.
class MemoryStorage {
  constructor() {
    this.store = new Map()
  }

  get length() {
    return this.store.size
  }

  key(index) {
    return [...this.store.keys()][index] ?? null
  }

  getItem(key) {
    return this.store.has(String(key)) ? this.store.get(String(key)) : null
  }

  setItem(key, value) {
    this.store.set(String(key), String(value))
  }

  removeItem(key) {
    this.store.delete(String(key))
  }

  clear() {
    this.store.clear()
  }
}

vi.stubGlobal('localStorage', new MemoryStorage())
vi.stubGlobal('sessionStorage', new MemoryStorage())

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  window.history.replaceState({}, '', '/')
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllEnvs()
  localStorage.clear()
  sessionStorage.clear()
})
