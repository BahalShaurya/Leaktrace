const { app, BrowserWindow, dialog, session } = require('electron')
const { spawn } = require('node:child_process')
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
  win = new BrowserWindow({ width: 1180, height: 860, minWidth: 420, show: false,
    title: 'LeakTrace', autoHideMenuBar: true, backgroundColor: '#eef1f5',
    webPreferences: { session: isolated, sandbox: true, contextIsolation: true, nodeIntegration: false }
  })
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  win.webContents.on('will-navigate', (event, url) => { if (new URL(url).origin !== origin) event.preventDefault() })
  win.on('closed', () => close())
  await win.loadURL(origin)
  if (!test) return win.show()
  const status = await win.webContents.executeJavaScript('document.title')
  const setup = await fetch(origin + '/api/health', { headers }).then(r => r.json())
  const denied = await fetch(origin + '/api/health')
  if (!status.includes('LeakTrace') || !setup.setup || denied.status !== 403) throw Error('Desktop self-test failed')
  const ok = await win.webContents.executeJavaScript('(' + (async function () {
    const data = new URLSearchParams({ user: 'demo', password: 'temporary-test-account' })
    const post = path => fetch(path, { method: 'POST', body: data })
    const first = await post('/api/desktop/setup')
    const second = await post('/api/desktop/setup')
    const draw = await post('/api/classroom/draw')
    return first.ok && second.status === 409 && draw.ok && (await draw.json()).questions.length === 10
  }).toString() + ')()')
  if (!ok) throw Error('Private desktop onboarding failed')
  console.log('LeakTrace desktop passed server isolation, first account, cookie and draw.')
  close()
}

app.whenReady().then(() => {
  if (!fs.existsSync(path.join(root, 'web', 'dist', 'index.html'))) throw Error('Build the web app first using npm run build --prefix web.')
  const args = ['scripts/env.sh', 'python', '-m', 'scripts.desktop']
  if (test) args.push('--self-test')
  const windows = process.platform === 'win32'
  child = spawn(windows ? 'wsl.exe' : 'bash', windows ? ['-d', 'Ubuntu-24.04', '--', 'bash', ...args] : args,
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
