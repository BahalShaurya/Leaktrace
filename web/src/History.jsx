import React, { useState, useEffect } from 'react'
import { call, when, plural } from './api.js'
import Result from './Result.jsx'

export default function History({ id, go }) {
  const [rows, setRows] = useState(null), [open, setOpen] = useState(null), [err, setErr] = useState('')
  useEffect(() => {
    setErr(''); setOpen(null)
    let on = true
    const [url, set] = id ? ['/api/results/' + encodeURIComponent(id), setOpen] : ['/api/results', setRows]
    call(url).then(x => on && set(x)).catch(e => on && setErr(e.message))
    return () => { on = false }
  }, [id])
  if (id && open) return <Result r={open} back={['Back to all results', () => go('hist')]} />
  return (<div className="wrap page"><h1>Past results</h1><p className="lead">Every analysis is kept here with its photos’ measurements and report.</p>
    {err && <p className="err" role="alert">{err}{id && <> <button className="link" onClick={() => go('hist')}>Back to all results</button></>}</p>}
    {!id && rows && !rows.length && <p className="empty">Nothing yet. Results appear here after you trace a leak.</p>}
    {!id && rows && rows.length > 0 && <div className="scroll"><table className="hist"><thead><tr><th>Result</th><th>Exam</th><th>Evidence</th><th>By</th><th>Date</th><th><span className="sr">Actions</span></th></tr></thead><tbody>
      {rows.map(r => <tr key={r.id}><td className={r.accept ? 'found' : 'empty'}>{r.accept ? r.best_centre : 'No match'}</td><td>{r.case_title}{r.note && <span className="meta">{r.note}</span>}<span className="meta phone">{when(r.created)}</span></td>
        <td>{[r.n_photos && plural(r.n_photos, 'photo'), r.n_text && plural(r.n_text, 'fragment')].filter(Boolean).join(' · ')}</td><td>{r.by}</td><td>{when(r.created)}</td><td><button className="link" onClick={() => go('hist/' + r.id)}>Open</button> <a href={`/api/results/${r.id}/report`}>PDF</a></td></tr>)}</tbody></table><p className="hint">{plural(rows.length, 'result')}</p></div>}</div>)
}
