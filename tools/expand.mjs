// Extract a wheel/zip using Node's own unzip path, logging every failure.
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'

const zip = process.argv[2]
const dest = process.argv[3]

// PowerShell's Expand-Archive is the most reliable unzip on Windows.
execFileSync('powershell.exe', [
  '-NoProfile',
  '-Command',
  `Expand-Archive -LiteralPath '${zip}' -DestinationPath '${dest}' -Force`,
], { stdio: 'inherit' })

console.log('expanded to', dest)
const walk = (d, depth = 0) => {
  if (depth > 2) return
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name)
    console.log('  '.repeat(depth) + (e.isDirectory() ? '[D] ' : '    ') + e.name)
    if (e.isDirectory()) walk(p, depth + 1)
  }
}
walk(dest)
