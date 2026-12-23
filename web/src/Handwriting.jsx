import React, { useEffect, useRef, useState } from 'react'
import FilePick from './FilePick.jsx'
import { call, form } from './api.js'

export default function Handwriting({ value, change, onRead, onBusy, multiple, caseId, examKey, onReview }) {
  const [files, setFiles] = useState([]), [busy, setBusy] = useState(false)
  const [usePaper, setUsePaper] = useState(true), [comparison, setComparison] = useState(null)
  const [checked, setChecked] = useState(false)
  const [notice, setNotice] = useState(''), [error, setError] = useState('')
  const [rotations, setRotations] = useState([]), [progress, setProgress] = useState('')
  const [seconds, setSeconds] = useState(0)
  const [doubts, setDoubts] = useState([]), [soft, setSoft] = useState([])      // lines read in two ways, pages out of focus
  const sequence = useRef(0), controller = useRef(null), pages = useRef(new Map())
  useEffect(() => () => { sequence.current++; controller.current?.abort() }, [])
  useEffect(() => { pages.current = new Map() }, [examKey, usePaper])
  useEffect(() => {
    if (!busy) return
    const start = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [busy])
  function stop() {
    sequence.current++
    controller.current?.abort()
    setBusy(false); onBusy(false)
    setNotice('Stopped waiting. You can type the questions now. A local read may still be finishing.')
  }
  async function read(items, mode = 'fast', retry = false, turn = null) {
    const id = ++sequence.current
    controller.current?.abort()
    controller.current = new AbortController()
    const start = performance.now()
    setFiles(items); setNotice(''); setError(''); setSeconds(0)
    if (!retry && !turn) {
      change(''); setComparison(null); setChecked(false); onReview?.(false); setDoubts([]); setSoft([])
    }
    const cache = pages.current
    for (const item of cache.keys()) if (!items.includes(item)) cache.delete(item)
    const angles = items.map(item => rotations[files.indexOf(item)] || 0)
    setRotations(angles)
    setBusy(!!items.length); onBusy(!!items.length)
    if (!items.length) return
    try {
      // Pages are read one at a time, in the order chosen, and joined into one transcript.
      const lines = [], original = [], empty = [], corrected = [], blurry = []
      const context = usePaper && caseId && examKey ? { case_id: caseId, key: examKey } : {}
      let guided = false
      const results = new Map()
      for (const [index, item] of items.entries()) {
        const rotation = turn?.index === index ? (angles[index] + turn.delta + 360) % 360
          : cache.get(item)?.manual ?? -1
        setProgress(({ fast: 'Quick read', unclear: 'Reading unclear lines again', best: 'Best-quality read, about 1 to 2 minutes a page' }[mode] || 'Thorough read') + ' · Page ' + (index + 1) + ' of ' + items.length)
        const previous = cache.get(item)
        const page = previous && !retry && turn?.index !== index ? previous :
          await call('/api/handwriting', { method: 'POST', signal: controller.current.signal,
            body: form({ photo: item, mode, rotation, ...context }) })
        if (sequence.current !== id) return
        results.set(item, { ...page, manual: rotation })
        angles[index] = page.rotation ?? Math.max(0, rotation)
        if (angles[index]) corrected.push(index + 1)
        if (!page.lines.length) empty.push(index + 1)
        if (page.blurred) blurry.push(index + 1)
        lines.push(...page.lines)
        original.push(...(page.raw_lines || page.lines))
        guided ||= page.guided
      }
      const text = lines.map(line => line.text).join('\n')
      const uncertain = lines.flatMap((line, i) => line.uncertain ? [i + 1] : [])
      setRotations([...angles])
      const duration = ((performance.now() - start) / 1000).toFixed(1)
      if (empty.length && value && (retry || turn)) {
        setNotice('No lines found on page ' + empty.join(', ') + '. Previous transcript kept. Check the page orientation.')
        return
      }
      if (cache === pages.current) pages.current = results
      change(text)
      setSoft(blurry)
      setDoubts(lines.flatMap((line, i) => line.other ? [{ i, text: line.text, other: line.other }] : []))
      const changed = lines.flatMap((line, i) => original[i].text !== line.text ? [i] : [])
      setComparison(null); setChecked(false); onReview?.(false)
      if (guided && changed.length) {
        setComparison({ original, lines, changed })
        onReview?.(true)
      }
      const notes = [lines.length + ' lines in ' + duration + ' s.']
      if (corrected.length) notes.push('Rotated page ' + corrected.join(', ') + '.')
      if (empty.length) notes.push('No lines found on page ' + empty.join(', ') + '. Check the preview, rotate if needed or type the text.')
      if (mode === 'full' && text && [...results.values()].every(page => page.reader === 'fast'))
        notes.push('Thorough model unavailable. Used the quick reader.')
      if (mode === 'fast' && uncertain.length) return await read(items, 'unclear', true)      // second look, at those lines only
      if (text && mode === 'best') notes.push('This reader can put a believable wrong word in place of the right one, so compare every line with the photo.')
      if (text && mode !== 'full' && mode !== 'best' && uncertain.length * 2 >= lines.length)
        notes.push('Many lines are uncertain. Try the best-quality read before editing. Check numbers and wording carefully.')
      if (text && caseId) notes.push(guided ? 'Exam guidance applied.' : 'Plain OCR used.')
      if (text) notes.push(uncertain.length ? 'Check uncertain lines ' + uncertain.join(', ') + '.'
        : 'Check every instruction word against the photo.')
      setNotice(notes.join(' '))
      if (text && onRead) await onRead(text)
    } catch (e) { if (sequence.current === id) setError(e.message) }
    finally { if (sequence.current === id) { setBusy(false); onBusy(false) } }
  }
  return <>
    {caseId && <label className="choice"><input type="checkbox" checked={usePaper} disabled={busy}
      onChange={e => setUsePaper(e.target.checked)} />
      Use the original exam to check handwriting. Enter the key before uploading an archived English exam.</label>}
    <FilePick label={multiple ? 'Handwritten pages' : 'Handwritten page'} multiple={multiple} hint="Quick read starts locally on upload. Use clear English handwriting. Check the rotation in the preview."
      images files={files} onFiles={read} accept="image/png,image/jpeg" rotations={rotations}
      onRotate={(index, delta) => read(files, 'fast', false, { index, delta })} />
    {busy && <div><p role="status">{progress} · {seconds} s</p>
      <button type="button" className="quiet" onClick={stop}>Stop waiting</button></div>}
    {error && <p role="alert" className="err">{error}</p>}
    {!busy && soft.length > 0 && <p role="alert" className="notice">Page {soft.join(', ')} looks out of focus, so expect many wrong words. If you can, take the photo again: tap the writing to focus and hold still.</p>}
    {!busy && files.length > 0 && <>
      <div className="read-actions">
        <button type="button" className="quiet" onClick={() => read(files, 'fast', true)}>Quick read again</button>
        <button type="button" className="quiet" onClick={() => read(files, 'full', true)}>Try thorough read</button>
        <button type="button" className="quiet" onClick={() => read(files, 'best', true)}>Best-quality read</button>
      </div>
      <p className="hint">Unclear lines are read a second time by the stronger reader. For messy or cursive writing use the best-quality read: it takes 1 to 2 minutes a page and 8 GB of free memory. Rotating or re-reading replaces the transcript and edits.</p>
    </>}
    {comparison && <details open>
      <summary>Review changes on {comparison.changed.length} line{comparison.changed.length === 1 ? '' : 's'}</summary>
      {comparison.changed.map(i => <p key={i}><strong>Line {i + 1} · OCR</strong> {comparison.original[i].text}<br />
        <strong>Suggested</strong> {comparison.lines[i].text}</p>)}
      <button type="button" className="quiet" onClick={() => {
        change(comparison.original.map(line => line.text).join('\n'))
        setComparison(null); onReview?.(false); setNotice('Original OCR restored. Check the text against the photo.')
      }}>Restore original OCR and discard edits</button>
    </details>}
    <div className="fragment">
      <label htmlFor="handText">Check the transcript</label>
      <textarea id="handText" disabled={busy} rows={value ? 9 : 4} maxLength={16000} value={value}
        placeholder="Upload a photo above or transcribe the questions here." onChange={e => {
          change(e.target.value)
          if (comparison) { setChecked(false); onReview?.(true) }
        }} />
      <span className="hint" role="status">{notice || 'Only the wording is used. Spacing is lost when someone writes a copy by hand.'}</span>
    </div>
    {!busy && doubts.length > 0 && <div className="field doubts"><h2>Read in two ways</h2>
      <p className="hint">Compare with the photo and pick the right one. The first is in the transcript now.</p>
      {doubts.map(d => { const now = value.split('\n')[d.i]
        return <p key={d.i}><b>Line {d.i + 1}</b> {[d.text, d.other].map(t => <button key={t} type="button" className="quiet" aria-pressed={now === t} disabled={now !== d.text && now !== d.other}
          onClick={() => { change(value.split('\n').map((l, i) => i === d.i ? t : l).join('\n')); if (comparison) { setChecked(false); onReview?.(true) } }}>{t}</button>)}</p> })}</div>}
    {comparison && <label className="choice"><input type="checkbox" checked={checked}
      onChange={e => { setChecked(e.target.checked); onReview?.(!e.target.checked) }} />
      I checked the transcript and instruction words against the photo.</label>}
  </>
}
