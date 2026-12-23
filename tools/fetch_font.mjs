// Fetch the Vazirmatn font (OFL) so Persian cards use a proper Persian typeface.
import fs from 'node:fs'
import path from 'node:path'

const DEST = '~/Desktop/ytvideo/fonts'
fs.mkdirSync(DEST, { recursive: true })

const files = [
  'Vazirmatn-Bold.ttf',
  'Vazirmatn-Regular.ttf',
]

const base = 'https://github.com/rastikerdar/vazirmatn/raw/master/fonts/ttf'

for (const f of files) {
  const out = path.join(DEST, f)
  if (fs.existsSync(out) && fs.statSync(out).size > 10000) {
    console.log('already have', f)
    continue
  }
  const res = await fetch(`${base}/${f}`, { redirect: 'follow' })
  if (!res.ok) {
    console.log(`FAILED ${f}: HTTP ${res.status}`)
    continue
  }
  const buf = Buffer.from(await res.arrayBuffer())
  fs.writeFileSync(out, buf)
  console.log(`${f}: ${buf.length.toLocaleString()} bytes`)
}
