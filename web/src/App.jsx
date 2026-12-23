import React, { useState, useEffect } from 'react'
import { call, form } from './api.js'
import Prepare from './Prepare.jsx'
import Investigate from './Investigate.jsx'
import History from './History.jsx'
import Home from './Home.jsx'
import Settings from './Settings.jsx'
import Line, { EXAMPLE } from './Line.jsx'
import { load, save, isDark } from './themes.js'

function Login({ onLogin }) {
  const [user, setUser] = useState(''), [password, setPassword] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  async function go(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    try { onLogin(await call('/api/login', { method: 'POST', body: form({ user, password }) })) } catch (x) { setErr(x.message); setBusy(false) }
  }
  return (<form className="login" onSubmit={go}><h1>Sign in</h1>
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
  return (<form className="login" onSubmit={go}><h1>Create the first account</h1>
    <p className="hint">This account can prepare copies and trace leaks. It stays on this computer.</p>
    <div className="field"><label htmlFor="su">User name</label><input id="su" type="text" autoComplete="username" autoFocus maxLength={40} value={user} onChange={e => setUser(e.target.value)} /></div>
    <div className="field"><label htmlFor="sp">Password (10 or more characters)</label><input id="sp" type="password" autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} /></div>
    <div className="field"><label htmlFor="sa">Repeat password</label><input id="sa" type="password" autoComplete="new-password" aria-invalid={!!differ} value={again} onChange={e => setAgain(e.target.value)} />
      {differ && <span className="hint">The passwords do not match.</span>}</div>
    <button className="go" disabled={!user || short || again !== password || busy}>Create account</button>{err && <p className="err" role="alert">{err}</p>}</form>)
}

/* One press between light and dark. The themes themselves are chosen in Settings. */
function Mode() {
  const [dark, setDark] = useState(() => isDark(load()))
  useEffect(() => { const on = () => setDark(isDark(load())), sys = matchMedia('(prefers-color-scheme: dark)'); window.addEventListener('appearance', on); sys.addEventListener('change', on)
    return () => { window.removeEventListener('appearance', on); sys.removeEventListener('change', on) } }, [])
  const name = dark ? 'Switch to light mode' : 'Switch to dark mode'
  return <button className="mode" aria-label={name} title={name} onClick={() => save({ ...load(), mode: dark ? 'light' : 'dark' })}>
    <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="7.2" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M10 2.8a7.2 7.2 0 0 1 0 14.4z" fill="currentColor" /></svg></button>
}

const Mark = () => <svg viewBox="0 0 32 20" aria-hidden="true"><rect x="0" y="3" width="9" height="4" /><rect x="12" y="3" width="8" height="4" /><rect x="23" y="3" width="9" height="4" /><rect x="0" y="13" width="9" height="4" /><rect className="moved" x="14" y="13" width="8" height="4" /><rect x="25" y="13" width="7" height="4" /></svg>
const TABS = [['home', 'Home', null, Home], ['prep', 'Prepare copies', 'preparer', Prepare], ['inv', 'Trace a leak', 'investigator', Investigate], ['hist', 'Past results', 'investigator', History], ['settings', 'Settings', null, Settings]]

export default function App() {
  const [me, setMe] = useState(undefined), [at, setAt] = useState(location.hash.slice(1)), [setup, setSetup] = useState(false)
  useEffect(() => {
    call('/api/me').then(setMe).catch(() => call('/api/health').then(h => setSetup(!!h.setup), () => {}).finally(() => setMe(null)))
    const out = () => setMe(null), move = () => { setAt(location.hash.slice(1)); window.scrollTo(0, 0) }
    window.addEventListener('signed-out', out); window.addEventListener('hashchange', move)
    return () => { window.removeEventListener('signed-out', out); window.removeEventListener('hashchange', move) }
  }, [])
  const go = to => { location.hash = to; setAt(to); window.scrollTo(0, 0) }
  async function signOut() { try { await call('/api/logout', { method: 'POST' }) } catch { /* already signed out */ } setMe(null); go('') }
  const tabs = me && me.roles.length ? TABS.filter(t => !t[2] || me.roles.includes(t[2])) : [], [tab, id] = at.split('/')
  const on = tabs.find(t => t[0] === tab) || tabs[0], View = on && on[3]
  useEffect(() => { document.title = (on && on[0] !== 'home' ? on[1] + ' · ' : '') + 'LeakTrace' }, [on])
  const link = ([to, name]) => <button key={to} aria-current={on[0] === to ? 'page' : undefined} onClick={() => go(to)}>{name}</button>
  return (<>
    <header><div className="wrap"><span className="brand"><Mark />LeakTrace</span>
      {me && <nav aria-label="Main">{tabs.slice(0, -1).map(link)}</nav>}
      <div className="who">{me && <><span>{me.user}</span>{tabs.slice(-1).map(link)}</>}<Mode />{me && <button onClick={signOut}>Sign out</button>}</div></div></header>
    <main>{me === undefined ? null : !me ? <div className="door"><div className="band"><div><h2>Find out which copy leaked.</h2><p>Every centre gets a copy with its own tiny shifts. A clear photo of the leak can show which copy it was.</p><p className="hint">Example, not a real exam</p><Line words={EXAMPLE} second="Hubballi" /></div></div>
      {setup ? <Setup onLogin={u => { setSetup(false); setMe(u) }} /> : <Login onLogin={setMe} />}</div>
      : View ? <View key={on[0]} me={me} go={go} id={id} /> : <p className="wrap page">This account has no role yet. Ask the administrator to add one.</p>}</main>
    <footer><p className="wrap">A match can identify a copy. It cannot establish who leaked it. A rewrite can remove the evidence.</p></footer></>)
}
