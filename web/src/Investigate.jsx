import React, { useState, useEffect, useRef } from 'react'
import { call, form, plural } from './api.js'
import FilePick from './FilePick.jsx'
import Result from './Result.jsx'

export default function Investigate() {
  const [cases, setCases] = useState(null), [caseId, setCaseId] = useState(''), [key, setKey] = useState(''), [photos, setPhotos] = useState([]), [note, setNote] = useState('')
  const [busy, setBusy] = useState(false), [out, setOut] = useState(null), [err, setErr] = useState(''), top = useRef(null)
  useEffect(() => { call('/api/cases').then(c => { setCases(c); if (c[0]) setCaseId(c[0].case_id) }).catch(e => setErr(e.message)) }, [])
  useEffect(() => { if (out) top.current?.scrollIntoView({ block: 'start' }) }, [out])
  async function run(e) {
    e.preventDefault(); setBusy(true); setErr(''); setOut(null)
    try { setOut(await call('/api/decode', { method: 'POST', body: form({ photo: photos, case_id: caseId, key, note }) })) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  return (<>
    <h1>Trace a leak</h1>
    <p className="lead">Add photos of the leaked paper to find which centre’s copy they show.</p>
    <form className="card narrow" onSubmit={run}>
      {cases && !cases.length && <p className="empty">There are no cases yet. Marked copies have to be made before a leak can be traced.</p>}
      <div className="field"><label htmlFor="c">Exam</label><select id="c" value={caseId} onChange={e => setCaseId(e.target.value)} disabled={!cases?.length}>{(cases || []).map(c => <option key={c.case_id} value={c.case_id}>{c.title} · {c.case_id} · {plural(c.n_centres, 'centre')}</option>)}</select></div>
      <div className="field"><label htmlFor="k">Secret key for this exam</label><input id="k" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} /></div>
      <FilePick images multiple label="Photos of the leaked paper" hint="Up to 10 photos of the same copy. Small crops add up, but leave out blurry ones." accept="image/*" files={photos} onFiles={setPhotos} />
      <div className="field"><label htmlFor="n">Note for the report (optional)</label><input id="n" type="text" maxLength="500" placeholder="Where the photos were found" value={note} onChange={e => setNote(e.target.value)} /></div>
      <button className="go" disabled={!photos.length || !caseId || !key || busy}>{busy ? 'Analysing…' : 'Analyse'}</button>
      {busy && <p className="hint" role="status">This takes about 10 to 30 seconds for each photo.</p>}
      {err && <p className="err" role="alert">{err}</p>}
    </form>
    <div ref={top} className="anchor">{out && <Result key={out.id} r={out} />}</div></>)
}
