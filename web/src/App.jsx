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

const TABS = [['prep', 'Prepare copies', 'preparer', Prepare], ['inv', 'Trace a leak', 'investigator', Investigate], ['hist', 'Past results', 'investigator', History]]

export default function App() {
  const [me, setMe] = useState(undefined), [tab, setTab] = useState(null)
  useEffect(() => {
    call('/api/me').then(setMe).catch(() => setMe(null))
    const out = () => setMe(null); window.addEventListener('signed-out', out); return () => window.removeEventListener('signed-out', out)
  }, [])
  async function signOut() { try { await call('/api/logout', { method: 'POST' }) } catch { /* already signed out */ } setMe(null); setTab(null) }
  const tabs = me ? TABS.filter(t => me.roles.includes(t[2])) : [], on = tabs.find(t => t[0] === tab) || tabs[0], View = on && on[3]
  return (<>
    <header><div className="wrap"><span className="brand"><svg viewBox="0 0 32 20" aria-hidden="true"><rect x="0" y="2" width="9" height="4" /><rect x="12" y="2" width="8" height="4" /><rect x="23" y="2" width="9" height="4" /><rect x="0" y="13" width="9" height="4" /><rect className="moved" x="14" y="13" width="8" height="4" /><rect x="23" y="13" width="9" height="4" /></svg>LeakTrace</span>
      {me && <><nav aria-label="Main">{tabs.map(([id, name]) => <button key={id} aria-current={on[0] === id ? 'page' : undefined} onClick={() => setTab(id)}>{name}</button>)}</nav>
        <span className="who">{me.user}<button onClick={signOut}>Sign out</button></span></>}</div></header>
    <main className="wrap">{me === undefined ? null : !me ? <Login onLogin={setMe} /> : View ? <View /> : <p className="card">This account has no role yet. Ask the administrator to add one.</p>}</main>
    <footer className="wrap">A match can identify a copy. It cannot establish who leaked it. A rewrite can remove the evidence.</footer></>)
}
