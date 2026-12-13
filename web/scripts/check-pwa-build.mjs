import { existsSync, readFileSync, statSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const dist = resolve(root, 'dist')
const errors = []

function check(condition, message) {
  if (!condition) errors.push(message)
}

function require_file(relative_path, min_bytes = 1) {
  const path = resolve(dist, relative_path)
  if (!existsSync(path)) {
    errors.push(`missing ${relative_path}`)
    return null
  }
  if (statSync(path).size < min_bytes) {
    errors.push(`${relative_path} is smaller than ${min_bytes} bytes`)
  }
  return path
}

require_file('index.html', 100)
require_file('sw.js', 1000)
require_file('manifest.webmanifest', 100)
require_file('icons/pwa-192.png', 100)
require_file('icons/pwa-512.png', 100)
require_file('icons/pwa-maskable-512.png', 100)
require_file('icons/apple-touch-icon.png', 100)

const manifest_path = resolve(dist, 'manifest.webmanifest')
if (existsSync(manifest_path)) {
  try {
    const manifest = JSON.parse(readFileSync(manifest_path, 'utf8'))
    check(manifest.name, 'manifest.name is empty')
    check(manifest.short_name, 'manifest.short_name is empty')
    check(manifest.start_url === '/#/', 'manifest.start_url must be /#/')
    check(manifest.scope === '/', 'manifest.scope must be /')
    check(manifest.display === 'standalone', 'manifest.display must be standalone')

    const icons = Array.isArray(manifest.icons) ? manifest.icons : []
    const has_icon = (sizes, purpose) =>
      icons.some((icon) => icon.sizes === sizes && icon.purpose === purpose)
    check(has_icon('192x192', 'any'), 'manifest is missing a 192x192 any icon')
    check(has_icon('512x512', 'any'), 'manifest is missing a 512x512 any icon')
    check(has_icon('512x512', 'maskable'), 'manifest is missing a 512x512 maskable icon')
  } catch (error) {
    errors.push(`manifest.webmanifest is not valid JSON: ${error.message}`)
  }
}

const index_path = resolve(dist, 'index.html')
if (existsSync(index_path)) {
  const html = readFileSync(index_path, 'utf8')
  check(html.includes('rel="manifest"'), 'index.html does not link the manifest')
  check(html.includes('apple-touch-icon'), 'index.html is missing apple-touch-icon')
  check(html.includes('name="theme-color"'), 'index.html is missing theme-color')
  check(html.includes('viewport-fit=cover'), 'index.html is missing viewport-fit=cover')
}

const sw_path = resolve(dist, 'sw.js')
if (existsSync(sw_path)) {
  const sw = readFileSync(sw_path, 'utf8')
  check(sw.includes('workbox'), 'sw.js does not look like a Workbox build')
  check(sw.includes('cleanupOutdatedCaches'), 'sw.js is missing cleanupOutdatedCaches')
  check(sw.includes('index.html'), 'sw.js is missing the navigate fallback')
  check(
    !sw.includes('skipWaiting()') || sw.includes('self.skipWaiting'),
    'sw.js may auto-activate without the user prompt'
  )
}

if (errors.length) {
  console.error('PWA build check failed:')
  for (const error of errors) console.error(`- ${error}`)
  process.exit(1)
}

console.log('PWA build check passed: sw.js, manifest, icons and index.html are present.')
