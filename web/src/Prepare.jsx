import React, { useState, useEffect, useRef } from 'react'
import { call, form, when, plural } from './api.js'
import FilePick from './FilePick.jsx'
import Review from './Review.jsx'

const TEXT = /\.(json|txt)$/i

export default function Prepare() {
  const [paper, setPaper] = useState([]), [centres, setCentres] = useState([]), [key, setKey] = useState(''), [show, setShow] = useState(false)
  const [lang, setLang] = useState('en'), [delta, setDelta] = useState('0.30'), [eps, setEps] = useState('0.30')
  const [job, setJob] = useState(null), [st, setSt] = useState(null), [err, setErr] = useState(''), [cases, setCases] = useState(null), timer = useRef(null)
  const refresh = () => call('/api/cases').then(setCases).catch(e => setErr(e.message))
  useEffect(() => { refresh(); return () => clearInterval(timer.current) }, [])
  const running = st && st.state === 'running'
  const [mode, setMode] = useState('spacing'), [review, setReview] = useState(null)
  const [approved, setApproved] = useState(false), [excluded, setExcluded] = useState([])
  const [busy, setBusy] = useState(false)
  // A PDF, Word file or photo becomes an editable draft that the preparer must check.
  const [draft, setDraft] = useState(null), [checked, setChecked] = useState(false), [reading, setReading] = useState(false), seq = useRef(0)
  const parts = draft && {
    title: draft.title.trim(),
    instructions: draft.instructions.split('\n').map(t => t.trim()).filter(Boolean),
    questions: draft.questions.split(/\n\s*\n/).map(t => t.replace(/\s*\n\s*/g, ' ').trim()).filter(Boolean),
  }
  const automatic = mode === 'automatic', layered = mode !== 'spacing'
  const reviewing = layered && !review
  function reset() {
    setApproved(false); setExcluded([]); setReview(null); setErr(''); setSt(null)
  }
  async function load(files, language = lang) {
    const id = ++seq.current
    reset(); setPaper(files); setDraft(null); setChecked(false)
    const f = files[0]
    if (!f || TEXT.test(f.name)) return setReading(false)
    setReading(true)
    try {
      const d = await call('/api/paper/extract', { method: 'POST', body: form({ paper: f, lang: language }) })
      if (id === seq.current) setDraft({ ...d, instructions: d.instructions.join('\n'), questions: d.questions.join('\n\n') })
    } catch (x) { if (id === seq.current) { setErr(x.message); setPaper([]) } }
    finally { if (id === seq.current) setReading(false) }
  }
  function edit(field, value) { reset(); setChecked(false); setDraft(d => ({ ...d, [field]: value })) }
  function toggle(id) {
    setApproved(false)
    setExcluded(items => items.includes(id) ? items.filter(i => i !== id) : [...items, id])
  }

  async function start(e) {
    e.preventDefault()
    if (busy || running || (layered && review && !approved)) return
    setErr(''); setSt(null); setJob(null); setBusy(true)
    try {
      const file = parts ? new File([JSON.stringify({ lang, subtitle: '', ...parts })], 'paper.json', { type: 'application/json' }) : paper[0]
      const source = { paper: file, centres: centres[0], lang, automatic }
      if (reviewing) {
        setReview(await call('/api/inspect', { method: 'POST', body: form(source) }))
        return
      }
      const data = form({ ...source, key, delta, eps, wording: layered })
      if (layered) data.set('approved_pairs', JSON.stringify(review.pairs.filter(p => !excluded.includes(p.question))))
      const j = await call('/api/prepare', { method: 'POST', body: data })
      setShow(false)
      setJob(j.case_id); setSt({ state: 'running', done: 0, total: j.centres }); clearInterval(timer.current)
      timer.current = setInterval(async () => {
        try { const s = await call('/api/prepare/' + j.case_id); setSt(s); if (s.state !== 'running') { clearInterval(timer.current); refresh() } }
        catch (x) { setErr(x.message); clearInterval(timer.current); setSt(null) }
      }, 1200)
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  function randomKey() {
    const a = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', out = []
    while (out.length < 24) for (const b of crypto.getRandomValues(new Uint8Array(32))) if (b < 224 && out.length < 24) out.push(a[b % 56])
    setKey(out.join('')); setShow(true)
  }
  return (<>
    <h1>Prepare marked copies</h1>
    <p className="lead">Create image-only PDFs with a different spacing pattern for every centre. Add reviewed wording to trace retyped text.</p>
    <div className="cols">
      <form className="card" onSubmit={start}>
        <fieldset disabled={busy || running}>
        <FilePick label="Exam paper" hint="PDF, Word (.docx), photo or scan, plain text with a blank line between questions, or a LeakTrace JSON file" accept=".json,.txt,.pdf,.docx,.png,.jpg,.jpeg" files={paper} onFiles={v => { if (!busy && !running) load(v) }} />
        {reading && <p className="hint" role="status">Reading the paper… a scan or photo can take a minute.</p>}
        {draft && <div className="field draft">
          <h3>Check the paper</h3>
          <p className="hint">{draft.ocr ? 'Read from a scan or photo by OCR. Compare every word with the original, especially numbers, marks and symbols.' : 'Text taken from the file. Check where each question starts and ends.'}
            {!draft.numbered && ' No question numbers were found, so each line became a question. Join or split them below.'} Question numbers are added automatically.</p>
          <label htmlFor="dt">Title</label>
          <input id="dt" type="text" value={draft.title} onChange={e => edit('title', e.target.value)} />
          <label htmlFor="di">Instructions · one per line</label>
          <textarea id="di" rows={4} value={draft.instructions} onChange={e => edit('instructions', e.target.value)} />
          <label htmlFor="dq">Questions · a blank line between questions · {plural(parts.questions.length, 'question')}</label>
          <textarea id="dq" rows={12} value={draft.questions} onChange={e => edit('questions', e.target.value)} />
          <label className="choice"><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)} /> I checked the title and every question against the original</label>
        </div>}
        <FilePick label="List of centres" hint="A .csv or .txt file with one centre name per line, up to 5,000" accept=".csv,.txt" files={centres} onFiles={v => { if (!busy && !running) {reset(); setCentres(v)} }} />
        <div className="field"><label htmlFor="mode">Watermark layers</label>
          <select id="mode" value={mode} onChange={e => { reset(); setMode(e.target.value) }}>
            <option value="spacing">Spacing only</option>
            <option value="automatic">Spacing + automatic grammar</option>
            <option value="supplied">Spacing + supplied wording</option>
          </select>
          <span className="hint">{automatic ? 'Generate English or Hindi alternatives locally from the original questions. Supplied pairs are ignored.' : layered ? 'Upload JSON with an alternatives array.' : 'Keep the wording identical on all copies.'}</span>
        </div>
        <div className="field"><label htmlFor="l">Paper language</label><select id="l" value={lang} onChange={e => { setLang(e.target.value); if (draft?.ocr) load(paper, e.target.value); else reset() }}><option value="en">English</option><option value="hi">Hindi</option></select></div>
        {review && <Review report={review} approved={approved} excluded={excluded} toggle={toggle} onChange={e => setApproved(e.target.checked)} />}
        {!reviewing && <>
        <div className="field"><label htmlFor="k">Secret key</label>
          <div className="inline"><input id="k" type={show ? 'text' : 'password'} autoComplete="off" spellCheck="false" value={key} onChange={e => setKey(e.target.value)} aria-describedby="kh" />
            <button type="button" className="quiet" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button><button type="button" className="quiet" onClick={randomKey}>Create one</button></div>
          <span className="hint" id="kh">At least 12 characters. Save it somewhere safe now: LeakTrace never stores it, and without it a leak can’t be traced.</span></div>
        <details><summary>Shift size</summary>
          <p className="hint">Larger shifts survive worse photos but are easier to notice. Keep 0.30 unless a print test shows you need more.</p>
          <div className="row"><div className="field"><label htmlFor="d">Words (pt)</label><input id="d" type="number" step="0.05" min="0.05" max="1.5" value={delta} onChange={e => setDelta(e.target.value)} /></div>
            <div className="field"><label htmlFor="e">Lines (pt)</label><input id="e" type="number" step="0.05" min="0.05" max="1.5" value={eps} onChange={e => setEps(e.target.value)} /></div></div></details>
        </>}
        <button className="go" disabled={!paper.length || !centres.length || reading || (draft && (!checked || !parts.title || !parts.questions.length)) || (!reviewing && (key.trim().length < 12 || (layered && !approved))) || busy || running}>
          {busy ? 'Checking paper…' : running ? 'Making copies…' : reviewing ? 'Review wording' : 'Make copies'}
        </button>
        </fieldset>
        {err && <p className="err" role="alert">{err}</p>}
        {st && <div className="status" role="status">
          {st.state !== 'error' && <><div className="bar"><div style={{ width: 100 * st.done / Math.max(1, st.total) + '%' }} /></div><p>{st.state === 'done' ? `${plural(st.total, 'copy').replace('copys', 'copies')} ready in case ${job}.` : `${st.done} of ${st.total} copies made`}</p></>}
          {st.state === 'error' && <p className="err">The copies could not be made: {st.error}</p>}
          {st.state === 'done' && <><a className="button" href={`/api/prepare/${job}/zip`}>Download copies</a><p className="hint">Print at 100% (“Actual size”), and give each centre only its own file.</p></>}
        </div>}
      </form>
      <section className="card"><h2>Try a mock paper</h2>
        <p className="hint"><a href="/api/example/english.json">English</a> · <a href="/api/example/hindi.json">Hindi</a> · <a href="/api/example/layered.json">Supplied pairs</a> · <a href="/api/example/centres.csv">Centre list</a></p>
        <h2>Earlier cases</h2>
        {cases && !cases.length && <p className="empty">No cases yet. The copies you make will be listed here.</p>}
        {cases && cases.length > 0 && <ul className="list">{cases.map(c => <li key={c.case_id}>
          <b>{c.title}</b><span className="meta">Case {c.case_id} · {plural(c.n_centres, 'centre')} · {when(c.created)}</span>
          <span className="hint">{c.wording ? c.wording + ' wording choices + spacing' : 'Spacing only'}</span>
          <span className="acts">{c.archive && <a href={`/api/prepare/${c.case_id}/zip`}>Marked copies</a>}<a href={`/api/prepare/${c.case_id}/original`}>Unmarked original</a></span></li>)}</ul>}
        <p className="hint">Keep the unmarked original secret: a leak of it can’t be traced. Downloads are logged.</p></section>
    </div></>)
}
