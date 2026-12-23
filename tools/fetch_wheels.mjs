// Resolve the edge-tts wheel set from PyPI and download each wheel with Node.
import fs from 'node:fs'
import path from 'node:path'

const DEST = '~/Desktop/ytvideo/wheels'
fs.rmSync(DEST, { recursive: true, force: true })
fs.mkdirSync(DEST, { recursive: true })

const PY = { major: 3, minor: 12 }
const MARKERS = { python_version: '3.12' }

function wheelRank(name) {
  // Prefer a binary wheel for this platform, then pure-python, then source.
  if (name.endsWith('-none-any.whl')) return 1
  if (name.includes('cp312') && name.includes('win_amd64')) return 0
  if (name.endsWith('.whl')) return 2
  return 3
}

async function pickWheel(pkg) {
  const res = await fetch(`https://pypi.org/pypi/${pkg}/json`)
  if (!res.ok) throw new Error(`${pkg}: HTTP ${res.status}`)
  const j = await res.json()
  const version = j.info.version
  const files = j.releases[version] || []
  const wheels = files
    .filter((f) => f.filename.endsWith('.whl'))
    .filter((f) => !/py2|py30|py31|py32|py33|py34|py35|py36|py37|py38|py39|py310|py311\b/.test(f.filename))
    .sort((a, b) => wheelRank(a.filename) - wheelRank(b.filename))
  if (!wheels.length) throw new Error(`${pkg} ${version}: no usable wheel`)
  const chosen = wheels.find((w) => w.filename.includes('cp312') || w.filename.endsWith('-none-any.whl')) || wheels[0]
  return { version, url: chosen.url, filename: chosen.filename }
}

// Minimal dependency graph for the edge-tts stack (from PyPI metadata).
const ROOTS = ['edge-tts']
const seen = new Map()
const queue = [...ROOTS]

while (queue.length) {
  const pkg = queue.shift()
  const key = pkg.toLowerCase()
  if (seen.has(key)) continue
  const info = await pickWheel(key)
  seen.set(key, info)
  console.log(`resolved ${key} ${info.version} -> ${info.filename}`)

  const meta = await (await fetch(`https://pypi.org/pypi/${key}/json`)).json()
  const reqs = meta.info.requires_dist || []
  for (const req of reqs) {
    // skip extras
    if (/extra\s*==/.test(req)) continue
    if (/;\s*python_version/.test(req) && !/python_version\s*>=\s*["']?3\.(9|10|11|12)/.test(req)) continue
    const name = req.split(/[<>=!;\s\[]/)[0].trim()
    if (!name) continue
    const lower = name.toLowerCase()
    if (['black', 'isort', 'mypy', 'pylint', 'types-tabulate', 'pytest'].includes(lower)) continue
    if (!seen.has(lower)) queue.push(lower)
  }
}

let downloaded = 0
for (const [pkg, info] of seen) {
  const out = path.join(DEST, info.filename)
  const res = await fetch(info.url)
  if (!res.ok) throw new Error(`download failed ${info.filename}: HTTP ${res.status}`)
  fs.writeFileSync(out, Buffer.from(await res.arrayBuffer()))
  downloaded++
}
console.log(`\ndownloaded ${downloaded} wheels to ${DEST}`)
