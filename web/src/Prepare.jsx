import React, { useState, useEffect, useRef } from 'react'
import { call, form, when, plural } from './api.js'
import FilePick from './FilePick.jsx'
import Review from './Review.jsx'

const STEPS = ['Paper', 'Centres and marks', 'Review', 'Key and copies']
const TEXT = /\.(json|txt)$/i
// A block such as "Part B" on its own names the questions after it. Same rule as common/order.py.
const PART = /^\W*(part|section|भाग|खंड|खण्ड)\W*([a-z]|[ivx]{1,4}|\d{1,2}|[क-ङ]|[०-९]{1,2})\W*$/i

function blocks(text) {
  const questions = [], sections = []
  for (const b of text.split(/\n\s*\n/).map(t => t.replace(/\s*\n\s*/g, ' ').trim()).filter(Boolean)) {
    if (PART.test(b)) sections.push([questions.length, b])
    else questions.push(b)
  }
  return { questions, sections: sections.filter(([i], k) => i < questions.length && sections[k + 1]?.[0] !== i) }
}

export default function Prepare() {
  const [paper, setPaper] = useState([]), [centres, setCentres] = useState([]), [key, setKey] = useState(''), [show, setShow] = useState(false)
  const [lang, setLang] = useState('en'), [delta, setDelta] = useState('0.30'), [eps, setEps] = useState('0.30')
  const [job, setJob] = useState(null), [st, setSt] = useState(null), [err, setErr] = useState(''), [cases, setCases] = useState(null), timer = useRef(null)
  const refresh = () => call('/api/cases').then(setCases).catch(e => setErr(e.message))
  useEffect(() => { refresh(); return () => clearInterval(timer.current) }, [])
  const running = st && st.state === 'running'
  const [mode, setMode] = useState('automatic'), [review, setReview] = useState(null)
  const [approved, setApproved] = useState(false), [excluded, setExcluded] = useState([])
  const [busy, setBusy] = useState(false)
  // A PDF, Word file or photo becomes an editable draft that the preparer must check.
  const [draft, setDraft] = useState(null), [checked, setChecked] = useState(false), [reading, setReading] = useState(false), seq = useRef(0)
  const parts = draft && {
    title: draft.title.trim(),
    instructions: draft.instructions.split('\n').map(t => t.trim()).filter(Boolean),
    ...blocks(draft.questions),
  }
  const automatic = mode === 'automatic', layered = mode !== 'spacing'
  const [shuffle, setShuffle] = useState(true)
  const reviewing = (layered || shuffle) && !review
  // Too few wording choices on a short paper: go on with the question order instead.
  const slots = (review?.pairs || []).filter(p => !excluded.includes(p.question)).reduce((n, p) => n + p.slots, 0)
  const few = layered && !!review && slots < review.minimum, useWording = layered && !few
  const orders = review?.order && (useWording ? review.order.most_with_wording : review.order.most)
  const blocked = !!review && ((few && !shuffle) || (shuffle && orders < review.centres))
  const [step, setStep] = useState(0), head = useRef(null)
  const paperReady = !!paper.length && !reading && (!draft || (checked && !!parts.title && !!parts.questions.length))
  // The furthest step the answers so far allow. A change to an earlier step takes the later ones back.
  const most = !paperReady ? 0 : !centres.length || reviewing ? 1 : review && (!approved || blocked) ? 2 : 3
  const on = Math.min(step, most), steps = layered || shuffle ? [0, 1, 2, 3] : [0, 1, 3]
  function move(n) { setStep(n); head.current?.focus({ preventScroll: true }); window.scrollTo(0, 0) }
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
      const names = Object.fromEntries(d.sections || [])
      if (id === seq.current) setDraft({ ...d, instructions: d.instructions.join('\n'), questions: d.questions.flatMap((q, i) => names[i] ? [names[i], q] : [q]).join('\n\n') })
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
    if (busy || running) return
    if (on === 0) return paperReady && move(1)
    if (on === 1 && !centres.length) return
    if (on === 1 && !reviewing) return move(review ? 2 : 3)
    if (on === 2) return approved && !blocked && move(3)
    setErr(''); setSt(null); setJob(null); setBusy(true)
    try {
      const file = parts ? new File([JSON.stringify({ lang, subtitle: '', ...parts })], 'paper.json', { type: 'application/json' }) : paper[0]
      const source = { paper: file, centres: centres[0], lang, shuffle }
      if (reviewing) {
        setReview(await call('/api/inspect', { method: 'POST', body: form({ ...source, automatic, layered }) }))
        move(2)
        return
      }
      const data = form({ ...source, key, delta, eps, automatic: automatic && useWording, wording: useWording })
      if (useWording) data.set('approved_pairs', JSON.stringify(review.pairs.filter(p => !excluded.includes(p.question))))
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
  const ready = [paperReady, !!centres.length, approved && !blocked, key.trim().length >= 12][on]
  const at = n => ({ className: 'step', hidden: on !== n })
  return (<div className="wrap page">
    <h1>Prepare marked copies</h1>
    <p className="lead">Make one PDF for each centre, each with its own hidden marks.</p>
    <ol className="steps" aria-label="Steps">{steps.map((n, i) => <li key={n}><button type="button" aria-current={on === n ? 'step' : undefined} className={n < on ? 'done' : ''} disabled={busy || running || n > most || (n === 2 && !review)} onClick={() => move(n)}><i>{i + 1}</i><span>{STEPS[n]}</span></button></li>)}</ol>
    <div className="cols">
      <form onSubmit={start}>
        <h2 ref={head} tabIndex={-1} className="stephead">{['Add the exam paper', 'Choose centres and marks', 'Review the changes', 'Set the key and make the copies'][on]}</h2>
        <fieldset disabled={busy || running}>
        <div {...at(0)}>
        <div className="field"><label htmlFor="l">Paper language</label><select id="l" value={lang} onChange={e => { setLang(e.target.value); if (draft?.ocr) load(paper, e.target.value); else reset() }}><option value="en">English</option><option value="hi">Hindi</option></select></div>
        <FilePick label="Exam paper" hint="PDF, Word (.docx), photo or scan, plain text with a blank line between questions, or a LeakTrace JSON file" accept=".json,.txt,.pdf,.docx,.png,.jpg,.jpeg" files={paper} onFiles={v => { if (!busy && !running) load(v) }} />
        {reading && <p className="hint" role="status">Reading the paper… a scan or photo can take a minute.</p>}
        {draft && <div className="field draft">
          <h2>Check the paper</h2>
          <p className="hint">{draft.ocr ? 'Read from a scan or photo by OCR. Compare every word with the original, especially numbers, marks and symbols.' : 'Text taken from the file. Check where each question starts and ends.'}
            {!draft.numbered && ' No question numbers were found, so each line became a question. Join or split them below.'} Question numbers are added automatically.</p>
          <label htmlFor="dt">Title</label>
          <input id="dt" type="text" value={draft.title} onChange={e => edit('title', e.target.value)} />
          <label htmlFor="di">Instructions, one per line</label>
          <textarea id="di" rows={4} value={draft.instructions} onChange={e => edit('instructions', e.target.value)} />
          <label htmlFor="dq">Questions, with a blank line between them · {plural(parts.questions.length, 'question')}{parts.sections.length > 0 && ' in ' + plural(parts.sections.length, 'part')}</label>
          <textarea id="dq" rows={12} value={draft.questions} onChange={e => edit('questions', e.target.value)} />
          <label className="choice"><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)} /> I checked the title and every question against the original</label>
        </div>}
        </div>
        <div {...at(1)}>
        <FilePick label="List of centres" hint="A .csv or .txt file with one centre name per line, up to 5,000" accept=".csv,.txt" files={centres} onFiles={v => { if (!busy && !running) {reset(); setCentres(v)} }} />
        <div className="field"><label htmlFor="mode">Marks</label>
          <select id="mode" value={mode} onChange={e => { reset(); setMode(e.target.value) }}>
            <option value="automatic">Spacing + automatic wording (recommended)</option>
            <option value="supplied">Spacing + supplied wording</option>
            <option value="spacing">Spacing only</option>
          </select>
          <span className="hint">{automatic ? 'Generate English or Hindi alternatives locally from the original questions. Supplied pairs are ignored.' : layered ? 'Upload JSON with an alternatives array.' : 'Keep the wording identical on all copies. A copy that is retyped or written out by hand cannot be traced.'}</span>
        </div>
        <div className="field"><label className="choice"><input id="shuffle" type="checkbox" checked={shuffle} onChange={e => { reset(); setShuffle(e.target.checked) }} /> Give every centre its own question order</label>
          <span className="hint">{shuffle ? 'The order survives rewriting. Each centre then needs its own answer key order, which you can download with the copies.' : 'All copies have the same order. A fully rewritten copy cannot be traced.'}</span></div>
        </div>
        <div {...at(2)}>{review && <Review report={review} approved={approved} excluded={excluded} toggle={toggle} few={few} orders={orders} blocked={blocked} shuffle={shuffle} onChange={e => setApproved(e.target.checked)} />}</div>
        <div {...at(3)}>
        <div className="field"><label htmlFor="k">Secret key</label>
          <div className="inline"><input id="k" type={show ? 'text' : 'password'} autoComplete="off" spellCheck="false" value={key} onChange={e => setKey(e.target.value)} aria-describedby="kh" />
            <button type="button" className="quiet" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button><button type="button" className="quiet" onClick={randomKey}>Create one</button></div>
          <span className="hint" id="kh">At least 12 characters. Save it somewhere safe now: LeakTrace never stores it, and without it a leak can’t be traced.</span></div>
        <details><summary>Shift size</summary>
          <p className="hint">Larger shifts survive worse photos but are easier to notice. Keep 0.30 unless a print test shows you need more.</p>
          <div className="row"><div className="field"><label htmlFor="d">Words (pt)</label><input id="d" type="number" step="0.05" min="0.05" max="1.5" value={delta} onChange={e => setDelta(e.target.value)} /></div>
            <div className="field"><label htmlFor="e">Lines (pt)</label><input id="e" type="number" step="0.05" min="0.05" max="1.5" value={eps} onChange={e => setEps(e.target.value)} /></div></div></details>
        </div>
        <div className="buttons">
          <button className="go" disabled={!ready || busy || running}>
            {busy ? 'Checking paper…' : running ? 'Making copies…' : on === 0 ? 'Next' : on === 1 && reviewing ? (layered ? 'Review wording' : 'Review order') : on < 3 ? 'Next' : 'Make copies'}
          </button>
          {on > 0 && <button type="button" className="quiet" onClick={() => move(steps[steps.indexOf(on) - 1])}>Back</button>}
        </div>
        </fieldset>
        {err && <p className="err" role="alert">{err}</p>}
        {st && <div className={'status' + (st.state === 'done' ? ' notice' : '')} role="status">
          {st.state === 'running' && <><div className="bar"><div style={{ width: 100 * st.done / Math.max(1, st.total) + '%' }} /></div><p>{st.done} of {st.total} copies made</p></>}
          {st.state === 'error' && <p className="err">The copies could not be made: {st.error}</p>}
          {st.state === 'done' && <><h2>{plural(st.total, 'copy').replace('copys', 'copies')} ready</h2><p>Print at 100% (“Actual size”), and give each centre only its own file. This is case {job}.</p>
            <div className="buttons"><a className="button" href={`/api/prepare/${job}/zip`}>Download copies</a>{shuffle && <a href={`/api/prepare/${job}/order`}>Answer order for marking</a>}</div></>}
        </div>}
      </form>
      <aside>{on === 0 ? <><h2>No paper at hand?</h2><p>Try LeakTrace with a mock paper: <a href="/api/example/english.json">English</a>, <a href="/api/example/hindi.json">Hindi</a> or <a href="/api/example/layered.json">one with supplied wording</a>.</p></>
        : on === 1 ? <><h2>What each mark survives</h2><dl className="carry"><dt>Spacing</dt><dd>Photos and scans of the printed page.</dd><dt>Wording</dt><dd>Retyping word for word as well.</dd><dt>Question order</dt><dd>Rewriting and handwriting as well.</dd></dl><p>Need a list to try? <a href="/api/example/centres.csv">Mock centre list</a></p></>
        : on === 2 ? <><h2>Why review?</h2><p>Every centre gets a mix of the wordings you approve here. Each pair must mean the same, be equally hard and have the same answer.</p></>
        : <><h2>Keep the key safe</h2><p>The key decides every copy’s marks. Anyone who has it can work out which marks belong to which centre, so share it only with the people who trace leaks.</p></>}</aside>
    </div>
    <section className="part cases"><h2>Your exams</h2><div>
        {cases && !cases.length && <p className="empty">No exams yet. The copies you make will be listed here.</p>}
        {cases && cases.length > 0 && <ul className="list">{cases.map(c => <li key={c.case_id}>
          <div><b>{c.title}</b><span className="meta">Case {c.case_id} · {plural(c.n_centres, 'centre')} · {when(c.created)}</span>
          <span className="meta">{['Spacing', c.wording && c.wording + ' wording choices', c.shuffled && 'question order'].filter(Boolean).join(' + ')}{!c.wording && !c.shuffled && ' only'}</span></div>
          <span className="acts">{c.archive && <a href={`/api/prepare/${c.case_id}/zip`}>Marked copies</a>}{c.shuffled && <a href={`/api/prepare/${c.case_id}/order`}>Answer order</a>}<a href={`/api/prepare/${c.case_id}/original`}>Unmarked original</a></span></li>)}</ul>}
        <p className="hint">Keep the unmarked original secret: a leak of it can’t be traced. Downloads are logged.</p></div></section></div>)
}
