import React, { useRef, useState } from 'react'
import { call, form } from './api.js'
import Handwriting from './Handwriting.jsx'

export default function Classroom() {
  const [draw, setDraw] = useState(null), [show, setShow] = useState(false)
  const [value, setValue] = useState(''), [out, setOut] = useState(null)
  const [readerBusy, setReaderBusy] = useState(false), [busy, setBusy] = useState(false)
  const [error, setError] = useState(''), [answer, setAnswer] = useState(null)
  const [round, setRound] = useState(0), [edited, setEdited] = useState(false)
  const seq = useRef(0)
  function clear() {
    seq.current++
    setAnswer(null); setOut(null); setError(''); setValue(''); setEdited(false)
    setRound(r => r + 1)
  }
  async function pick() {
    setBusy(true); clear()
    try { setDraw(await call('/api/classroom/draw', { method: 'POST' })); setShow(true) }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function check(text, corrected) {
    const id = ++seq.current
    setError(''); setBusy(true)
    try {
      // No draw identifier, source file, filename or answer goes to this endpoint.
      const result = await call('/api/classroom/trace', { method: 'POST', body: form({ text }) })
      if (id === seq.current) { setOut(result); setEdited(corrected) }
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function reveal() {
    setBusy(true)
    try {
      const data = await call('/api/classroom/reveal', { method: 'POST', body: form({ nonce: draw.nonce, proof: draw.ticket }) })
      setAnswer(data.centre)
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  const locked = busy || readerBusy
  return <>
    <h1>Teacher demo</h1>
    <p className="lead">Ten centres get the same one-page science quiz. Small changes to the instructions distinguish each copy.</p>
    <div className="cols classroom">
      <section className="card">
        <h2>1. Pick a paper</h2>
        <p>Draw a random copy and write all ten questions by hand. Keep words like <b>Name</b> and <b>List</b> exactly as shown.</p>
        <div className="inline">
          <button className="go" disabled={locked} onClick={pick}>{draw ? 'Draw again' : 'Draw a random paper'}</button>
          <a href="/api/classroom/pack">Download all 10 PDFs</a>
        </div>
        {draw && <>
          <button className="link fold" onClick={() => setShow(!show)}>{show ? 'Hide paper' : 'Show paper'}</button>
          {show && <ol className="quiz">{draw.questions.map((q, i) => <li key={i}>{q}</li>)}</ol>}
          <p className="hint">The selected centre stays hidden until you reveal it. Drawing again clears the transcript.</p>
        </>}
        {!draw && <p className="hint">For a paper draw, print the PDFs first. Keep track of the filenames privately and shuffle the pages. The detector also works without a digital draw.</p>}
      </section>
      <section className="card">
        <h2>2. Photograph and trace</h2>
        <Handwriting key={round} value={value} change={s => { seq.current++; setValue(s); setOut(null); setError('') }}
          onRead={s => check(s, false)} onBusy={setReaderBusy} />
        <button className="go" disabled={locked || !value.trim()} onClick={() => check(value, true)}>Trace transcript</button>
        {error && <p role="alert" className="err">{error}</p>}
        {out && <section className={'verdict ' + (out.centre ? 'ok' : 'no')} aria-live="polite">
          <p className="tag">{edited ? 'From reviewed text' : 'From the photo'}</p>
          <h2>{out.centre || 'Inconclusive'}</h2>
          <p>{out.observed} of {out.available} choices readable · 15 needed</p>
          {out.reason && <p>{out.reason}</p>}
          {draw && !answer && <button className="quiet" disabled={locked} onClick={reveal}>Reveal drawn centre</button>}
        </section>}
        {answer && <p role="status"><b>Drawn paper · {answer}</b>{out?.centre && (out.centre === answer ? ' · Match' : ' · Different copy')}</p>}
      </section>
    </div>
    <p className="hint">This public exercise stays separate from case history. Only the transcript enters the comparison. Use Trace a leak for a prepared exam.</p>
  </>
}
