import React, { useState, useEffect } from 'react'
import { call, form } from './api.js'
import Prepare from './Prepare.jsx'
import Investigate from './Investigate.jsx'
import History from './History.jsx'

function Login({ onLogin }) {
  const [user, setUser] = useState(''), [password, setPassword] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  async function go(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    try { onLogin(await call('/api/login', { method: 'POST', body: form({ user, password }) })) } catch (x) { setErr(x.message); setBusy(false) }
  }
  return (<form className="card login" onSubmit={go}><h1>Sign in</h1>
    <div className="field"><label htmlFor="u">User name</label><input id="u" type="text" autoComplete="username" autoFocus value={user} onChange={e => setUser(e.target.value)} /></div>
    <div className="field"><label htmlFor="p">Password</label><input id="p" type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></div>
    <button className="go" disabled={!user || !password || busy}>Sign in</button>{err && <p className="err" role="alert">{err}</p>}</form>)
}

/* Desktop first run only: the private Electron server reports setup=true until an account exists. */
function Setup({ onLogin }) {
  const [user, setUser] = useState(''), [password, setPassword] = useState(''), [again, setAgain] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const short = password.length < 10, differ = again && again !== password
  async function go(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    try { onLogin(await call('/api/desktop/setup', { method: 'POST', body: form({ user, password }) })) } catch (x) { setErr(x.message); setBusy(false) }
  }
  return (<form className="card login" onSubmit={go}><h1>Create the first account</h1>
    <p className="hint">This account can prepare copies and trace leaks. It stays on this computer.</p>
    <div className="field"><label htmlFor="su">User name</label><input id="su" type="text" autoComplete="username" autoFocus maxLength={40} value={user} onChange={e => setUser(e.target.value)} /></div>
    <div className="field"><label htmlFor="sp">Password (10 or more characters)</label><input id="sp" type="password" autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} /></div>
    <div className="field"><label htmlFor="sa">Repeat password</label><input id="sa" type="password" autoComplete="new-password" aria-invalid={!!differ} value={again} onChange={e => setAgain(e.target.value)} />
      {differ && <span className="hint">The passwords do not match.</span>}</div>
    <button className="go" disabled={!user || short || again !== password || busy}>Create account</button>{err && <p className="err" role="alert">{err}</p>}</form>)
}

const THEMES = [['', 'Same as system'], ['light', 'Light'], ['dark', 'Dark']]
const saved = () => { try { return localStorage.getItem('theme') || '' } catch { return '' } }
function Theme() {
  const [theme, setTheme] = useState(saved)
  useEffect(() => {
    if (theme) document.documentElement.dataset.theme = theme
    else delete document.documentElement.dataset.theme
    try { localStorage.setItem('theme', theme) } catch { /* private window: the choice lasts until reload */ }
  }, [theme])
  return <select className="theme" aria-label="Theme" value={theme} onChange={e => setTheme(e.target.value)}>{THEMES.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select>
}

const TABS = [['prep', 'Prepare copies', 'preparer', Prepare], ['inv', 'Trace a leak', 'investigator', Investigate], ['hist', 'Past results', 'investigator', History]]

export default function App() {
  const [me, setMe] = useState(undefined), [tab, setTab] = useState(null), [setup, setSetup] = useState(false)
  useEffect(() => {
    call('/api/me').then(setMe).catch(() => call('/api/health').then(h => setSetup(!!h.setup), () => {}).finally(() => setMe(null)))
    const out = () => setMe(null); window.addEventListener('signed-out', out); return () => window.removeEventListener('signed-out', out)
  }, [])
  async function signOut() { try { await call('/api/logout', { method: 'POST' }) } catch { /* already signed out */ } setMe(null); setTab(null) }
  const tabs = me ? TABS.filter(t => me.roles.includes(t[2])) : [], on = tabs.find(t => t[0] === tab) || tabs[0], View = on && on[3]
  return (<>
    <header><div className="wrap"><span className="brand"><svg viewBox="0 0 32 20" aria-hidden="true"><rect x="0" y="2" width="9" height="4" /><rect x="12" y="2" width="8" height="4" /><rect x="23" y="2" width="9" height="4" /><rect x="0" y="13" width="9" height="4" /><rect className="moved" x="14" y="13" width="8" height="4" /><rect x="23" y="13" width="9" height="4" /></svg>LeakTrace</span>
      {me && <><nav aria-label="Main">{tabs.map(([id, name]) => <button key={id} aria-current={on[0] === id ? 'page' : undefined} onClick={() => setTab(id)}>{name}</button>)}</nav>
        <span className="who">{me.user}<button onClick={signOut}>Sign out</button></span></>}<Theme /></div></header>
    <main className="wrap">{me === undefined ? null : !me ? (setup ? <Setup onLogin={u => { setSetup(false); setMe(u) }} /> : <Login onLogin={setMe} />) : View ? <View /> : <p className="card">This account has no role yet. Ask the administrator to add one.</p>}</main>
    <footer className="wrap">A match can identify a copy. It cannot establish who leaked it. A rewrite can remove the evidence.</footer></>)
}
