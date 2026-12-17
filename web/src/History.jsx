import React, { useState, useEffect } from 'react'
import { call, when, plural } from './api.js'
import Result from './Result.jsx'

export default function History() {
  const [rows, setRows] = useState(null), [open, setOpen] = useState(null), [err, setErr] = useState('')
  useEffect(() => { call('/api/results').then(setRows).catch(e => setErr(e.message)) }, [])
  const show = id => { setErr(''); call('/api/results/' + id).then(setOpen).catch(e => setErr(e.message)) }
  if (open) return (<><button className="quiet back" onClick={() => setOpen(null)}>Back to all results</button><h1>{open.case_title}</h1><p className="lead">{when(open.created)}{open.note && ` · ${open.note}`}</p><Result r={open} /></>)
  return (<><h1>Past results</h1><p className="lead">Every analysis is kept here with its photos’ measurements and report.</p>{err && <p className="err" role="alert">{err}</p>}
    {rows && !rows.length && <p className="card empty">Nothing yet. Results appear here after you trace a leak.</p>}
    {rows && rows.length > 0 && <div className="card scroll"><table className="hist"><thead><tr><th>Date</th><th>Exam</th><th>Result</th><th>Evidence</th><th>By</th><th></th></tr></thead><tbody>
      {rows.map(r => <tr key={r.id}><td>{when(r.created)}</td><td>{r.case_title}{r.note && <span className="meta">{r.note}</span>}</td><td><span className={'pill ' + (r.accept ? 'ok' : 'no')}>{r.accept ? r.best_centre : 'No match'}</span></td>
        <td>{plural(r.n_photos, 'photo')}{r.n_text ? ' · ' + plural(r.n_text, 'fragment') : ''}</td><td>{r.by}</td><td><button className="link" onClick={() => show(r.id)}>Open</button> <a href={`/api/results/${r.id}/report`}>PDF</a></td></tr>)}</tbody></table><p className="hint">{plural(rows.length, 'result')}</p></div>}</>)
}
