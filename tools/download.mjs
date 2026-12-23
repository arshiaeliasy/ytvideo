// Download helper: fetch a URL and write it to disk, with redirects.
// Usage: node download.mjs <url> <outPath> [referer]
import fs from 'node:fs'
import path from 'node:path'

const [url, out] = process.argv.slice(2)

async function get(u, redirects = 0) {
  if (redirects > 6) throw new Error('too many redirects')
  const res = await fetch(u, { redirect: 'manual' })
  if (res.status >= 300 && res.status < 400) {
    const loc = res.headers.get('location')
    if (!loc) throw new Error('redirect without location: ' + res.status)
    return get(new URL(loc, u).toString(), redirects + 1)
  }
  if (!res.ok) throw new Error('HTTP ' + res.status + ' for ' + u)
  return res
}

const res = await get(url)
fs.mkdirSync(path.dirname(out), { recursive: true })
const buf = Buffer.from(await res.arrayBuffer())
fs.writeFileSync(out, buf)
console.log(`downloaded ${buf.length} bytes -> ${out}`)
