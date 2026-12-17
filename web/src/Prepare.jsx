import React, { useState, useEffect, useRef } from 'react'
import { call, form, when, plural } from './api.js'
import FilePick from './FilePick.jsx'

export default function Prepare() {
  const [paper, setPaper] = useState([]), [centres, setCentres] = useState([]), [key, setKey] = useState(''), [show, setShow] = useState(false)
  const [lang, setLang] = useState('en'), [delta, setDelta] = useState('0.30'), [eps, setEps] = useState('0.30')
  const [job, setJob] = useState(null), [st, setSt] = useState(null), [err, setErr] = useState(''), [cases, setCases] = useState(null), timer = useRef(null)
  const refresh = () => call('/api/cases').then(setCases).catch(e => setErr(e.message))
  useEffect(() => { refresh(); return () => clearInterval(timer.current) }, [])
  const running = st && st.state === 'running'

  async function start(e) {
    e.preventDefault(); setErr(''); setSt(null); setJob(null)
    try {
      const j = await call('/api/prepare', { method: 'POST', body: form({ paper: paper[0], centres: centres[0], key, lang, delta, eps }) })
      setJob(j.case_id); setSt({ state: 'running', done: 0, total: j.centres }); clearInterval(timer.current)
      timer.current = setInterval(async () => {
        try { const s = await call('/api/prepare/' + j.case_id); setSt(s); if (s.state !== 'running') { clearInterval(timer.current); refresh() } }
        catch (x) { setErr(x.message); clearInterval(timer.current); setSt(null) }
      }, 1200)
    } catch (x) { setErr(x.message) }
  }
  function randomKey() {
    const a = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', out = []
    while (out.length < 24) for (const b of crypto.getRandomValues(new Uint8Array(32))) if (b < 224 && out.length < 24) out.push(a[b % 56])
    setKey(out.join('')); setShow(true)
  }
  return (<>
    <h1>Prepare marked copies</h1>
    <p className="lead">Each centre gets its own copy of the paper, with a hidden spacing pattern only your secret key can read.</p>
    <div className="cols">
      <form className="card" onSubmit={start}>
        <FilePick label="Exam paper" hint="A .txt file with a blank line between questions, or a LeakTrace .json file" accept=".json,.txt" files={paper} onFiles={setPaper} />
        <FilePick label="List of centres" hint="A .csv or .txt file with one centre name per line, up to 5,000" accept=".csv,.txt" files={centres} onFiles={setCentres} />
        <div className="field"><label htmlFor="k">Secret key</label>
          <div className="inline"><input id="k" type={show ? 'text' : 'password'} autoComplete="off" spellCheck="false" value={key} onChange={e => setKey(e.target.value)} aria-describedby="kh" />
            <button type="button" className="quiet" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button><button type="button" className="quiet" onClick={randomKey}>Create one</button></div>
          <span className="hint" id="kh">At least 12 characters. Save it somewhere safe now: LeakTrace never stores it, and without it a leak can’t be traced.</span></div>
        <div className="field"><label htmlFor="l">Language</label><select id="l" value={lang} onChange={e => setLang(e.target.value)}><option value="en">English</option><option value="hi">Hindi</option></select></div>
        <details><summary>Shift size</summary>
          <p className="hint">Larger shifts survive worse photos but are easier to notice. Keep 0.30 unless a print test shows you need more.</p>
          <div className="row"><div className="field"><label htmlFor="d">Words (pt)</label><input id="d" type="number" step="0.05" min="0.05" max="1.5" value={delta} onChange={e => setDelta(e.target.value)} /></div>
            <div className="field"><label htmlFor="e">Lines (pt)</label><input id="e" type="number" step="0.05" min="0.05" max="1.5" value={eps} onChange={e => setEps(e.target.value)} /></div></div></details>
        <button className="go" disabled={!paper.length || !centres.length || key.length < 12 || running}>{running ? 'Making copies…' : 'Make copies'}</button>
        {err && <p className="err" role="alert">{err}</p>}
        {st && <div className="status" role="status">
          {st.state !== 'error' && <><div className="bar"><div style={{ width: 100 * st.done / Math.max(1, st.total) + '%' }} /></div><p>{st.state === 'done' ? `${plural(st.total, 'copy').replace('copys', 'copies')} ready in case ${job}.` : `${st.done} of ${st.total} copies made`}</p></>}
          {st.state === 'error' && <p className="err">The copies could not be made: {st.error}</p>}
          {st.state === 'done' && <><a className="button" href={`/api/prepare/${job}/zip`}>Download copies</a><p className="hint">Print at 100% (“Actual size”), and give each centre only its own file.</p></>}
        </div>}
      </form>
      <section className="card"><h2>Earlier cases</h2>
        {cases && !cases.length && <p className="empty">No cases yet. The copies you make will be listed here.</p>}
        {cases && cases.length > 0 && <ul className="list">{cases.map(c => <li key={c.case_id}>
          <b>{c.title}</b><span className="meta">Case {c.case_id} · {plural(c.n_centres, 'centre')} · {when(c.created)}</span>
          <span className="acts"><a href={`/api/prepare/${c.case_id}/zip`}>Marked copies</a><a href={`/api/prepare/${c.case_id}/original`}>Unmarked original</a></span></li>)}</ul>}
        <p className="hint">Keep the unmarked original secret: a leak of it can’t be traced. Downloads are logged.</p></section>
    </div></>)
}
