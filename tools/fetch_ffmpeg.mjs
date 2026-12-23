// Download ffmpeg from BtbN's GitHub release (reliable redirects + resume).
import fs from 'node:fs'
import path from 'node:path'

const OUT = '~/Desktop/ytvideo/tools/ffmpeg.zip'

async function apiJson(url) {
  const res = await fetch(url, { headers: { 'user-agent': 'dsh-agent' } })
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`)
  return res.json()
}

const rel = await apiJson('https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/latest')
console.log('release:', rel.tag_name)
const asset = rel.assets.find((a) => /^ffmpeg-master-latest-win64-gpl\.zip$/.test(a.name))
if (!asset) throw new Error('asset not found; names: ' + rel.assets.map((a) => a.name).slice(0, 5).join(', '))
console.log('asset:', asset.name, (asset.size / 1048576).toFixed(1) + ' MB')

let start = 0
if (fs.existsSync(OUT)) {
  start = fs.statSync(OUT).size
  console.log('resuming from', start, 'bytes')
}

const headers = { 'user-agent': 'dsh-agent' }
if (start > 0) headers.range = `bytes=${start}-`

const res = await fetch(asset.browser_download_url, { headers, redirect: 'follow' })
if (!res.ok && res.status !== 206) throw new Error('download HTTP ' + res.status)

const file = fs.createWriteStream(OUT, { flags: start > 0 ? 'a' : 'w' })
let received = start
let lastLog = Date.now()
for await (const chunk of res.body) {
  file.write(chunk)
  received += chunk.length
  if (Date.now() - lastLog > 5000) {
    console.log(`  ${(received / 1048576).toFixed(1)} / ${(asset.size / 1048576).toFixed(1)} MB`)
    lastLog = Date.now()
  }
}
await new Promise((r) => file.end(r))
console.log(`done: ${(received / 1048576).toFixed(1)} MB -> ${path.basename(OUT)}`)
