import React, { useState, useEffect } from 'react'
import { call, form, plural, when } from './api.js'
import FilePick from './FilePick.jsx'
import Result from './Result.jsx'
import Handwriting from './Handwriting.jsx'

export default function Investigate() {
  const [cases, setCases] = useState(null), [caseId, setCaseId] = useState(''), [key, setKey] = useState(''), [photos, setPhotos] = useState([]), [note, setNote] = useState('')
  const [busy, setBusy] = useState(false), [out, setOut] = useState(null), [err, setErr] = useState('')
  const [texts, setTexts] = useState(['']), [hand, setHand] = useState(false), [handText, setHandText] = useState(''), [reading, setReading] = useState(false)
  const [needsReview, setNeedsReview] = useState(false), [round, setRound] = useState(0)
  const chosen = cases?.find(c => c.case_id === caseId), wording = chosen?.wording
  // Text can always be compared with the exam's questions; only wording choices and question order can name a centre.
  const canText = !!(chosen?.text || wording)
  // A handwritten copy keeps the wording but loses the printed spacing, so only its reviewed text is sent.
  const handMode = canText && hand
  const fragments = !canText ? [] : handMode ? [handText].filter(t => t.trim()) : texts.filter(t => t.trim())
  const sentPhotos = handMode ? [] : photos
  const handBlock = !handMode ? '' : reading ? 'Wait for the reader to finish or stop it to type the questions.'
    : !fragments.length ? 'Analyse needs text. Read a page or type the leaked questions above.'
    : !key ? 'Enter the exam key above to enable Analyse.'
    : needsReview ? 'Check the changes against the photo and tick the review box to enable Analyse.' : ''
  function changeCase(id) {
    setReading(false); setNeedsReview(false); setCaseId(id); setKey(''); setTexts(['']); setHand(false); setHandText(''); setPhotos([]); setOut(null); setErr(''); setNote('')
  }
  useEffect(() => { call('/api/cases').then(c => { setCases(c); if (c[0]) setCaseId(c[0].case_id) }).catch(e => setErr(e.message)) }, [])
  useEffect(() => { window.scrollTo(0, 0) }, [out])
  async function run(e) {
    e.preventDefault()
    if (handMode && (reading || needsReview)) return
    setBusy(true); setErr(''); setOut(null)
    try { setOut(await call('/api/decode', { method: 'POST', body: form({ photo: sentPhotos, text: fragments, case_id: caseId, key, note }) })) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  // The form stays mounted under a result, so going back keeps the evidence.
  return (<>
    {out && <Result key={out.id} r={out} back={['Change the evidence', () => setOut(null)]} again={() => { setPhotos([]); setTexts(['']); setHandText(''); setHand(false); setNeedsReview(false); setNote(''); setReading(false); setRound(round + 1); setOut(null) }} />}
    <div className="wrap page" hidden={!!out}><h1>Trace a leak</h1>
    <p className="lead">Collect evidence from one copy. Retyped, rewritten or handwritten questions work too.</p>
    <div className="cols"><form onSubmit={run} onChange={() => { setOut(null); setErr('') }}>
      <fieldset disabled={busy}>
      {cases && !cases.length && <p className="empty">There are no cases yet. Marked copies have to be made before a leak can be traced.</p>}
      <div className="field"><label htmlFor="c">Exam</label><select id="c" value={caseId} onChange={e => changeCase(e.target.value)} disabled={!cases?.length}>{(cases || []).map(c => <option key={c.case_id} value={c.case_id}>{c.title} · {when(c.created)}</option>)}</select>
        {chosen && <span className="hint">Case {chosen.case_id} · {plural(chosen.n_centres, 'centre')}</span>}</div>
      <div className="field"><label htmlFor="k">Secret key for this exam</label><input id="k" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} /></div>
      {canText && <div className="field" role="radiogroup" aria-label="Kind of leaked copy">
        <span className="label">Kind of leaked copy</span>
        <label className="choice"><input type="radio" name="mode" checked={!hand} onChange={() => { setHand(false); setOut(null); setErr('') }} /> Printed copy · photos or typed text</label>
        <label className="choice"><input type="radio" name="mode" checked={hand} onChange={() => { setHand(true); setOut(null); setErr('') }} /> Handwritten copy · read a photo of the handwriting</label>
      </div>}
      {(handMode || handText || reading) && <div hidden={!handMode}>
        <Handwriting key={caseId + round} caseId={caseId} examKey={key} onReview={setNeedsReview}
          multiple value={handText} change={t => { setHandText(t); setOut(null); setErr('') }} onBusy={setReading} />
      </div>}
      {!handMode && <><FilePick images multiple label="Photos of the leaked paper" hint="Up to 10 photos of the same copy. Small crops add up, but leave out blurry ones." accept="image/*" files={photos} onFiles={v => { if (!busy) {setPhotos(v); setOut(null)} }} />
      {canText && <div className="field">
        <h2>Transcribed text</h2>
        <p className="hint">Paste retyped or rewritten questions, in the order they appear. {chosen.shuffled ? 'Their order can name the centre, even after rewriting.' : wording ? '' : 'These copies carry spacing marks only, so text can show which exam leaked but not which centre.'}
          {wording ? ` This case has ${wording} wording choices.` : ''} Only text hashes are saved.</p>
        {texts.map((value, i) => <div className="fragment" key={i}>
          <label htmlFor={'tx' + i}>Fragment {i + 1}</label>
          <textarea id={'tx' + i} rows={4} value={value} placeholder="Paste the questions as they appear in the leak" onChange={e => setTexts(texts.map((t, j) => j === i ? e.target.value : t))}/>
          {texts.length > 1 && <button className="link" type="button" onClick={() => { setTexts(texts.filter((_, j) => j !== i)); setOut(null) }}>Remove fragment {i + 1}</button>}
        </div>)}
        {texts.length < 10 && <button type="button" className="quiet" onClick={() => setTexts([...texts, ''])}>Add fragment</button>}
      </div>}</>}
      <div className="field"><label htmlFor="n">Note for the report (optional)</label><input id="n" type="text" maxLength="500" placeholder="Where the photos were found" value={note} onChange={e => setNote(e.target.value)} /></div>
      {handBlock && <p id="handBlock" className="hint" role="status">{handBlock}</p>}
      <button className="go" aria-describedby={handBlock ? 'handBlock' : undefined} disabled={(!sentPhotos.length && !fragments.length) || !caseId || !key || busy || !!handBlock}>{busy ? 'Analysing…' : 'Analyse'}</button>
      {busy && !!sentPhotos.length && <p className="hint" role="status">This takes about 10 to 30 seconds for each photo.</p>}
      </fieldset>
      {err && <p className="err" role="alert">{err}</p>}
    </form>
    {chosen && <aside><h2>What this exam’s copies carry</h2><dl className="carry">
      <dt>Spacing</dt><dd>Needs a photo or scan of the printed page. Lost when the text is retyped.</dd>
      {wording > 0 && <><dt>Wording, {wording} choices</dt><dd>Works on photos and on text retyped word for word. Lost when questions are rewritten.</dd></>}
      {chosen.shuffled && <><dt>Question order</dt><dd>Works on photos, retyped, rewritten and handwritten questions, if enough of them are still in order.</dd></>}</dl>
      {canText && <p className="hint">Text can also show which questions of this exam leaked, even when it cannot name a centre.</p>}</aside>}
    </div></div></>)
}
