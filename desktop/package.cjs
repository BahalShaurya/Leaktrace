// Reuse the installed Electron distribution. Keep the Python app outside it.
const fs = require('node:fs')
const path = require('node:path')
const src = process.argv[2] || path.dirname(require('electron'))
const out = path.join(__dirname, 'dist')
const app = path.join(out, 'resources', 'app')
if (fs.readFileSync(path.join(src, 'version'), 'utf8').trim() !== require('./package.json').devDependencies.electron)
  throw Error('Use the Electron version pinned in package.json')
fs.mkdirSync(app, { recursive: true })
for (const file of fs.readdirSync(src)) {
  fs.cpSync(path.join(src, file), path.join(out, file === 'electron.exe' ? 'LeakTrace.exe' : file), { recursive: true })
}
for (const name of ['package.json', 'main.cjs']) fs.copyFileSync(path.join(__dirname, name), path.join(app, name))
console.log('Built', path.join(out, 'LeakTrace.exe'))
