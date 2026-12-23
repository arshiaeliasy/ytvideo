// Extract only ffmpeg.exe / ffprobe.exe from the BtbN zip (deep paths break Expand-Archive).
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'

const ZIP = '~/Desktop/ytvideo/tools/ffmpeg.zip'
const DEST = '~/Desktop/ytvideo/bin'
fs.mkdirSync(DEST, { recursive: true })

// .NET ZipFile reads the archive without extracting the deep tree.
const ps = `
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead('${ZIP.replace(/\//g, '\\')}')
foreach ($e in $zip.Entries) {
  if ($e.Name -in @('ffmpeg.exe','ffprobe.exe')) {
    $out = Join-Path '${DEST.replace(/\//g, '\\')}' $e.Name
    [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $out, $true)
    Write-Output ("extracted: " + $e.FullName + " -> " + $out)
  }
}
$zip.Dispose()
`
execFileSync('powershell.exe', ['-NoProfile', '-Command', ps], { stdio: 'inherit' })

for (const exe of ['ffmpeg.exe', 'ffprobe.exe']) {
  const p = path.join(DEST, exe)
  console.log(exe, fs.existsSync(p) ? fs.statSync(p).size + ' bytes' : 'MISSING')
}
