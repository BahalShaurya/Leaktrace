import React, { useState, useEffect } from 'react'
import { call, when, plural } from './api.js'
import Line, { EXAMPLE } from './Line.jsx'

export default function Home({ me, go }) {
  const prep = me.roles.includes('preparer'), inv = me.roles.includes('investigator')
  const [cases, setCases] = useState(null), [rows, setRows] = useState(null), [err, setErr] = useState('')
  useEffect(() => { const no = e => setErr(e.message); call('/api/cases').then(setCases).catch(no); if (inv) call('/api/results').then(setRows).catch(no) }, [])
  return <>
    <section className="band"><div className="wrap home">
      <div><h1>Every centre’s copy is spaced a little differently.</h1>
        <p>If a paper leaks, a clear photo of a page can show which copy it came from.</p>
        <div className="buttons">{inv && <button className="go" onClick={() => go('inv')}>Trace a leaked copy</button>}{prep && <button className={inv ? 'quiet' : 'go'} onClick={() => go('prep')}>Prepare an exam</button>}</div></div>
      <div className="example"><p className="hint">Example, not a real exam</p><Line words={EXAMPLE} second="Hubballi" /></div>
    </div></section>
    <div className="wrap page">
      {err && <p className="err" role="alert">{err}</p>}
      {cases && !cases.length && prep && <section className="part"><h2>Getting started</h2><ol className="start">
        <li><b>Prepare an exam.</b> Add the paper and the list of centres. LeakTrace makes one PDF for each centre.</li>
        <li><b>Print and send.</b> Print at 100% and give each centre only its own file.</li>
        <li><b>Trace, if it ever leaks.</b> Add a photo or the retyped questions, with the exam’s secret key.</li></ol></section>}
      {cases && cases.length > 0 && <section className="part"><h2>Latest exams</h2><div><ul className="list">{cases.slice(0, 4).map(c => <li key={c.case_id}>
        <b>{c.title}</b><span className="meta">{plural(c.n_centres, 'centre')} · {when(c.created)}</span></li>)}</ul>{prep && cases.length > 4 && <button className="link" onClick={() => go('prep')}>All {cases.length} exams</button>}</div></section>}
      {inv && rows && <section className="part"><h2>Latest results</h2>{rows.length ? <div><ul className="list">{rows.slice(0, 4).map(r => <li key={r.id}>
        <button className="link" onClick={() => go('hist/' + r.id)}>{r.accept ? r.best_centre : 'No centre identified'}</button><span className="meta">{r.case_title} · {when(r.created)}</span></li>)}</ul>{rows.length > 4 && <button className="link" onClick={() => go('hist')}>All {rows.length} results</button>}</div>
        : <p className="empty">No leaks traced yet.</p>}</section>}
    </div></>
}
