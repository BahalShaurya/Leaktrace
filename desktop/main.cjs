const { app, BrowserWindow, dialog, session } = require('electron')
const { spawn, spawnSync } = require('node:child_process')
const path = require('node:path')
const readline = require('node:readline')
const fs = require('node:fs')
const test = process.argv.includes('--self-test')
const root = app.isPackaged ? path.resolve(process.resourcesPath, '../../..') : path.resolve(__dirname, '..')
let child, win, closing = false
const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
if (test) app.setPath('userData', fs.mkdtempSync(path.join(app.getPath('temp'), 'leaktrace-test-')))

function fail(message) {
  if (closing) return
  if (!test) dialog.showErrorBox('LeakTrace could not start', message)
  else console.error(message)
  close(1)
}
function close(code = 0) {
  if (closing) return
  closing = true
  if (child && child.exitCode === null && child.stdin.writable) {
    child.stdin.end('stop\n')
    child.once('close', () => app.exit(code))
    setTimeout(() => { child.kill(); app.exit(code) }, 12000).unref()
  } else app.exit(code)
}

async function open(port, token) {
  const origin = 'http://127.0.0.1:' + port
  const headers = { 'X-LeakTrace-Desktop': token }
  let ready = false
  for (let i = 0; i < 100 && !closing; i++) {
    try {
      const r = await fetch(origin + '/api/health', { headers, redirect: 'error', signal: AbortSignal.timeout(1500) })
      if (r.ok && (await r.json()).ok) { ready = true; break }
    } catch {}
    await delay(200)
  }
  if (!ready) throw Error('The private server did not respond. Check WSL localhost forwarding.')
  const isolated = session.fromPartition('leaktrace-window')
  isolated.setPermissionRequestHandler((wc, permission, callback) => callback(false))
  isolated.webRequest.onBeforeSendHeaders((details, done) => {
    if (new URL(details.url).origin !== origin) return done({ cancel: true })
    done({ requestHeaders: { ...details.requestHeaders, ...headers } })
  })
  // The window's storage is memory-only, so sign-ins end with the app. Only the chosen look is kept, in one small file.
  const look = path.join(app.getPath('userData'), 'appearance')
  const saved = await fs.promises.readFile(look, 'utf8').catch(() => '')
  if (/^[\w%.!~*'()-]{1,2000}$/.test(saved)) await isolated.cookies.set({ url: origin, name: 'appearance', value: saved, sameSite: 'strict', expirationDate: Date.now() / 1000 + 31536000 }).catch(() => {})
  isolated.cookies.on('changed', (event, cookie, cause, removed) => {
    if (cookie.name === 'appearance' && !removed) fs.promises.writeFile(look, cookie.value).catch(() => {})
  })
  win = new BrowserWindow({ width: 1180, height: 860, minWidth: 420, show: false,
    title: 'LeakTrace', autoHideMenuBar: true, backgroundColor: '#ffffff',
    webPreferences: { session: isolated, sandbox: true, contextIsolation: true, nodeIntegration: false }
  })
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  win.webContents.on('will-navigate', (event, url) => { if (new URL(url).origin !== origin) event.preventDefault() })
  win.on('closed', () => close())
  await win.loadURL(origin)
  if (!test) return win.show()
  const denied = await fetch(origin + '/api/health')
  if (denied.status !== 403) throw Error('Desktop server answered without the private header')
  // Drive the real screens: default admin sign-in, Past results tab, repeat setup refused, sign out.
  const result = await win.webContents.executeJavaScript('(' + (async function () {
    const until = async (find, ms = 30000) => {
      for (let t = 0; t < ms; t += 100) { const x = find(); if (x) return x; await new Promise(r => setTimeout(r, 100)) }
      throw Error('Timed out waiting for the page')
    }
    const button = name => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === name)
    const type = (sel, value) => {
      const el = document.querySelector(sel)
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, value)
      el.dispatchEvent(new Event('input', { bubbles: true }))
    }
    try {
      await until(() => document.querySelector('#u') && !document.querySelector('#su'))
      type('#u', 'admin'); type('#p', '1234')
      button('Sign in').click()
      ;(await until(() => button('Past results'))).click()
      await until(() => [...document.querySelectorAll('h1')].some(h => h.textContent === 'Past results'))
      const again = await fetch('/api/desktop/setup', { method: 'POST', body: new URLSearchParams({ user: 'other', password: 'another-test-account' }) })
      if (again.status !== 409) return 'repeat setup allowed'
      button('Settings').click()
      ;(await until(() => [...document.querySelectorAll('label')].find(l => l.textContent === 'Dark'))).click()
      await until(() => document.documentElement.dataset.theme === 'dark')
      button('Sign out').click()
      await until(() => document.querySelector('#u') && !document.querySelector('#su'))
      return 'ok'
    } catch (e) { return e.message }
  }).toString() + ')()')
  if (result !== 'ok') throw Error('Desktop self-test failed: ' + result)
  for (let i = 0; i < 20 && !fs.existsSync(look); i++) await delay(100)
  if (!decodeURIComponent(fs.readFileSync(look, 'utf8')).includes('"mode":"dark"')) throw Error('The chosen look was not saved')
  console.log('LeakTrace desktop passed server isolation, default admin sign-in, cookie, Past results tab, repeat-setup block, saved look and sign out.')
  close()
}

app.whenReady().then(() => {
  if (!fs.existsSync(path.join(root, 'web', 'dist', 'index.html'))) throw Error('Build the web app first using npm run build --prefix web.')
  const args = ['scripts/env.sh', 'python', '-m', 'scripts.desktop']
  if (test) args.push('--self-test')
  const windows = process.platform === 'win32'
  const names = windows ? spawnSync('wsl.exe', ['-l', '-q'], { encoding: 'utf16le', windowsHide: true }).stdout.split(/\r?\n/).map(n => n.trim()) : []
  const ubuntu = names.find(n => n === 'Ubuntu-24.04') || names.find(n => n.startsWith('Ubuntu')) || 'Ubuntu'
  child = spawn(windows ? 'wsl.exe' : 'bash', windows ? ['-d', ubuntu, '--', 'bash', ...args] : args,
    { cwd: root, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] })
  child.on('error', err => fail(err.message))
  child.stdin.on('error', () => {})
  let log = ''
  child.stderr.on('data', data => { log = (log + data).slice(-1400) })
  child.on('exit', () => fail('Check Ubuntu and scripts/env.sh.\n' + log))
  const timer = setTimeout(() => fail('Startup timed out.\n' + log), 180000)
  readline.createInterface({ input: child.stdout }).on('line', line => {
    const match = /^LEAKTRACE_READY (\d+) ([a-f0-9]{64})$/.exec(line)
    if (match) {
      clearTimeout(timer)
      open(match[1], match[2]).catch(err => fail(err.message))
    } else log = (log + line + '\n').slice(-1400)
  })
}).catch(err => fail(err.message))
app.on('window-all-closed', () => close())
